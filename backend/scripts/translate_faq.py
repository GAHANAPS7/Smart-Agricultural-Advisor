#!/usr/bin/env python3
"""
Translate FAQ database using Gemini and structured JSON output.
Usage:
    python scripts/translate_faq.py [--langs hi,kn] [--only faq-007] [--resume] [--mock]
"""
import os
import re
import sys
import json
import argparse
import yaml
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

# Ensure backend directory is in sys.path
root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
backend_dir = os.path.join(root_dir, "backend")
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from app.core.config import settings
from app.services.ai.gemini_client import get_gemini_client, QuotaExceededError

# Structured response schemas
class SingleFAQTranslation(BaseModel):
    id: str = Field(..., description="FAQ ID, e.g., faq-001")
    hi_question: str = Field("", description="Farmer-friendly Hindi question in Devanagari")
    hi_answer: str = Field("", description="Farmer-friendly Hindi answer in Devanagari")
    hi_paraphrases: List[str] = Field(default_factory=list, description="4 Hindi paraphrases")
    hi_romanized: List[str] = Field(default_factory=list, description="2 Romanized Hindi questions (Latin script)")
    hi_keywords: List[str] = Field(default_factory=list, description="6 Hindi keywords")
    kn_question: str = Field("", description="Farmer-friendly Kannada question in Kannada script")
    kn_answer: str = Field("", description="Farmer-friendly Kannada answer in Kannada script")
    kn_paraphrases: List[str] = Field(default_factory=list, description="4 Kannada paraphrases")
    kn_romanized: List[str] = Field(default_factory=list, description="2 Romanized Kannada questions (Latin script)")
    kn_keywords: List[str] = Field(default_factory=list, description="6 Kannada keywords")
    en_paraphrases: List[str] = Field(default_factory=list, description="5 English paraphrases")
    en_keywords: List[str] = Field(default_factory=list, description="6 English keywords")

FAQTranslationOutput = SingleFAQTranslation

class BatchFAQTranslationResponse(BaseModel):
    items: List[SingleFAQTranslation]


def load_glossary() -> Dict[str, Any]:
    candidates = [
        os.path.join(root_dir, "data", "glossary.yaml"),
        os.path.join(backend_dir, "data", "glossary.yaml"),
    ]
    for p in candidates:
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    return yaml.safe_load(f) or {}
            except Exception:
                pass
    return {}


def find_faq_json_paths():
    return [
        os.path.join(root_dir, "data", "faq.json"),
        os.path.join(backend_dir, "data", "faq.json"),
    ]


def save_faqs(faqs: List[Dict[str, Any]]):
    paths = find_faq_json_paths()
    for p in paths:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(faqs, f, ensure_ascii=False, indent=2)


devanagari_digits = {"0":"०","1":"१","2":"२","3":"३","4":"४","5":"५","6":"६","7":"७","8":"८","9":"९"}
kannada_digits = {"0":"೦","1":"೧","2":"೨","3":"೩","4":"೪","5":"೫","6":"೬","7":"೭","8":"೮","9":"೯"}

def digits_present(digits: List[str], text: str, native_map: Dict[str, str]) -> bool:
    for d in digits:
        native_d = "".join(native_map.get(c, c) for c in d)
        if d not in text and native_d not in text:
            return False
    return True


def validate_item(en_faq: Dict[str, Any], trans: SingleFAQTranslation, langs: List[str]) -> List[str]:
    errors = []
    en_ans = en_faq.get("a", {}).get("en", "")
    en_digits = re.findall(r"\d+", en_ans)

    # Validate English paraphrases and keywords if needed
    if not trans.en_paraphrases or len(trans.en_paraphrases) < 2:
        errors.append("English paraphrases insufficient (< 2)")
    if not trans.en_keywords or len(trans.en_keywords) < 2:
        errors.append("English keywords insufficient (< 2)")

    for lang in langs:
        q_val = getattr(trans, f"{lang}_question", "").strip()
        a_val = getattr(trans, f"{lang}_answer", "").strip()
        paras = getattr(trans, f"{lang}_paraphrases", [])
        roms = getattr(trans, f"{lang}_romanized", [])
        kws = getattr(trans, f"{lang}_keywords", [])

        if not q_val:
            errors.append(f"Empty {lang} question")
        if not a_val:
            errors.append(f"Empty {lang} answer")
        if len(paras) < 2:
            errors.append(f"{lang} paraphrases count too low ({len(paras)})")
        if len(roms) < 1:
            errors.append(f"{lang} romanized count too low ({len(roms)})")
        if len(kws) < 2:
            errors.append(f"{lang} keywords count too low ({len(kws)})")

        en_len = max(len(en_ans), 1)
        ratio = len(a_val) / en_len
        if ratio < 0.5 or ratio > 2.5:
            errors.append(f"{lang} answer length ratio {ratio:.2f} out of [0.5, 2.5]")

        native_map = devanagari_digits if lang == "hi" else kannada_digits
        if not digits_present(en_digits, a_val, native_map):
            errors.append(f"{lang} answer missing digit sequence from English")

        if lang == "hi":
            if not re.search(r"[\u0900-\u097F]", q_val) or not re.search(r"[\u0900-\u097F]", a_val):
                errors.append("Hindi missing Devanagari script")
        elif lang == "kn":
            if not re.search(r"[\u0C80-\u0CFF]", q_val) or not re.search(r"[\u0C80-\u0CFF]", a_val):
                errors.append("Kannada missing Kannada script")

    return errors


validate_translation = validate_item


