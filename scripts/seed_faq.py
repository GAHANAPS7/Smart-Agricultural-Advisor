#!/usr/bin/env python3
"""
Seed FAQ entries into the database from data/faq.json.
Idempotent: inserts missing IDs only, never overwriting admin edits unless --force is specified.

Usage:
    python -m scripts.seed_faq [--force]
"""
import os
import sys
import json
import argparse
import datetime
from typing import List, Dict, Any

# Ensure backend directory is in sys.path
root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
backend_dir = os.path.join(root_dir, "backend")
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from app.core.database import SessionLocal
from app.models.models import FAQEntry


def find_faq_json_path() -> str:
    candidates = [
        os.path.join(root_dir, "data", "faq.json"),
        os.path.join(backend_dir, "data", "faq.json"),
        os.path.join("data", "faq.json"),
        os.path.join("backend", "data", "faq.json"),
    ]
    for p in candidates:
        if os.path.exists(p):
            return os.path.abspath(p)
    raise FileNotFoundError("Could not find data/faq.json")


def seed_faq_entries(db, force: bool = False) -> Dict[str, int]:
    json_path = find_faq_json_path()
    with open(json_path, "r", encoding="utf-8") as f:
        faqs: List[Dict[str, Any]] = json.load(f)

    existing = {entry.id: entry for entry in db.query(FAQEntry).all()}
    inserted = 0
    updated = 0
    skipped = 0

    for idx, item in enumerate(faqs):
        fid = item["id"]
        cat = item.get("category", {})
        cat_id = cat.get("id", "General")
        cat_name = cat.get("name", "General")
        sort_order = idx

        # Data JSON contains q, a, paraphrases, romanized, keywords
        data_json = {
            "q": item.get("q", {}),
            "a": item.get("a", {}),
            "paraphrases": item.get("paraphrases", {}),
            "romanized": item.get("romanized", {}),
            "keywords": item.get("keywords", {}),
        }
        reviewed_json = item.get("reviewed", {"en": True, "hi": False, "kn": False})

        if fid in existing:
            if force:
                entry = existing[fid]
                entry.category_id = cat_id
                entry.category_name = cat_name
                entry.data = data_json
                entry.reviewed = reviewed_json
                entry.sort_order = sort_order
                entry.updated_at = datetime.datetime.utcnow()
                updated += 1
            else:
                skipped += 1
        else:
            entry = FAQEntry(
                id=fid,
                category_id=cat_id,
                category_name=cat_name,
                data=data_json,
                reviewed=reviewed_json,
                sort_order=sort_order,
                active=True,
                updated_at=datetime.datetime.utcnow(),
            )
            db.add(entry)
            inserted += 1

    db.commit()
    return {"total": len(faqs), "inserted": inserted, "updated": updated, "skipped": skipped}


def main():
    parser = argparse.ArgumentParser(description="Seed FAQ database from data/faq.json")
    parser.add_argument("--force", action="store_true", help="Force overwrite existing FAQ entries")
    args = parser.parse_args()

    print("=" * 60)
    print(f"Seeding FAQs (force={args.force})...")
    with SessionLocal() as db:
        stats = seed_faq_entries(db, force=args.force)
        print(f"Total entries in JSON: {stats['total']}")
        print(f"Inserted: {stats['inserted']}")
        print(f"Updated: {stats['updated']}")
        print(f"Skipped: {stats['skipped']}")
    print("=" * 60)


if __name__ == "__main__":
    main()
