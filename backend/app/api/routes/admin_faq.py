import io
import csv
import datetime
from collections import defaultdict, Counter
from typing import Optional, List, Dict, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import User, FAQEntry, FAQQuery, AuditLog
from app.api.deps import require_role
from app.faq.safety import normalize_text
from app.faq.matcher import get_matcher
from app.services.analytics import sanitize_csv_val

router = APIRouter(tags=["admin_faq"])


class FAQEditRequest(BaseModel):
    category_id: Optional[str] = None
    category_name: Optional[str] = None
    q: Dict[str, str] = Field(..., description="Questions in en, hi, kn")
    a: Dict[str, str] = Field(..., description="Answers in en, hi, kn")
    paraphrases: Optional[Dict[str, List[str]]] = None
    romanized: Optional[Dict[str, List[str]]] = None
    keywords: Optional[Dict[str, List[str]]] = None
    sort_order: Optional[int] = None
    active: Optional[bool] = None


@router.get("/admin/faq")
def list_admin_faqs(
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_role("admin")),
):
    """
    Returns all FAQ entries with reviewed flags, active status, and categories.
    Admin only.
    """
    entries = db.query(FAQEntry).order_by(FAQEntry.sort_order.asc(), FAQEntry.id.asc()).all()
    results = []
    for e in entries:
        data = e.data if isinstance(e.data, dict) else {}
        results.append({
            "id": e.id,
            "category_id": e.category_id,
            "category_name": e.category_name,
            "q": data.get("q", {}),
            "a": data.get("a", {}),
            "paraphrases": data.get("paraphrases", {}),
            "romanized": data.get("romanized", {}),
            "keywords": data.get("keywords", {}),
            "reviewed": e.reviewed if isinstance(e.reviewed, dict) else {"en": True, "hi": False, "kn": False},
            "active": e.active,
            "sort_order": e.sort_order,
            "updated_by": e.updated_by,
            "updated_at": e.updated_at.isoformat() if e.updated_at else None,
        })
    return results


@router.put("/admin/faq/{id}")
def update_admin_faq(
    id: str,
    req: FAQEditRequest,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_role("admin")),
):
    """
    Edits q, a, paraphrases, romanized, and keywords per language.
    Validates non-empty fields.
    Sets reviewed=True for languages edited by admin.
    Rebuilds in-memory index.
    Writes audit_log.
    """
    entry = db.query(FAQEntry).filter(FAQEntry.id == id).first()
    if not entry:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"FAQ '{id}' not found.")

    # Validation: ensure non-empty questions and answers
    for lang, q_val in req.q.items():
        if not str(q_val).strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Question for language '{lang}' cannot be empty.",
            )
    for lang, a_val in req.a.items():
        if not str(a_val).strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Answer for language '{lang}' cannot be empty.",
            )

    data = dict(entry.data) if isinstance(entry.data, dict) else {}
    reviewed = dict(entry.reviewed) if isinstance(entry.reviewed, dict) else {"en": True, "hi": False, "kn": False}

    old_q = data.get("q", {})
    old_a = data.get("a", {})

    # Update questions and check if modified
    for lang, q_val in req.q.items():
        clean_q = str(q_val).strip()
        if old_q.get(lang) != clean_q:
            reviewed[lang] = True

    # Update answers and check if modified
    for lang, a_val in req.a.items():
        clean_a = str(a_val).strip()
        if old_a.get(lang) != clean_a:
            reviewed[lang] = True

    data["q"] = req.q
    data["a"] = req.a
    if req.paraphrases is not None:
        data["paraphrases"] = req.paraphrases
    if req.romanized is not None:
        data["romanized"] = req.romanized
    if req.keywords is not None:
        data["keywords"] = req.keywords

    if req.category_id:
        entry.category_id = req.category_id
    if req.category_name:
        entry.category_name = req.category_name
    if req.sort_order is not None:
        entry.sort_order = req.sort_order
    if req.active is not None:
        entry.active = req.active

    entry.data = data
    entry.reviewed = reviewed
    entry.updated_by = admin_user.id
    entry.updated_at = datetime.datetime.utcnow()

    # Write audit log
    audit_entry = AuditLog(
        case_id=None,
        user_id=admin_user.id,
        action="edit_faq",
        from_state=None,
        to_state=None,
        details=f"Admin {admin_user.username} edited FAQ {id}",
        created_at=datetime.datetime.utcnow(),
    )
    db.add(audit_entry)
    db.commit()

    # Rebuild matcher index with all active entries
    all_active = db.query(FAQEntry).filter(FAQEntry.active == True).all()
    get_matcher().rebuild_index(all_active)

    return {
        "status": "ok",
        "id": id,
        "reviewed": reviewed,
        "message": f"FAQ {id} updated successfully.",
    }


@router.patch("/admin/faq/{id}/active")
def toggle_faq_active(
    id: str,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_role("admin")),
):
    """
    Toggles FAQ active state.
    Rebuilds index.
    Writes audit_log.
    """
    entry = db.query(FAQEntry).filter(FAQEntry.id == id).first()
    if not entry:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"FAQ '{id}' not found.")

    entry.active = not entry.active
    entry.updated_by = admin_user.id
    entry.updated_at = datetime.datetime.utcnow()

    audit_entry = AuditLog(
        case_id=None,
        user_id=admin_user.id,
        action="toggle_faq_active",
        details=f"Admin {admin_user.username} toggled FAQ {id} active to {entry.active}",
        created_at=datetime.datetime.utcnow(),
    )
    db.add(audit_entry)
    db.commit()

    # Rebuild index
    all_active = db.query(FAQEntry).filter(FAQEntry.active == True).all()
    get_matcher().rebuild_index(all_active)

    return {"status": "ok", "id": id, "active": entry.active}


