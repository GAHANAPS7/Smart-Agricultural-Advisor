#!/usr/bin/env python3
"""
Build FAQ database (data/faq.json) from English FAQ markdown (data/faq_en.md).
Usage:
    python scripts/build_faq.py
"""
import os
import re
import sys
import json
from collections import defaultdict

def find_paths():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidates_md = [
        os.path.join(base_dir, "data", "faq_en.md"),
        os.path.join(base_dir, "backend", "data", "faq_en.md"),
        os.path.join("data", "faq_en.md"),
        os.path.join("backend", "data", "faq_en.md"),
    ]
    md_path = None
    for p in candidates_md:
        if os.path.exists(p):
            md_path = os.path.abspath(p)
            break
    
    if not md_path:
        raise FileNotFoundError("Could not find data/faq_en.md")
    
    output_paths = [
        os.path.join(base_dir, "data", "faq.json"),
        os.path.join(base_dir, "backend", "data", "faq.json"),
    ]
    return md_path, output_paths


def parse_faq_markdown(md_content: str):
    lines = md_content.splitlines()
    faqs = []
    current_category = {"id": "General", "name": "General"}
    current_question = None
    current_answer_lines = []
    category_counts = defaultdict(int)
    faq_idx = 1

    def save_current_faq():
        nonlocal current_question, current_answer_lines, faq_idx
        if current_question:
            ans_text = "\n".join(current_answer_lines).strip()
            faq_id = f"faq-{str(faq_idx).zfill(3)}"
            faqs.append({
                "id": faq_id,
                "category": {
                    "id": current_category["id"],
                    "name": current_category["name"]
                },
                "q": {
                    "en": current_question,
                    "hi": "",
                    "kn": ""
                },
                "a": {
                    "en": ans_text,
                    "hi": "",
                    "kn": ""
                },
                "paraphrases": {
                    "en": [],
                    "hi": [],
                    "kn": []
                },
                "romanized": {
                    "hi": [],
                    "kn": []
                },
                "keywords": {
                    "en": [],
                    "hi": [],
                    "kn": []
                },
                "reviewed": {
                    "en": True,
                    "hi": False,
                    "kn": False
                }
            })
            category_counts[current_category["name"]] += 1
            faq_idx += 1
            current_question = None
            current_answer_lines = []

    for line in lines:
        stripped = line.strip()
        # Category header: ## A. About the service
        cat_match = re.match(r"^##\s+([A-Za-z0-9]+)\.\s*(.*)$", stripped)
        if cat_match:
            save_current_faq()
            cat_id = cat_match.group(1).strip()
            cat_name = cat_match.group(2).strip() or cat_id
            current_category = {"id": cat_id, "name": cat_name}
            continue

        # Question line: **1. What is AgriAdvisor?**
        q_match = re.match(r"^\*\*(?:[0-9]+\.\s*)?(.*?)\*\*$", stripped)
        if q_match:
            save_current_faq()
            q_text = q_match.group(1).strip()
            current_question = q_text
            continue

        # Answer body lines
        if current_question is not None:
            current_answer_lines.append(line)

    save_current_faq()
    return faqs, category_counts


def main():
    md_path, output_paths = find_paths()
    print(f"Reading English FAQ from: {md_path}")
    with open(md_path, "r", encoding="utf-8") as f:
        content = f.read()

    faqs, counts = parse_faq_markdown(content)

    print("\n--- FAQ Parsing Summary ---")
    total_parsed = 0
    for cat_name, count in counts.items():
        print(f"  Category '{cat_name}': {count} FAQs")
        total_parsed += count
    print(f"Total FAQs parsed: {total_parsed}\n")

    for out_p in output_paths:
        os.makedirs(os.path.dirname(out_p), exist_ok=True)
        with open(out_p, "w", encoding="utf-8") as f:
            json.dump(faqs, f, ensure_ascii=False, indent=2)
        print(f"Saved {len(faqs)} FAQs to: {out_p}")


if __name__ == "__main__":
    main()