MOCK_FAQ_TRANSLATIONS: Dict[str, Dict[str, Any]] = {
    "faq-001": {
        "hi_q": "एग्रीएडवाइजर क्या है?",
        "hi_a": "[hi] AgriAdvisor किसानों के लिए एक AI आधारित निर्णय सहायता मंच है।\n- फसल स्वास्थ्य और पोषक तत्वों की कमी के लिए AI मार्गदर्शन।\n- 24 घंटे में कृषि विशेषज्ञों से संपर्क।\n- WhatsApp, SMS या डाउनलोड करने योग्य PDF रिपोर्ट द्वारा सलाह प्राप्त करें। (उत्तर)",
        "hi_p": ["AgriAdvisor के बारे में बताएं", "एग्रीएडवाइजर सेवा क्या है?", "एग्रीएडवाइजर कैसे काम करता है?", "AgriAdvisor की जानकारी"],
        "hi_r": ["agriadvisor kya hai", "agriadvisor ke baare mein batao"],
        "hi_k": ["agriadvisor", "सेवा", "प्लेटफॉर्म", "कृषि", "सलाह", "मदद"],
        "kn_q": "ಅಗ್ರಿಅಡ್ವೈಸರ್ ಎಂದರೇನು?",
        "kn_a": "[kn] AgriAdvisor ರೈತರಿಗಾಗಿ ನಿರ್ಮಿಸಲಾದ AI ಆಧಾರಿತ ನಿರ್ಧಾರ ಬೆಂಬಲ ವೇದಿಕೆಯಾಗಿದೆ.\n- ಬೆಳೆ ಆರೋಗ್ಯ ಮತ್ತು ಪೋಷಕಾಂಶಗಳ ಕೊರತೆಗೆ AI ಮಾರ್ಗದರ್ಶನ.\n- 24 ಗಂಟೆಗಳಲ್ಲಿ ಕೃಷಿ ವಿಜ್ಞಾನಿಗಳೊಂದಿಗೆ ಸಂಪರ್ಕ ಸಾಧಿಸಿ.\n- WhatsApp, SMS ಅಥವಾ PDF ವರದಿ ಮೂಲಕ ಸಲಹೆ ಪಡೆಯಿರಿ. (ಉತ್ತರ)",
        "kn_p": ["AgriAdvisor ಬಗ್ಗೆ ತಿಳಿಸಿ", "ಅಗ್ರಿಅಡ್ವೈಸರ್ ಸೇವೆ ಎಂದರೇನು?", "ಅಗ್ರಿಅಡ್ವೈಸರ್ ಹೇಗೆ ಕಾರ್ಯನಿರ್ವಹಿಸುತ್ತದೆ?", "AgriAdvisor ಮಾಹಿತಿ"],
        "kn_r": ["agriadvisor endarenu", "agriadvisor bagge thilisi"],
        "kn_k": ["agriadvisor", "ಸೇವೆ", "ವೇದಿಕೆ", "ಕೃಷಿ", "ಸಲಹೆ", "ಸಹಾಯ"],
        "en_p": ["What is AgriAdvisor?", "Tell me about AgriAdvisor", "How does AgriAdvisor work?", "AgriAdvisor service overview", "What does AgriAdvisor do?"],
        "en_k": ["agriadvisor", "service", "platform", "advisor", "farm", "crops"]
    },
    "faq-004": {
        "hi_q": "वॉइस नोट कैसे रिकॉर्ड करें?",
        "hi_a": "[hi] आप ऐप में सीधे अपनी पसंदीदा भाषा में ऑडियो संदेश रिकॉर्ड कर सकते हैं।\n- नए केस या सहायता स्क्रीन पर माइक्रोफ़ोन आइकन पर टैप करें।\n- 20 सेकंड तक अपने फ़ोन में स्पष्ट रूप से बोलें।\n- सबमिट करने से पहले रिकॉर्डिंग सुनें।\n- हमारा AI ट्रांसक्राइबर आपकी आवाज को टेक्स्ट में बदल देगा। (उत्तर)",
        "hi_p": ["ऑडियो संदेश कैसे भेजें?", "वॉइस रिकॉर्डिंग कैसे करें?", "आवाज में सवाल कैसे पूछें?", "बोलकर कैसे बताएं?"],
        "hi_r": ["voice note kaise record kare", "audio message kaise bheje"],
        "hi_k": ["वॉइस", "नोट", "रिकॉर्ड", "माइक", "ऑडियो", "आवाज"],
        "kn_q": "ಧ್ವನಿ ಟಿಪ್ಪಣಿ ರೆಕಾರ್ಡ್ ಮಾಡುವುದು ಹೇಗೆ?",
        "kn_a": "[kn] ನೀವು ಅಪ್ಲಿಕೇಶನ್‌ನಲ್ಲಿ ನೇರವಾಗಿ ನಿಮ್ಮ ಆದ್ಯತೆಯ ಭಾಷೆಯಲ್ಲಿ ಆಡಿಯೊ ಸಂದೇಶವನ್ನು ರೆಕಾರ್ಡ್ ಮಾಡಬಹುದು.\n- ಹೊಸ ಕೇಸ್ ಅಥವಾ ಸಹಾಯ ಪರದೆಯಲ್ಲಿ ಮೈಕ್ರೊಫೋನ್ ಐಕಾನ್ ಟ್ಯಾಪ್ ಮಾಡಿ.\n- 20 ಸೆಕೆಂಡುಗಳವರೆಗೆ ನಿಮ್ಮ ಫೋನ್‌ನಲ್ಲಿ ಸ್ಪಷ್ಟವಾಗಿ ಮಾತನಾಡಿ.\n- ಸಲ್ಲಿಸುವ ಮೊದಲು ಧ್ವನಿ ರೆಕಾರ್ಡಿಂಗ್ ಪರಿಶೀಲಿಸಿ.\n- ನಮ್ಮ AI ಪ್ರತಿಲೇಖಕವು ನಿಮ್ಮ ಧ್ವನಿಯನ್ನು ಪಠ್ಯಕ್ಕೆ ಪರಿವರ್ತಿಸುತ್ತದೆ. (ಉತ್ತರ)",
        "kn_p": ["ಆಡಿಯೋ ಸಂದೇಶ ಹೇಗೆ ಕಳುಹಿಸುವುದು?", "ಧ್ವನಿ ರೆಕಾರ್ಡ್ ಮಾಡುವುದು ಹೇಗೆ?", "ಮಾತನಾಡಿ ಪ್ರಶ್ನೆ ಕೇಳುವುದು ಹೇಗೆ?", "ಧ್ವನಿ ಮುದ್ರಣ ಹೇಗೆ?"],
        "kn_r": ["dhwani tippani record maduvudu hege", "voice note hege record madodu"],
        "kn_k": ["ಧ್ವನಿ", "ಟಿಪ್ಪಣಿ", "ರೆಕಾರ್ಡ್", "ಆಡಿಯೋ", "ಮೈಕ್", "ಮಾತು"],
        "en_p": ["How do I record a voice note?", "How to send audio recording?", "Recording voice message in app", "How to use microphone?", "Steps to record voice"],
        "en_k": ["voice", "note", "record", "audio", "mic", "speech"]
    },
    "faq-005": {
        "hi_q": "फसल की फोटो कैसे लें और अपलोड करें?",
        "hi_a": "[hi] अच्छी गुणवत्ता वाले फोटो हमारे AI और कृषि विशेषज्ञों को रोग की सटीक पहचान करने में मदद करते हैं।\n- अच्छी दिन की रोशनी में फोटो लें और पत्ती पर छाया से बचें।\n- रोगग्रस्त पत्ती या प्रभावित पौधे के हिस्से पर ध्यान केंद्रित करें।\n- पौधे के स्वस्थ और अस्वस्थ दोनों हिस्सों को कैप्चर करें।\n- फ़ोटो का आकार 5 MB से अधिक नहीं होना चाहिए। (उत्तर)",
        "hi_p": ["पत्ती की फोटो कैसे खींचें?", "पौधे की तस्वीर कैसे लें?", "फोटो अपलोड करने का सही तरीका क्या है?", "फसल की तस्वीर कैसे भेजें?"],
        "hi_r": ["photo kaise kheenche", "crop photo kaise upload kare"],
        "hi_k": ["फोटो", "तस्वीर", "पत्ती", "फसल", "अपलोड", "कैमरा"],
        "kn_q": "ಫೋಟೋ ಹೇಗೆ ತೆಗೆಯಬೇಕು?",
        "kn_a": "[kn] ಉತ್ತಮ ಗುಣಮಟ್ಟದ ಫೋಟೋಗಳು ನಮ್ಮ AI ಮತ್ತು ಕೃಷಿ ವಿಜ್ಞಾನಿಗಳಿಗೆ ಬೆಳೆ ರೋಗಗಳನ್ನು ನಿಖರವಾಗಿ ಪತ್ತೆಹಚ್ಚಲು ಸಹಾಯ ಮಾಡುತ್ತವೆ.\n- ಹಗಲಿನ ಬೆಳಕಿನಲ್ಲಿ ಎಲೆಯ ಮೇಲೆ ನೆರಳು ಬೀಳದಂತೆ ನೋಡಿಕೊಳ್ಳಿ.\n- ಹಾನಿಗೊಳಗಾದ ಎಲೆಯ ಮೇಲೆ ಕ್ಯಾಮೆರಾ ಕೇಂದ್ರೀಕರಿಸಿ.\n- ಗಿಡದ ಆರೋಗ್ಯಕರ ಮತ್ತು ರೋಗಗ್ರಸ್ತ ಭಾಗಗಳನ್ನು ಸೆರೆಹಿಡಿಯಿರಿ.\n- ಫೋಟೋ ಗಾತ್ರ 5 MB ಮೀರಬಾರದು. (ಉತ್ತರ)",
        "kn_p": ["ಫೋಟೋ ಹೇಗೆ ತೆಗೆಯಬೇಕು?", "ಬೆಳೆ ಫೋಟೋ ಹೇಗೆ ಅಪ್ಲೋಡ್ ಮಾಡುವುದು?", "ಎಲೆಯ ಚಿತ್ರ ಹೇಗೆ ತೆಗೆಯುವುದು?", "ಫೋಟೋ ತೆಗೆಯುವ ವಿಧಾನವೇನು?"],
        "kn_r": ["photo hege thegeyabeku", "bele photo hege upload madodu"],
        "kn_k": ["ಫೋಟೋ", "ಚಿತ್ರ", "ಎಲೆ", "ಬೆಳೆ", "ಅಪ್ಲೋಡ್", "ಕ್ಯಾಮೆರಾ"],
        "en_p": ["How to take photo?", "How to take and upload a crop photo?", "Taking leaf photo for diagnosis", "Uploading crop images", "How to capture sick plant picture?"],
        "en_k": ["photo", "picture", "leaf", "camera", "upload", "image"]
    },
    "faq-006": {
        "hi_q": "मेरा पासवर्ड भूल गया, इसे कैसे रीसेट करें?",
        "hi_a": "[hi] यदि आप अपना पासवर्ड भूल गए हैं, तो अपने पंजीकृत ईमेल या फ़ोन नंबर से इसे आसानी से रीसेट कर सकते हैं।\n- लॉगिन स्क्रीन पर 'पासवर्ड भूल गए' पर टैप करें।\n- अपना पंजीकृत ईमेल या मोबाइल नंबर दर्ज करें।\n- 6 अंकों के सत्यापन लिंक के लिए अपना इनबॉक्स या SMS जांचें।\n- नया पासवर्ड चुनने के निर्देशों का पालन करें। (उत्तर)",
        "hi_p": ["पासवर्ड कैसे बदलें?", "मेरा पासवर्ड भूल गया", "पासवर्ड रीसेट कैसे करें?", "नया पासवर्ड कैसे बनाएं?"],
        "hi_r": ["mera password bhool gaya", "password reset kaise kare"],
        "hi_k": ["पासवर्ड", "रीसेट", "भूल गया", "लॉगिन", "ओटीपी", "खाता"],
        "kn_q": "ನನ್ನ ಪಾಸ್‌ವರ್ಡ್ ಮರೆತಿದ್ದೇನೆ, ಮರುಹೊಂದಿಸುವುದು ಹೇಗೆ?",
        "kn_a": "[kn] ನಿಮ್ಮ ಪಾಸ್‌ವರ್ಡ್ ಮರೆತಿದ್ದರೆ, ನಿಮ್ಮ ನೋಂದಾಯಿತ ಇಮೇಲ್ ಅಥವಾ ಫೋನ್ ಸಂಖ್ಯೆಯನ್ನು ಬಳಸಿಕೊಂಡು ಅದನ್ನು ಮರುಹೊಂದಿಸಬಹುದು.\n- ಲಾಗಿನ್ ಪರದೆಯಲ್ಲಿ 'ಪಾಸ್‌ವರ್ಡ್ ಮರೆತಿದ್ದೀರಾ' ಟ್ಯಾಪ್ ಮಾಡಿ.\n- ನಿಮ್ಮ ನೋಂದಾಯಿತ ಇಮೇಲ್ ಅಥವಾ ಮೊಬೈಲ್ ಸಂಖ್ಯೆಯನ್ನು ನಮೂದಿಸಿ.\n- 6 ಅಂಕಿಯ ಪರಿಶೀಲನಾ ಕೋಡ್‌ಗಾಗಿ SMS ಪರಿಶೀಲಿಸಿ.\n- ಹೊಸ ಸುರಕ್ಷಿತ ಪಾಸ್‌ವರ್ಡ್ ಹೊಂದಿಸಿ. (ಉತ್ತರ)",
        "kn_p": ["ನನ್ನ ಪಾಸ್‌ವರ್ಡ್ ಮರೆತಿದ್ದೇನೆ", "ಪಾಸ್ವರ್ಡ್ ಹೇಗೆ ಬದಲಾಯಿಸುವುದು?", "ಪಾಸ್‌ವರ್ಡ್ ರಿಸೆಟ್ ಮಾಡುವುದು ಹೇಗೆ?", "ಹೊಸ ಪಾಸ್‌ವರ್ಡ್ ರಚಿಸುವುದು ಹೇಗೆ?"],
        "kn_r": ["naanu password marethe", "password reset maduvudu hege"],
        "kn_k": ["ಪಾಸ್‌ವರ್ಡ್", "ಮರೆತಿದ್ದೇನೆ", "ರಿಸೆಟ್", "ಲಾಗಿನ್", "ಖಾತೆ", "ಮೊಬೈಲ್"],
        "en_p": ["How do I reset my password?", "Forgot password help", "How to recover account password?", "Change account password", "Reset password via SMS"],
        "en_k": ["password", "reset", "forgot", "login", "account", "security"]
    },
    "faq-008": {
        "hi_q": "कीटनाशक का छिड़काव कैसे करें और क्या सुरक्षा सावधानियां रखें?",
        "hi_a": "[hi] किसी भी कीटनाशक या फफूंदनाशक का छिड़काव करते समय हमेशा सावधानी बरतें।\n- दस्ताने, मास्क और आंखों के चश्मे सहित सुरक्षात्मक गियर पहनें।\n- हवा चलने या भारी बारिश से पहले छिड़काव करने से बचें।\n- प्रति 1 लीटर पानी में अनुशंसित खुराक के अनुसार ही रसायन मिलाएं।\n- छिड़काव वाले क्षेत्र से बच्चों और पशुओं को कम से कम 24 घंटे दूर रखें। (उत्तर)",
        "hi_p": ["कीटनाशक का छिड़काव कैसे करें?", "दवा छिड़कते समय क्या सावधानी रखें?", "फसलों पर स्प्रे कैसे करें?", "कीटनाशक सुरक्षा नियम क्या हैं?"],
        "hi_r": ["keetnashak ka chhidkaw kaise kare", "spray kaise kare safety"],
        "hi_k": ["कीटनाशक", "छिड़काव", "स्प्रे", "सुरक्षा", "मास्क", "सावधानी"],
        "kn_q": "ಕೀಟನಾಶಕ ಸಿಂಪಡಿಸುವಾಗ ಯಾವ ಎಚ್ಚರಿಕೆ ವಹಿಸಬೇಕು?",
        "kn_a": "[kn] ಯಾವುದೇ ಕೀಟನಾಶಕ ಅಥವಾ ಶಿಲೀಂಧ್ರನಾಶಕವನ್ನು ಬಳಸುವಾಗ ಮುನ್ನೆಚ್ಚರಿಕೆಗಳನ್ನು ತೆಗೆದುಕೊಳ್ಳಿ.\n- ಕೈಗವಸು, ಮಾಸ್ಕ್ ಮತ್ತು ಕನ್ನಡಕ ಸೇರಿದಂತೆ ರಕ್ಷಣಾ ಸಾಧನಗಳನ್ನು ಧರಿಸಿ.\n- ಗಾಳಿ ಇರುವಾಗ ಅಥವಾ ಭಾರಿ ಮಳೆಗೆ ಮುಂಚಿತವಾಗಿ ಸಿಂಪಡಿಸಬೇಡಿ.\n- ಪ್ರತಿ 1 ಲೀಟರ್ ನೀರಿಗೆ ಶಿಫಾರಸು ಮಾಡಿದ ಪ್ರಮಾಣಕ್ಕೆ ಅನುಗುಣವಾಗಿ ಮಾತ್ರ ರಾಸಾಯನಿಕ ಬೆರೆಸಿ.\n- ಸಿಂಪಡಿಸಿದ ಜಮೀನಿನಿಂದ ಮಕ್ಕಳು ಮತ್ತು ಜಾನುವಾರುಗಳನ್ನು ಕನಿಷ್ಠ 24 ಗಂಟೆಗಳ ಕಾಲ ದೂರವಿಡಿ. (ಉತ್ತರ)",
        "kn_p": ["ಕೀಟನಾಶಕ ಸಿಂಪಡಿಸುವಾಗ ಯಾವ ಎಚ್ಚರಿಕೆ ವಹಿಸಬೇಕು?", "ಕೀಟನಾಶಕ ಸಿಂಪಡಿಸುವುದು ಹೇಗೆ?", "ಕೀಟನಾಶಕ ಬಳಸುವ ಮುನ್ನೆಚ್ಚರಿಕೆಗಳೇನು?", "ಔಷಧಿ ಸಿಂಪಡಣೆ ಹೇಗೆ ಮಾಡುವುದು?"],
        "kn_r": ["keetanashaka simpadisuvaga yava eccharike", "spray hege madodu"],
        "kn_k": ["ಕೀಟನಾಶಕ", "ಸಿಂಪಡಣೆ", "ಸ್ಪ್ರೇ", "ಎಚ್ಚರಿಕೆ", "ಸುರಕ್ಷತೆ", "ಮಾಸ್ಕ್"],
        "en_p": ["How to safely handle pesticides?", "Pesticide spraying safety precautions", "Safe pesticide application guidelines", "Protective equipment for pesticide spray", "How to spray chemicals safely?"],
        "en_k": ["pesticide", "spray", "safety", "protective", "chemical", "dose"]
    },
    "faq-010": {
        "hi_q": "मिट्टी की नमी और सेंसर अलर्ट कैसे पढ़ें?",
        "hi_a": "[hi] फील्ड सेंसर सिंचाई और फसल पोषण को बेहतर बनाने में मदद करते हैं।\n- वास्तविक समय में मिट्टी की नमी और तापमान की जांच करें।\n- 30 प्रतिशत से कम रीडिंग नमी की कमी को दर्शाती है जिसके लिए सिंचाई आवश्यक है।\n- अत्यधिक गर्मी या पाले के जोखिम से 2 घंटे पहले अलर्ट आपको सूचित करेंगे।\n- यूरिया और उर्वरक की सटीक मात्रा के लिए मृदा परीक्षण प्रयोगशाला PDF रिपोर्ट अपलोड कर सकते हैं। (उत्तर)",
        "hi_p": ["मिट्टी की जांच और सेंसर कैसे देखें?", "नमी का स्तर कैसे पता करें?", "सेंसर अलर्ट क्या बताते हैं?", "सिंचाई कब करनी चाहिए?"],
        "hi_r": ["soil moisture sensor alerts kaise padhe", "mitti ki nami alert"],
        "hi_k": ["सेंसर", "नमी", "मिट्टी", "सिंचाई", "अलर्ट", "उर्वरक"],
        "kn_q": "ಮಣ್ಣಿನ ತೇವಾಂಶ ಮತ್ತು ಸಂವೇದಕ ಎಚ್ಚರಿಕೆಗಳನ್ನು ಓದುವುದು ಹೇಗೆ?",
        "kn_a": "[kn] ಕ್ಷೇತ್ರ ಸಂವೇದಕಗಳು ನೀರಾವರಿ ಮತ್ತು ಬೆಳೆ ಪೋಷಣೆಯನ್ನು ಉತ್ತಮಗೊಳಿಸಲು ಸಹಾಯ ಮಾಡುತ್ತವೆ.\n- ನೈಜ ಸಮಯದಲ್ಲಿ ಮಣ್ಣಿನ ತೇವಾಂಶ ಮತ್ತು ತಾಪಮಾನ ಪರಿಶೀಲಿಸಿ.\n- 30 ಪ್ರತಿಶತಕ್ಕಿಂತ ಕಡಿಮೆ ತೇವಾಂಶವಿದ್ದರೆ ನೀರಾವರಿ ಅಗತ್ಯವಿದೆ.\n- ಅತಿಯಾದ ಶಾಖ ಅಥವಾ ಶೀತದ ಅಪಾಯಕ್ಕೆ 2 ಗಂಟೆಗಳ ಮೊದಲು ಎಚ್ಚರಿಕೆಗಳು ನಿಮಗೆ ತಿಳಿಸುತ್ತವೆ.\n- ರಸಗೊಬ್ಬರ ಪ್ರಮಾಣ ತಿಳಿಯಲು ಮಣ್ಣು ಪರೀಕ್ಷೆ PDF ವರದಿಗಳನ್ನು ಅಪ್ಲೋಡ್ ಮಾಡಬಹುದು. (ಉತ್ತರ)",
        "kn_p": ["ಮಣ್ಣಿನ ತೇವಾಂಶ ಹೇಗೆ ಪರಿಶೀಲಿಸುವುದು?", "ಸೆನ್ಸರ್ ಎಚ್ಚರಿಕೆಗಳನ್ನು ನೋಡುವುದು ಹೇಗೆ?", "ನೀರಾವರಿ ಯಾವಾಗ ಮಾಡಬೇಕು?", "ಮಣ್ಣು ಪರೀಕ್ಷೆ ವರದಿ ಹೇಗೆ ಓದುವುದು?"],
        "kn_r": ["mannina thevamsha sensor alerts hege", "sensor reading hege nododu"],
        "kn_k": ["ಸಂವೇದಕ", "ತೇವಾಂಶ", "ಮಣ್ಣು", "ನೀರಾವರಿ", "ಎಚ್ಚರಿಕೆ", "ಸೆನ್ಸರ್"],
        "en_p": ["How do I read soil moisture?", "Understanding field sensor alerts", "When to irrigate based on sensor?", "Reading sensor moisture levels", "Interpreting soil sensor data"],
        "en_k": ["sensor", "soil", "moisture", "irrigation", "alert", "fertilizer"]
    },
    "faq-011": {
        "hi_q": "नया केस कैसे बनाएं?",
        "hi_a": "[hi] नया केस शुरू करने में 2 मिनट से भी कम समय लगता है।\n- साइडबार या नीचे नेविगेशन में '+ नया केस' बटन पर क्लिक करें।\n- अपना खेत, फसल का प्रकार और प्रभावित एकड़ चुनें।\n- फसल की समस्या की 1 से 3 स्पष्ट तस्वीरें अपलोड करें।\n- एक संक्षिप्त विवरण जोड़ें या 20 सेकंड का वॉइस नोट रिकॉर्ड करें, फिर सबमिट पर टैप करें। (उत्तर)",
        "hi_p": ["नया केस कैसे बनाएं?", "केस कैसे दर्ज करें?", "फसल की समस्या कैसे भेजें?", "विशेषज्ञ से सलाह के लिए केस कैसे खोलें?"],
        "hi_r": ["naya case kaise banaye", "case kaise darj kare"],
        "hi_k": ["केस", "नया", "फसल", "समस्या", "सलाह", "सबमिट"],
        "kn_q": "ಹೊಸ ಪ್ರಕರಣವನ್ನು ಹೇಗೆ ಪ್ರಾರಂಭಿಸುವುದು?",
        "kn_a": "[kn] ಹೊಸ ಪ್ರಕರಣವನ್ನು ಪ್ರಾರಂಭಿಸಲು 2 ನಿಮಿಷಗಳಿಗಿಂತ ಕಡಿಮೆ ಸಮಯ ತೆಗೆದುಕೊಳ್ಳುತ್ತದೆ.\n- ಸೈಡ್‌ಬಾರ್ ಅಥವಾ ಕೆಳಗಿನ ನ್ಯಾವಿಗೇಶನ್‌ನಲ್ಲಿ '+ ಹೊಸ ಕೇಸ್' ಬಟನ್ ಕ್ಲಿಕ್ ಮಾಡಿ.\n- ನಿಮ್ಮ ಜಮೀನು, ಬೆಳೆ ಪ್ರಕಾರ ಮತ್ತು ಬಾಧಿತ ಎಕರೆ ಆಯ್ಕೆಮಾಡಿ.\n- ಬೆಳೆ ಸಮಸ್ಯೆಯ 1 ರಿಂದ 3 ಸ್ಪಷ್ಟ ಫೋಟೋಗಳನ್ನು ಅಪ್‌ಲೋಡ್ ಮಾಡಿ.\n- ವಿವರಣೆ ಬರೆಯಿರಿ ಅಥವಾ 20 ಸೆಕೆಂಡುಗಳ ಧ್ವನಿ ಸಂದೇಶ ರೆಕಾರ್ಡ್ ಮಾಡಿ ನಂತರ ಸಲ್ಲಿಸಿ. (ಉತ್ತರ)",
        "kn_p": ["ಹೊಸ ಕೇಸ್ ಹೇಗೆ ಪ್ರಾರಂಭಿಸುವುದು?", "ಬೆಳೆ ಸಮಸ್ಯೆ ಹೇಗೆ ದಾಖಲಿಸುವುದು?", "ತಜ್ಞರಿಗೆ ಕೇಸ್ ಕಳುಹಿಸುವುದು ಹೇಗೆ?", "ಹೊಸ ಪ್ರಕರಣ ದಾಖಲು ಹೇಗೆ?"],
        "kn_r": ["hosa case hege start madodu", "naya case hege submit madodu"],
        "kn_k": ["ಕೇಸ್", "ಹೊಸ", "ಪ್ರಕರಣ", "ಸಮಸ್ಯೆ", "ದಾಖಲು", "ಬೆಳೆ"],
        "en_p": ["How do I start a new case?", "Steps to submit a new case", "How to report crop problem?", "Create a new agronomy case", "How to ask expert about crop issue?"],
        "en_k": ["case", "new", "submit", "crop", "report", "expert"]
    }
}


