import os
import re
import unicodedata
import yaml
from typing import Optional, Dict, Any, List
from app.core.config import settings

SAFETY_MESSAGES = {
    "en": "If someone feels unwell after chemical exposure, get medical help immediately. Call {number} or go to the nearest hospital. Do not wait for this website.",
    "hi": "यदि रसायनों के संपर्क में आने के बाद किसी की तबीयत खराब हो, तो तुरंत चिकित्सा सहायता लें। {number} पर कॉल करें या नज़दीकी अस्पताल जाएँ। इस वेबसाइट के जवाब का इंतज़ार न करें।",
    "kn": "ರಾಸಾಯನಿಕಗಳ ಸಂಪರ್ಕದ ನಂತರ ಯಾರಿಗಾದರೂ ಅನಾರೋಗ್ಯವಾದರೆ ತಕ್ಷಣ ವೈದ್ಯಕೀಯ ಸಹಾಯ ಪಡೆಯಿರಿ. {number} ಗೆ ಕರೆ ಮಾಡಿ ಅಥವಾ ಹತ್ತಿರದ ಆಸ್ಪತ್ರೆಗೆ ಹೋಗಿ. ಈ ವೆಬ್ಸೈಟ್ನ ಉತ್ತರಕ್ಕಾಗಿ ಕಾಯಬೇಡಿ.",
}

_SAFETY_CONFIG = None

def load_safety_config() -> Dict[str, Any]:
    global _SAFETY_CONFIG
    if _SAFETY_CONFIG is not None:
        return _SAFETY_CONFIG

    # Search candidates
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    candidates = [
        os.path.join(base_dir, "data", "faq_safety.yaml"),
        os.path.join(base_dir, "backend", "data", "faq_safety.yaml"),
        os.path.join("data", "faq_safety.yaml"),
        os.path.join("backend", "data", "faq_safety.yaml"),
    ]
    for p in candidates:
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    _SAFETY_CONFIG = yaml.safe_load(f) or {}
                    return _SAFETY_CONFIG
            except Exception:
                pass

    _SAFETY_CONFIG = {
        "emergency_keywords": {
            "en": ["poison", "poisoned", "swallowed pesticide", "drank pesticide", "vomiting after spraying", "fainted after spraying", "pesticide in eyes"],
            "hi": ["जहर", "ज़हर", "कीटनाशक पी", "उल्टी", "बेहोश", "विष"],
            "kn": ["ವಿಷ", "ಕೀಟನಾಶಕ ಕುಡಿ", "ವಾಂತಿ", "ಪ್ರಜ್ಞೆ ತಪ್ಪಿ"],
            "romanized": ["zehar", "zahar", "keetnashak pi", "ulti", "behosh", "visha", "keetanashaka kudi", "vanthi", "prajne thappi", "poison", "swallowed pesticide"]
        },
        "messages": SAFETY_MESSAGES,
    }
    return _SAFETY_CONFIG


def detect_script_language(text: str) -> str:
    """
    Language detection by script:
    Devanagari characters -> hi
    Kannada -> kn
    Otherwise en (Latin also covers romanized text).
    """
    if re.search(r"[\u0900-\u097F]", text):
        return "hi"
    if re.search(r"[\u0C80-\u0CFF]", text):
        return "kn"
    return "en"


def normalize_text(text: str) -> str:
    """
    Normalize: Unicode NFC, lowercase, strip punctuation, collapse spaces,
    keep Indic combining marks; max 300 chars; strip control characters.
    """
    if not text:
        return ""
    # Unicode NFC
    text = unicodedata.normalize("NFC", text)
    # Strip control characters
    text = "".join(ch for ch in text if unicodedata.category(ch)[0] != "C")
    # Lowercase
    text = text.lower()
    # Strip punctuation but keep alphanumeric, spaces, and Indic scripts
    text = re.sub(r"[^\w\s\u0900-\u097F\u0C80-\u0CFF]", " ", text)
    # Collapse whitespace
    text = re.sub(r"\s+", " ", text).strip()
    return text[:300]


def check_safety_emergency(question: str) -> Optional[Dict[str, Any]]:
    """
    Deterministic safety layer (runs first, no LLM).
    Checks for poisoning and chemical exposure keywords across en, hi, kn, and romanized forms.
    Returns emergency dict or None.
    """
    cfg = load_safety_config()
    keywords_dict = cfg.get("emergency_keywords", {})
    norm_q = normalize_text(question)
    detected_lang = detect_script_language(question)

    all_keywords = []
    for lang_k, kw_list in keywords_dict.items():
        if isinstance(kw_list, list):
            for kw in kw_list:
                all_keywords.append((normalize_text(kw), lang_k))

    # Match keyword
    matched = False
    for kw_norm, lang_k in all_keywords:
        if not kw_norm:
            continue
        # Substring or word match
        pattern = r"\b" + re.escape(kw_norm) + r"\b" if re.match(r"^[a-z0-9\s]+$", kw_norm) else re.escape(kw_norm)
        if re.search(pattern, norm_q):
            matched = True
            break

    if not matched:
        return None

    # Found emergency match
    emergency_number = str(getattr(settings, "EMERGENCY_NUMBER", "112") or "112")
    msg_template = SAFETY_MESSAGES.get(detected_lang, SAFETY_MESSAGES["en"])
    emergency_text = msg_template.format(number=emergency_number)

    return {
        "status": "emergency",
        "detected_lang": detected_lang,
        "emergency_text": emergency_text,
        "method": "safety",
        "score": 1.0,
        "can_start_case": False,
    }


check_faq_safety = check_safety_emergency
detect_language_by_script = detect_script_language
