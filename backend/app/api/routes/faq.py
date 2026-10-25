import os
import io
import re
import time
import html
import shutil
import hashlib
import datetime
import subprocess
import threading
from typing import Optional, List, Dict, Any

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query, status
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db, SessionLocal
from app.models.models import User, FAQEntry, FAQQuery
from app.api.deps import get_current_user
from app.services.ai.gemini_client import get_gemini_client
from app.faq.safety import check_safety_emergency, normalize_text, detect_script_language
from app.faq.matcher import get_matcher
from app.faq.router import route_faq_with_ai

router = APIRouter(tags=["faq"])

# Rate limiter state
_rate_limit_lock = threading.Lock()
_rate_limit_records: Dict[str, List[float]] = {}


def check_faq_rate_limit(user_id: int, key: str, max_calls: int, window_sec: int, err_msg: str):
    now = time.time()
    dict_key = f"{user_id}:{key}"
    with _rate_limit_lock:
        timestamps = _rate_limit_records.get(dict_key, [])
        # Prune old timestamps
        cutoff = now - window_sec
        timestamps = [t for t in timestamps if t > cutoff]
        if len(timestamps) >= max_calls:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=err_msg,
            )
        timestamps.append(now)
        _rate_limit_records[dict_key] = timestamps


def sanitize_plain_text(text: str) -> str:
    """Escapes HTML but keeps line breaks and '- ' bullet characters."""
    if not text:
        return ""
    # Strip any actual HTML tags
    cleaned = re.sub(r"<[^>]+>", "", text)
    return cleaned.strip()


def ensure_matcher_ready(db: Session):
    matcher = get_matcher()
    if not matcher.doc_vectors:
        entries = db.query(FAQEntry).filter(FAQEntry.active == True).all()
        matcher.rebuild_index(entries)


# -----------------------------
# Schemas
# -----------------------------
class FAQAskRequest(BaseModel):
    question: str = Field(..., max_length=300)
    language: Optional[str] = None


class FAQAskResponse(BaseModel):
    query_id: int
    status: str
    detected_lang: str
    faq: Optional[Dict[str, Any]] = None
    suggestions: List[Dict[str, Any]] = []
    emergency_text: Optional[str] = None
    method: Optional[str] = None
    can_start_case: bool = False


class HelpfulVoteRequest(BaseModel):
    helpful: bool


def format_faq_entry(entry: FAQEntry) -> Dict[str, Any]:
    data = entry.data if isinstance(entry.data, dict) else {}
    q_dict = data.get("q", {})
    a_dict = data.get("a", {})
    return {
        "id": entry.id,
        "category": {
            "id": entry.category_id,
            "name": entry.category_name,
        },
        "q": {
            "en": q_dict.get("en", ""),
            "hi": q_dict.get("hi", ""),
            "kn": q_dict.get("kn", ""),
        },
        "a": {
            "en": sanitize_plain_text(a_dict.get("en", "")),
            "hi": sanitize_plain_text(a_dict.get("hi", "")),
            "kn": sanitize_plain_text(a_dict.get("kn", "")),
        },
        "reviewed": entry.reviewed if isinstance(entry.reviewed, dict) else {"en": True, "hi": False, "kn": False},
        "active": entry.active,
        "sort_order": entry.sort_order,
    }


def format_suggestion(entry: FAQEntry) -> Dict[str, Any]:
    data = entry.data if isinstance(entry.data, dict) else {}
    q_dict = data.get("q", {})
    return {
        "id": entry.id,
        "category": {
            "id": entry.category_id,
            "name": entry.category_name,
        },
        "q": {
            "en": q_dict.get("en", ""),
            "hi": q_dict.get("hi", ""),
            "kn": q_dict.get("kn", ""),
        },
    }