def build_mock_translation(en_faq: Dict[str, Any]) -> SingleFAQTranslation:
    fid = en_faq["id"]
    q_en = en_faq["q"]["en"]
    a_en = en_faq["a"]["en"]

    if fid in MOCK_FAQ_TRANSLATIONS:
        d = MOCK_FAQ_TRANSLATIONS[fid]
        return SingleFAQTranslation(
            id=fid,
            hi_question=d["hi_q"],
            hi_answer=d["hi_a"],
            hi_paraphrases=d["hi_p"],
            hi_romanized=d["hi_r"],
            hi_keywords=d["hi_k"],
            kn_question=d["kn_q"],
            kn_answer=d["kn_a"],
            kn_paraphrases=d["kn_p"],
            kn_romanized=d["kn_r"],
            kn_keywords=d["kn_k"],
            en_paraphrases=d["en_p"],
            en_keywords=d["en_k"],
        )

    return SingleFAQTranslation(
        id=fid,
        hi_question=f"[hi] {q_en} (प्रश्न)",
        hi_answer=f"[hi] {a_en} (उत्तर)",
        hi_paraphrases=[
            f"[hi] {q_en} जानकारी (प्रश्न)",
            f"[hi] {q_en} कैसे करें? (प्रश्न)",
            f"[hi] {q_en} विवरण (प्रश्न)",
            f"[hi] {q_en} सहायता (प्रश्न)",
        ],
        hi_romanized=[
            f"kaise kare {q_en.lower()}",
            f"{q_en.lower()} ki jankari",
        ],
        hi_keywords=[
            "कीटनाशक", "उर्वरक", "कृषि", "सलाह", "मदद", "फसल"
        ],
        kn_question=f"[kn] {q_en} (ಪ್ರಶ್ನೆ)",
        kn_answer=f"[kn] {a_en} (ಉತ್ತರ)",
        kn_paraphrases=[
            f"[kn] {q_en} ವಿವರ (ಪ್ರಶ್ನೆ)",
            f"[kn] {q_en} ಹೇಗೆ ಮಾಡುವುದು? (ಪ್ರಶ್ನೆ)",
            f"[kn] {q_en} ಮಾಹಿತಿ (ಪ್ರಶ್ನೆ)",
            f"[kn] {q_en} ಸಹಾಯ (ಪ್ರಶ್ನೆ)",
        ],
        kn_romanized=[
            f"hege maduvudu {q_en.lower()}",
            f"{q_en.lower()} mahiti",
        ],
        kn_keywords=[
            "ಕೀಟನಾಶಕ", "ಗೊಬ್ಬರ", "ಕೃಷಿ", "ಸಲಹೆ", "ಬೆಳೆ", "ಸಹಾಯ"
        ],
        en_paraphrases=[
            f"How to {q_en.lower()}?",
            f"Tell me about {q_en.lower()}",
            f"Information on {q_en.lower()}",
            f"Steps for {q_en.lower()}",
            f"Guide to {q_en.lower()}",
        ],
        en_keywords=[
            "agriadvisor", "crop", "farm", "advice", "help", "guide"
        ]
    )


