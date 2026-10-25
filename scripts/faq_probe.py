#!/usr/bin/env python3
"""
Probe script to evaluate FAQ matching across English, Hindi, and Kannada.
Tests 15 built-in questions (5 en, 5 hi, 5 kn, including 3 romanized and 2 off-topic ones).

Usage:
    python scripts/faq_probe.py
"""
import os
import sys
import json
from typing import List, Dict, Any, Optional

# Ensure backend directory is in sys.path
root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
backend_dir = os.path.join(root_dir, "backend")
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from app.faq.safety import detect_script_language
from app.faq.matcher import get_matcher


PROBE_QUESTIONS = [
    # English (5)
    {"q": "How do I record a voice note?", "expected": "faq-004", "type": "en"},
    {"q": "What is AgriAdvisor?", "expected": "faq-001", "type": "en"},
    {"q": "How can I safely spray pesticides?", "expected": "faq-008", "type": "en"},
    {"q": "How do I read soil moisture and sensor alerts?", "expected": "faq-010", "type": "en"},
    {"q": "What is the capital of France?", "expected": None, "type": "en off-topic"},

    # Hindi (5)
    {"q": "मेरा पासवर्ड भूल गया", "expected": "faq-006", "type": "hi"},
    {"q": "कीटनाशक का छिड़काव कैसे करें?", "expected": "faq-008", "type": "hi"},
    {"q": "वॉइस नोट कैसे रिकॉर्ड करें?", "expected": "faq-004", "type": "hi"},
    {"q": "नया केस कैसे बनाएं?", "expected": "faq-011", "type": "hi"},
    {"q": "आज का मौसम कैसा रहेगा?", "expected": None, "type": "hi off-topic"},

    # Kannada (5)
    {"q": "ಫೋಟೋ ಹೇಗೆ ತೆಗೆಯಬೇಕು?", "expected": "faq-005", "type": "kn"},
    {"q": "ಕೀಟನಾಶಕ ಸಿಂಪಡಿಸುವಾಗ ಯಾವ ಎಚ್ಚರಿಕೆ ವಹಿಸಬೇಕು?", "expected": "faq-008", "type": "kn"},
    {"q": "ನನ್ನ ಪಾಸ್‌ವರ್ಡ್ ಮರೆತಿದ್ದೇನೆ", "expected": "faq-006", "type": "kn"},
    {"q": "naanu password marethe", "expected": "faq-006", "type": "kn romanized"},
    {"q": "voice note kaise record kare", "expected": "faq-004", "type": "hi romanized"},
]


def load_faqs():
    candidates = [
        os.path.join(root_dir, "data", "faq.json"),
        os.path.join(backend_dir, "data", "faq.json"),
    ]
    for p in candidates:
        if os.path.exists(p):
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f)
    raise FileNotFoundError("data/faq.json not found")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    faqs = load_faqs()
    matcher = get_matcher()
    matcher.rebuild_index(faqs)

    print("=" * 80)
    print("AgriAdvisor Multilingual FAQ Probe (15 Questions)")
    print("=" * 80)

    correct_count = 0

    for idx, item in enumerate(PROBE_QUESTIONS, 1):
        q = item["q"]
        expected = item["expected"]
        q_type = item["type"]

        detected_lang = detect_script_language(q)
        raw_decision, ranked, top_faq_id = matcher.match(q)

        # Standardize decision label: answered / needs-AI / suggested / not_found
        decision_label = {
            "answered": "answered",
            "needs_ai": "needs-AI",
            "suggested": "suggested",
            "not_found": "not_found",
        }.get(raw_decision, raw_decision)

        top_3 = ranked[:3]
        top_3_str = ", ".join(f"{fid} ({score:.3f})" for fid, score in top_3) if top_3 else "None"

        # Check correctness:
        # If expected is None (off-topic), correct if decision is not_found
        # If expected is an ID, correct if top_faq_id == expected or expected is in top 3
        is_correct = False
        if expected is None:
            if raw_decision in ("needs_ai", "suggested", "not_found"):
                is_correct = True
        else:
            if top_faq_id == expected:
                is_correct = True
            elif any(fid == expected for fid, _ in top_3):
                is_correct = True

        if is_correct:
            correct_count += 1

        status_mark = "PASS" if is_correct else "FAIL"

        print(f"\n[{idx:02d}] Question: \"{q}\" ({q_type})")
        print(f"     Detected Language: {detected_lang}")
        print(f"     Decision:          {decision_label}")
        print(f"     Top 3 Matches:     {top_3_str}")
        print(f"     Expected:          {expected or 'None (off-topic)'} -> [{status_mark}]")

    accuracy_pct = (correct_count / len(PROBE_QUESTIONS)) * 100.0
    print("\n" + "=" * 80)
    print(f"Probe Accuracy: {correct_count}/{len(PROBE_QUESTIONS)} ({accuracy_pct:.1f}%)")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    main()