# -----------------------------
# Endpoints
# -----------------------------
@router.post("/faq/ask", response_model=FAQAskResponse)
def ask_faq(
    req: FAQAskRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Multilingual FAQ answering:
    - Rate limited: 10/min and 100/day per user.
    - Safety layer runs first (deterministic).
    - Matcher runs second (pure-Python character n-gram TF-IDF).
    - AI Router runs third when ambiguous and AI_MODE=gemini.
    - Always returns all 3 languages (en, hi, kn).
    - Logs to faq_queries.
    """
    # 1. Rate limiting: 10/min and 100/day
    check_faq_rate_limit(
        current_user.id,
        "ask_min",
        max_calls=10,
        window_sec=60,
        err_msg="Rate limit exceeded. You can ask up to 10 questions per minute. Please wait before asking again.",
    )
    check_faq_rate_limit(
        current_user.id,
        "ask_day",
        max_calls=100,
        window_sec=86400,
        err_msg="Daily limit exceeded. You can ask up to 100 questions per day. Please try again tomorrow.",
    )

    clean_question = (req.question or "").strip()
    if not clean_question:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Question cannot be empty.")
    if len(clean_question) > 300:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Question exceeds 300 characters.")

    detected_lang = detect_script_language(clean_question)
    ensure_matcher_ready(db)
    matcher = get_matcher()

    # 2. Safety Layer (First, Deterministic, No LLM)
    emergency_res = check_safety_emergency(clean_question)
    if emergency_res:
        # Find chemical safety FAQs for suggestions
        safety_entries = (
            db.query(FAQEntry)
            .filter(FAQEntry.active == True)
            .filter(
                (FAQEntry.category_id.ilike("%safety%"))
                | (FAQEntry.category_name.ilike("%safety%"))
                | (FAQEntry.id.in_(["faq-008", "faq-009"]))
            )
            .limit(3)
            .all()
        )
        suggestions = [format_suggestion(e) for e in safety_entries]

        # Log query
        q_row = FAQQuery(
            user_id=current_user.id,
            question=clean_question[:300],
            detected_lang=emergency_res["detected_lang"],
            status="emergency",
            matched_faq_id=None,
            method="safety",
            score=1.0,
            helpful=None,
            created_at=datetime.datetime.utcnow(),
        )
        db.add(q_row)
        db.commit()

        return FAQAskResponse(
            query_id=q_row.id,
            status="emergency",
            detected_lang=emergency_res["detected_lang"],
            faq=None,
            suggestions=suggestions,
            emergency_text=emergency_res["emergency_text"],
            method="safety",
            can_start_case=False,
        )

    # 3. Matcher Layer
    decision, ranked, top_faq_id = matcher.match(clean_question)
    top_score = ranked[0][1] if ranked else 0.0

    # Collect top 3 candidates for suggestions
    top_3_ids = [fid for fid, _ in ranked[:3]]
    cand_entries = (
        db.query(FAQEntry)
        .filter(FAQEntry.id.in_(top_3_ids))
        .all()
        if top_3_ids else []
    )
    cand_map = {e.id: e for e in cand_entries}
    top_3_suggestions = [format_suggestion(cand_map[fid]) for fid in top_3_ids if fid in cand_map]

    # If local decision is answered
    if decision == "answered" and top_faq_id:
        matched_entry = db.query(FAQEntry).filter(FAQEntry.id == top_faq_id).first()
        if matched_entry:
            q_row = FAQQuery(
                user_id=current_user.id,
                question=clean_question[:300],
                detected_lang=detected_lang,
                status="answered",
                matched_faq_id=top_faq_id,
                method="local",
                score=round(top_score, 4),
                helpful=None,
                created_at=datetime.datetime.utcnow(),
            )
            db.add(q_row)
            db.commit()

            return FAQAskResponse(
                query_id=q_row.id,
                status="answered",
                detected_lang=detected_lang,
                faq=format_faq_entry(matched_entry),
                suggestions=[s for s in top_3_suggestions if s["id"] != top_faq_id][:2],
                emergency_text=None,
                method="local",
                can_start_case=False,
            )

    # If decision is needs_ai and AI_MODE=gemini
    if decision == "needs_ai":
        # Pass top 8 candidates to AI router
        top_8_ids = [fid for fid, _ in ranked[:8]]
        top_8_entries = (
            db.query(FAQEntry)
            .filter(FAQEntry.id.in_(top_8_ids))
            .all()
        )
        candidates_data = [
            {"id": e.id, "q": e.data.get("q", {})}
            for e in top_8_entries
        ]
        ai_faq_id, ai_lang = route_faq_with_ai(clean_question, candidates_data)
        
        if ai_faq_id != "none":
            matched_entry = db.query(FAQEntry).filter(FAQEntry.id == ai_faq_id).first()
            if matched_entry:
                q_row = FAQQuery(
                    user_id=current_user.id,
                    question=clean_question[:300],
                    detected_lang=ai_lang or detected_lang,
                    status="answered",
                    matched_faq_id=ai_faq_id,
                    method="llm",
                    score=round(top_score, 4),
                    helpful=None,
                    created_at=datetime.datetime.utcnow(),
                )
                db.add(q_row)
                db.commit()

                return FAQAskResponse(
                    query_id=q_row.id,
                    status="answered",
                    detected_lang=ai_lang or detected_lang,
                    faq=format_faq_entry(matched_entry),
                    suggestions=[s for s in top_3_suggestions if s["id"] != ai_faq_id][:2],
                    emergency_text=None,
                    method="llm",
                    can_start_case=False,
                )

        # AI Router returned "none"
        decision = "suggested"

    # If suggested
    if decision == "suggested":
        q_row = FAQQuery(
            user_id=current_user.id,
            question=clean_question[:300],
            detected_lang=detected_lang,
            status="suggested",
            matched_faq_id=None,
            method="local",
            score=round(top_score, 4),
            helpful=None,
            created_at=datetime.datetime.utcnow(),
        )
        db.add(q_row)
        db.commit()

        return FAQAskResponse(
            query_id=q_row.id,
            status="suggested",
            detected_lang=detected_lang,
            faq=None,
            suggestions=top_3_suggestions,
            emergency_text=None,
            method="local",
            can_start_case=True,
        )

    # Otherwise not_found
    q_row = FAQQuery(
        user_id=current_user.id,
        question=clean_question[:300],
        detected_lang=detected_lang,
        status="not_found",
        matched_faq_id=None,
        method="local",
        score=round(top_score, 4),
        helpful=None,
        created_at=datetime.datetime.utcnow(),
    )
    db.add(q_row)
    db.commit()

    return FAQAskResponse(
        query_id=q_row.id,
        status="not_found",
        detected_lang=detected_lang,
        faq=None,
        suggestions=top_3_suggestions,
        emergency_text=None,
        method="local",
        can_start_case=True,
    )


@router.post("/faq/transcribe")
def transcribe_faq_audio(
    file: UploadFile = File(...),
    language: Optional[str] = Form("en"),
    current_user: User = Depends(get_current_user),
):
    """
    Transcribes farmer's spoken audio (max 20s, max 1MB).
    Rate limited: 5 calls / minute.
    Audio file is converted and deleted immediately after transcription.
    Farmer can review and edit text before pressing Ask.
    """
    check_faq_rate_limit(
        current_user.id,
        "transcribe_min",
        max_calls=5,
        window_sec=60,
        err_msg="Transcription limit exceeded. You can upload up to 5 voice recordings per minute. Please try again shortly.",
    )

    lang_hint = (language or "en").lower().strip()
    if lang_hint not in ("en", "hi", "kn"):
        lang_hint = "en"

    # Read bytes and validate size <= 1 MB
    content = file.file.read()
    if len(content) > 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Audio file exceeds 1 MB limit ({len(content)} bytes uploaded).",
        )

    upload_dir = os.path.join(settings.UPLOAD_DIR or "./uploads", "temp_voice")
    os.makedirs(upload_dir, exist_ok=True)
    temp_raw = os.path.join(upload_dir, f"faq_raw_{os.urandom(8).hex()}.wav")
    temp_conv = os.path.join(upload_dir, f"faq_conv_{os.urandom(8).hex()}.wav")

    with open(temp_raw, "wb") as f:
        f.write(content)

    transcribe_target = temp_raw
    try:
        # Check duration via ffprobe
        probe_cmd = [
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            temp_raw,
        ]
        try:
            probe_res = subprocess.run(probe_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=5, text=True)
            if probe_res.returncode == 0 and probe_res.stdout.strip():
                try:
                    dur = float(probe_res.stdout.strip())
                    if dur > 20.0:
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail=f"Audio recording duration ({dur:.1f}s) exceeds maximum allowed 20 seconds.",
                        )
                except ValueError:
                    pass
        except FileNotFoundError:
            pass

        # Convert if ffmpeg is available
        cmd = [
            "ffmpeg",
            "-y",
            "-i", temp_raw,
            "-t", "21",
            "-ar", "16000",
            "-ac", "1",
            "-c:a", "pcm_s16le",
            temp_conv,
        ]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
        if res.returncode == 0 and os.path.exists(temp_conv):
            transcribe_target = temp_conv

        gemini_client = get_gemini_client()
        transcript = gemini_client.transcribe(transcribe_target, lang_hint=lang_hint)
        return {"text": transcript}

    finally:
        # Audio is deleted right after transcription!
        for p in (temp_raw, temp_conv):
            if os.path.exists(p):
                try:
                    os.remove(p)
                except Exception:
                    pass


@router.get("/faq")
def list_faqs(
    category: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Lists active FAQs for the Help page with all 3 languages.
    Supports optional category filter and keyword search.
    """
    query = db.query(FAQEntry).filter(FAQEntry.active == True)
    if category:
        cat_clean = category.strip()
        query = query.filter(
            (FAQEntry.category_id.ilike(cat_clean)) | (FAQEntry.category_name.ilike(cat_clean))
        )

    entries = query.order_by(FAQEntry.sort_order.asc(), FAQEntry.id.asc()).all()

    if q:
        norm_search = normalize_text(q)
        filtered = []
        for e in entries:
            data = e.data if isinstance(e.data, dict) else {}
            # Search in questions, keywords, and answers
            haystack = [
                data.get("q", {}).get("en", ""),
                data.get("q", {}).get("hi", ""),
                data.get("q", {}).get("kn", ""),
                data.get("a", {}).get("en", ""),
                data.get("a", {}).get("hi", ""),
                data.get("a", {}).get("kn", ""),
            ]
            for kw_list in data.get("keywords", {}).values():
                if isinstance(kw_list, list):
                    haystack.extend(kw_list)
            full_str = " ".join(haystack).lower()
            if norm_search in normalize_text(full_str):
                filtered.append(e)
        entries = filtered

    return [format_faq_entry(e) for e in entries]


@router.get("/faq/categories")
def get_faq_categories(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Returns list of distinct FAQ categories with active counts.
    """
    entries = db.query(FAQEntry).filter(FAQEntry.active == True).all()
    cat_counts: Dict[str, Dict[str, Any]] = {}
    for e in entries:
        cid = e.category_id or "General"
        if cid not in cat_counts:
            cat_counts[cid] = {"id": cid, "name": e.category_name or cid, "count": 0}
        cat_counts[cid]["count"] += 1
    return list(cat_counts.values())


@router.get("/faq/{id}/audio")
def get_faq_audio(
    id: str,
    lang: str = Query("en"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Synthesizes and streams answer audio using gTTS (en, hi, kn).
    Cached by sha256(text+lang) under uploads/audio/faq/.
    Returns 503 {"fallback": "browser"} on failure.
    """
    entry = db.query(FAQEntry).filter(FAQEntry.id == id, FAQEntry.active == True).first()
    if not entry:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"FAQ '{id}' not found.")

    target_lang = (lang or "en").lower().strip()
    if target_lang not in ("en", "hi", "kn"):
        target_lang = "en"

    data = entry.data if isinstance(entry.data, dict) else {}
    answer_text = data.get("a", {}).get(target_lang) or data.get("a", {}).get("en", "")
    clean_text = sanitize_plain_text(answer_text)
    if not clean_text:
        clean_text = "No answer available."

    cache_key = hashlib.sha256(f"{clean_text}:{target_lang}".encode("utf-8")).hexdigest()
    audio_dir = os.path.join(settings.UPLOAD_DIR or "./uploads", "audio", "faq")
    os.makedirs(audio_dir, exist_ok=True)
    audio_file = os.path.join(audio_dir, f"{cache_key}.mp3")

    if os.path.exists(audio_file) and os.path.getsize(audio_file) > 0:
        return FileResponse(
            audio_file,
            media_type="audio/mpeg",
            headers={
                "Accept-Ranges": "bytes",
                "Content-Disposition": f"inline; filename=faq_{id}_{target_lang}.mp3",
            },
        )

    # Synthesize with gTTS
    try:
        from gtts import gTTS
        temp_file = os.path.join(audio_dir, f"tmp_{cache_key}.mp3")
        tts = gTTS(text=clean_text[:500], lang=target_lang)
        tts.save(temp_file)
        os.replace(temp_file, audio_file)

        return FileResponse(
            audio_file,
            media_type="audio/mpeg",
            headers={
                "Accept-Ranges": "bytes",
                "Content-Disposition": f"inline; filename=faq_{id}_{target_lang}.mp3",
            },
        )
    except Exception as e:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"fallback": "browser"},
        )


@router.post("/faq/queries/{query_id}/helpful")
def vote_faq_helpful(
    query_id: int,
    req: HelpfulVoteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Submits user helpfulness vote (helpful: bool).
    Only the owner of the query can submit.
    """
    q_row = db.query(FAQQuery).filter(FAQQuery.id == query_id).first()
    if not q_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="FAQ query not found.")

    if q_row.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only vote on your own queries.")

    q_row.helpful = req.helpful
    db.commit()
    return {"status": "ok", "query_id": query_id, "helpful": req.helpful}