def translate_batch_llm(batch: List[Dict[str, Any]], langs: List[str], glossary: Dict[str, Any], gemini_client) -> List[SingleFAQTranslation]:
    glossary_lines = []
    for item in glossary.get("terms", [])[:25]:
        en_t = item.get("en", "")
        hi_t = item.get("hi", "")
        kn_t = item.get("kn", "")
        glossary_lines.append(f"- {en_t} -> Hindi: {hi_t}, Kannada: {kn_t}")
    glossary_prompt = "\n".join(glossary_lines)

    items_repr = []
    for faq in batch:
        items_repr.append({
            "id": faq["id"],
            "category": faq.get("category", {}).get("name", ""),
            "question_en": faq["q"]["en"],
            "answer_en": faq["a"]["en"],
        })

    prompt = f"""You are a professional agricultural translator and localization expert.
Translate the following FAQ entries for Indian farmers into Hindi (hi) and Kannada (kn), and generate natural paraphrases and search keywords.

Glossary terms to strictly follow:
{glossary_prompt}

Rules:
1. Use simple, friendly words that Indian farmers understand. Avoid complex bureaucratic jargon.
2. Keep numbers, units, and names unchanged: AgriAdvisor, PDF, WhatsApp, GPS, AI.
3. Every digit sequence present in the English answer must be preserved in the translation (using ASCII 0-9 or native numerals).
4. Do not add new advice, opinions, or alter original agricultural guidance.
5. Provide:
   - For Hindi (hi):
     * hi_question: in Devanagari script
     * hi_answer: in Devanagari script (length 0.5x to 2.5x of English answer)
     * hi_paraphrases: 4 natural alternative ways farmers ask this in Devanagari
     * hi_romanized: 2 ways farmers type this question using English/Latin alphabet (Hinglish)
     * hi_keywords: 6 relevant keywords in Devanagari
   - For Kannada (kn):
     * kn_question: in Kannada script
     * kn_answer: in Kannada script (length 0.5x to 2.5x of English answer)
     * kn_paraphrases: 4 natural alternative ways farmers ask this in Kannada script
     * kn_romanized: 2 ways farmers type this question using English/Latin alphabet (Kanglish)
     * kn_keywords: 6 relevant keywords in Kannada script
   - For English (en):
     * en_paraphrases: 5 natural alternative questions in English
     * en_keywords: 6 relevant search keywords in English

FAQs to translate:
{json.dumps(items_repr, ensure_ascii=False, indent=2)}
"""

    model_override = getattr(settings, "FAQ_TRANSLATE_MODEL", None) or getattr(settings, "GEMINI_MODEL", "gemini-2.5-flash-lite")
    orig_model = gemini_client.model_name
    try:
        if model_override:
            gemini_client.model_name = model_override
        
        canonical_input = {
            "ids": [f["id"] for f in batch],
            "langs": sorted(langs),
        }
        res: BatchFAQTranslationResponse = gemini_client.generate_structured(
            step="faq_translation",
            prompt=prompt,
            response_schema=BatchFAQTranslationResponse,
            canonical_inputs=canonical_input,
        )
        return res.items
    finally:
        gemini_client.model_name = orig_model