@router.get("/admin/faq/insights")
def get_faq_insights(
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_role("admin")),
):
    """
    Returns FAQ usage insights:
    - total_queries
    - answered_rate
    - helpful_rate
    - by_language
    - top_asked: [{faq_id, count, question}]
    - unanswered: [{normalized_question, count, last_seen, detected_lang}]
    """
    cutoff = datetime.datetime.utcnow() - datetime.timedelta(days=days)
    queries = db.query(FAQQuery).filter(FAQQuery.created_at >= cutoff).all()

    total_queries = len(queries)
    answered_count = sum(1 for q in queries if q.status == "answered")
    answered_rate = round(answered_count / total_queries, 4) if total_queries > 0 else 0.0

    helpful_voted = [q for q in queries if q.helpful is not None]
    helpful_yes = sum(1 for q in helpful_voted if q.helpful is True)
    helpful_rate = round(helpful_yes / len(helpful_voted), 4) if helpful_voted else 0.0

    by_language: Dict[str, int] = defaultdict(int)
    for q in queries:
        by_language[q.detected_lang or "en"] += 1

    # Top asked FAQs
    faq_counts = Counter(q.matched_faq_id for q in queries if q.status == "answered" and q.matched_faq_id)
    top_faq_ids = [fid for fid, _ in faq_counts.most_common(10)]
    faq_map = {e.id: e for e in db.query(FAQEntry).filter(FAQEntry.id.in_(top_faq_ids)).all()} if top_faq_ids else {}

    top_asked = []
    for fid, cnt in faq_counts.most_common(10):
        entry = faq_map.get(fid)
        q_en = entry.data.get("q", {}).get("en", fid) if entry and isinstance(entry.data, dict) else fid
        top_asked.append({
            "faq_id": fid,
            "count": cnt,
            "question": q_en,
        })

    # Unanswered queries grouped by normalized question
    unanswered_queries = [q for q in queries if q.status in ("not_found", "suggested")]
    unanswered_map: Dict[str, Dict[str, Any]] = {}
    for q in unanswered_queries:
        norm = normalize_text(q.question)
        if not norm:
            continue
        if norm not in unanswered_map:
            unanswered_map[norm] = {
                "normalized_question": norm,
                "count": 0,
                "last_seen": q.created_at.isoformat() if q.created_at else None,
                "detected_lang": q.detected_lang,
            }
        unanswered_map[norm]["count"] += 1
        if q.created_at and (not unanswered_map[norm]["last_seen"] or q.created_at.isoformat() > unanswered_map[norm]["last_seen"]):
            unanswered_map[norm]["last_seen"] = q.created_at.isoformat()

    unanswered_list = sorted(unanswered_map.values(), key=lambda x: x["count"], reverse=True)[:20]

    return {
        "days": days,
        "total_queries": total_queries,
        "answered_rate": answered_rate,
        "helpful_rate": helpful_rate,
        "by_language": dict(by_language),
        "top_asked": top_asked,
        "unanswered": unanswered_list,
    }


@router.get("/admin/faq/insights/export.csv")
def export_faq_insights_csv(
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_role("admin")),
):
    """
    Exports FAQ insights as CSV with UTF-8 BOM and formula injection protection.
    """
    insights = get_faq_insights(days=days, db=db, admin_user=admin_user)

    out = io.StringIO()
    # Write UTF-8 BOM
    out.write("\ufeff")
    writer = csv.writer(out)

    # 1. Summary KPIs
    writer.writerow(["Section", "Metric", "Value"])
    writer.writerow(["KPI", "Period (days)", sanitize_csv_val(days)])
    writer.writerow(["KPI", "Total Queries", sanitize_csv_val(insights["total_queries"])])
    writer.writerow(["KPI", "Answered Rate", sanitize_csv_val(f"{insights['answered_rate'] * 100:.1f}%")])
    writer.writerow(["KPI", "Helpful Rate", sanitize_csv_val(f"{insights['helpful_rate'] * 100:.1f}%")])
    writer.writerow([])

    # 2. Queries By Language
    writer.writerow(["Section", "Language", "Query Count"])
    for lang, cnt in insights["by_language"].items():
        writer.writerow(["Language", sanitize_csv_val(lang), sanitize_csv_val(cnt)])
    writer.writerow([])

    # 3. Top Asked FAQs
    writer.writerow(["Section", "FAQ ID", "Question", "Answered Count"])
    for item in insights["top_asked"]:
        writer.writerow([
            "Top Asked",
            sanitize_csv_val(item["faq_id"]),
            sanitize_csv_val(item["question"]),
            sanitize_csv_val(item["count"]),
        ])
    writer.writerow([])

    # 4. Unanswered Questions
    writer.writerow(["Section", "Normalized Question", "Language", "Count", "Last Seen"])
    for item in insights["unanswered"]:
        writer.writerow([
            "Unanswered",
            sanitize_csv_val(item["normalized_question"]),
            sanitize_csv_val(item["detected_lang"]),
            sanitize_csv_val(item["count"]),
            sanitize_csv_val(item["last_seen"]),
        ])

    csv_data = out.getvalue()
    filename = f"faq_insights_{days}d_{datetime.datetime.utcnow().strftime('%Y%m%d')}.csv"
    return Response(
        content=csv_data.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