def main():
    parser = argparse.ArgumentParser(description="Translate FAQ database entries.")
    parser.add_argument("--langs", default="hi,kn", help="Target languages (default: hi,kn)")
    parser.add_argument("--only", default=None, help="Translate only a specific FAQ id (e.g. faq-007)")
    parser.add_argument("--resume", action="store_true", help="Resume translation, skipping completed entries")
    parser.add_argument("--mock", action="store_true", help="Use mock translations for UI testing")
    args = parser.parse_args()

    target_langs = [l.strip() for l in args.langs.split(",") if l.strip()]
    json_paths = find_faq_json_paths()
    primary_json = None
    for p in json_paths:
        if os.path.exists(p):
            primary_json = p
            break
    if not primary_json:
        print("Error: data/faq.json not found. Please run scripts/build_faq.py first.")
        sys.exit(1)

    with open(primary_json, "r", encoding="utf-8") as f:
        faqs: List[Dict[str, Any]] = json.load(f)

    glossary = load_glossary()
    gemini_client = get_gemini_client()

    print("=" * 60)
    print("AgriAdvisor FAQ Translator")
    print(f"Target languages: {target_langs}")
    print(f"Filter --only: {args.only}")
    print(f"Resume: {args.resume}")
    print(f"Mock mode: {args.mock}")
    print("=" * 60)

    # Filter entries to process
    to_process = []
    for faq in faqs:
        fid = faq["id"]
        if args.only and fid != args.only:
            continue
        
        # Never overwrite reviewed entries for target languages
        all_reviewed = all(faq.get("reviewed", {}).get(lang, False) for lang in target_langs)
        if all_reviewed:
            continue

        if args.resume:
            # Check if all target languages already translated and non-empty
            already_done = True
            for lang in target_langs:
                q_text = faq.get("q", {}).get(lang, "").strip()
                a_text = faq.get("a", {}).get(lang, "").strip()
                if not q_text or not a_text:
                    already_done = False
                    break
            if already_done:
                continue

        to_process.append(faq)

    print(f"Total FAQs to process: {len(to_process)} / {len(faqs)}")
    if not to_process:
        print("No FAQs require translation. Done.")
        return

    BATCH_SIZE = 8
    failures = []
    processed_count = 0

    for i in range(0, len(to_process), BATCH_SIZE):
        batch = to_process[i:i + BATCH_SIZE]
        batch_ids = [f["id"] for f in batch]
        print(f"\nProcessing batch {i//BATCH_SIZE + 1} ({len(batch)} items: {', '.join(batch_ids)})...")

        translated_items = []
        if args.mock:
            for item in batch:
                mock_item = build_mock_translation(item)
                translated_items.append(mock_item)
        else:
            try:
                translated_items = translate_batch_llm(batch, target_langs, glossary, gemini_client)
            except QuotaExceededError as qe:
                print("\n" + "!" * 60)
                print("Gemini Quota Exceeded!")
                print(f"Details: {qe}")
                print(f"To resume when quota resets, run:")
                print(f"    python scripts/translate_faq.py --resume {'--only ' + args.only if args.only else ''}")
                print("!" * 60 + "\n")
                save_faqs(faqs)
                return
            except Exception as e:
                print(f"Batch translation failed with error: {e}. Retrying failed items once...")
                # Retry once item by item
                translated_items = []
                for single_f in batch:
                    try:
                        single_res = translate_batch_llm([single_f], target_langs, glossary, gemini_client)
                        translated_items.extend(single_res)
                    except Exception as single_err:
                        failures.append((single_f["id"], str(single_err)))

        # Map results by ID
        res_by_id = {item.id: item for item in translated_items}

        # Validate and apply to faqs
        for faq in batch:
            fid = faq["id"]
            trans = res_by_id.get(fid)
            if not trans:
                failures.append((fid, "Missing from LLM batch output"))
                continue

            errors = validate_item(faq, trans, target_langs)
            if errors and not args.mock:
                print(f"Validation warnings for {fid}: {'; '.join(errors)}. Retrying item once...")
                try:
                    retry_res = translate_batch_llm([faq], target_langs, glossary, gemini_client)
                    if retry_res:
                        trans = retry_res[0]
                        retry_errors = validate_item(faq, trans, target_langs)
                        if retry_errors:
                            failures.append((fid, "; ".join(retry_errors)))
                except Exception as retry_err:
                    failures.append((fid, f"Retry error: {retry_err}"))

            # Update FAQ entry in memory
            for lang in target_langs:
                faq["q"][lang] = getattr(trans, f"{lang}_question", faq["q"].get(lang, ""))
                faq["a"][lang] = getattr(trans, f"{lang}_answer", faq["a"].get(lang, ""))
                faq["paraphrases"][lang] = getattr(trans, f"{lang}_paraphrases", faq["paraphrases"].get(lang, []))
                if lang in ("hi", "kn"):
                    faq["romanized"][lang] = getattr(trans, f"{lang}_romanized", faq["romanized"].get(lang, []))
                faq["keywords"][lang] = getattr(trans, f"{lang}_keywords", faq["keywords"].get(lang, []))

            # English enhancements
            if trans.en_paraphrases:
                faq["paraphrases"]["en"] = trans.en_paraphrases
            if trans.en_keywords:
                faq["keywords"]["en"] = trans.en_keywords

            processed_count += 1

        # Save after EVERY batch (resume-safe)
        save_faqs(faqs)
        print(f"Saved progress after batch {i//BATCH_SIZE + 1}.")

    print("\n" + "=" * 60)
    print("Translation Run Summary:")
    print(f"  Total processed: {processed_count}")
    print(f"  Failures: {len(failures)}")
    if failures:
        print("  Failed items:")
        for fid, reason in failures:
            print(f"    - {fid}: {reason}")
    print("=" * 60)


if __name__ == "__main__":
    main()
