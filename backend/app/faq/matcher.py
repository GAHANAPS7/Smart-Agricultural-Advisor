import math
import re
from collections import Counter, defaultdict
from typing import List, Dict, Any, Tuple, Optional

from app.core.config import settings
from app.faq.safety import normalize_text, detect_script_language


def extract_char_ngrams(text: str, min_n: int = 2, max_n: int = 4) -> List[str]:
    """
    Extracts character n-grams (lengths 2 to 4) with word boundary markers.
    """
    words = text.split()
    ngrams = []
    for w in words:
        padded = f" {w} "
        w_len = len(padded)
        for n in range(min_n, max_n + 1):
            if w_len >= n:
                for i in range(w_len - n + 1):
                    ngrams.append(padded[i:i + n])
    return ngrams


class TFIDFMatcher:
    """
    Pure-Python character n-gram (2-4, word-boundary) TF-IDF cosine index.
    Built in memory from ALL variants of each active FAQ:
    - questions (q) in en, hi, kn
    - paraphrases in en, hi, kn
    - romanized in hi, kn
    - keywords in en, hi, kn
    Score per FAQ = best cosine over its variants.
    Rebuilt dynamically after admin edits.
    """

    def __init__(self):
        self.faq_ids: List[str] = []
        self.doc_faq_map: List[str] = []  # index to faq_id
        self.doc_vectors: List[Dict[str, float]] = []  # normalized tf-idf vectors
        self.idf: Dict[str, float] = {}
        self.active_faq_data: Dict[str, Dict[str, Any]] = {}

    def build_from_db(self, db, force: bool = False):
        if force or not self.doc_vectors:
            from app.models.models import FAQEntry
            entries = db.query(FAQEntry).filter(FAQEntry.active == True).all()
            self.rebuild_index(entries)

    def rebuild_index(self, entries: List[Any]):
        """
        Rebuilds the in-memory index from a list of active FAQEntry OR dict objects.
        """
        self.faq_ids = []
        self.doc_faq_map = []
        self.doc_vectors = []
        self.idf = {}
        self.active_faq_data = {}

        raw_docs: List[Tuple[str, List[str]]] = []  # (faq_id, tokens)
        df_counter = Counter()

        for entry in entries:
            # Support both SQLAlchemy model and dict
            if hasattr(entry, "active"):
                if not entry.active:
                    continue
                fid = str(entry.id)
                data = entry.data if isinstance(entry.data, dict) else {}
                cat_id = getattr(entry, "category_id", "")
                cat_name = getattr(entry, "category_name", "")
            else:
                if not entry.get("active", True):
                    continue
                fid = str(entry.get("id"))
                data = entry.get("data", entry)
                cat = entry.get("category", {})
                cat_id = cat.get("id", "")
                cat_name = cat.get("name", "")

            self.active_faq_data[fid] = {
                "id": fid,
                "category": {"id": cat_id, "name": cat_name},
                "q": data.get("q", {}),
                "a": data.get("a", {}),
                "paraphrases": data.get("paraphrases", {}),
                "romanized": data.get("romanized", {}),
                "keywords": data.get("keywords", {}),
            }
            self.faq_ids.append(fid)

            # Collect variants: questions, paraphrases, romanized, keywords
            variants = []

            # Questions
            for q_text in data.get("q", {}).values():
                if q_text and isinstance(q_text, str):
                    variants.append(q_text)

            # Paraphrases
            for p_list in data.get("paraphrases", {}).values():
                if isinstance(p_list, list):
                    variants.extend([p for p in p_list if isinstance(p, str)])

            # Romanized
            for r_list in data.get("romanized", {}).values():
                if isinstance(r_list, list):
                    variants.extend([r for r in r_list if isinstance(r, str)])

            # Keywords
            for k_list in data.get("keywords", {}).values():
                if isinstance(k_list, list):
                    variants.extend([k for k in k_list if isinstance(k, str)])

            # Index each variant as a separate document linked to fid
            for v_text in variants:
                norm_v = normalize_text(v_text)
                if not norm_v:
                    continue
                tokens = extract_char_ngrams(norm_v)
                if not tokens:
                    continue
                raw_docs.append((fid, tokens))
                unique_tokens = set(tokens)
                for t in unique_tokens:
                    df_counter[t] += 1

        total_docs = len(raw_docs)
        if total_docs == 0:
            return

        # Compute smoothed IDF
        for token, df in df_counter.items():
            self.idf[token] = math.log((1.0 + total_docs) / (1.0 + df)) + 1.0

        # Compute TF-IDF unit vectors
        for fid, tokens in raw_docs:
            tf = Counter(tokens)
            vec = {}
            for t, count in tf.items():
                idf_val = self.idf.get(t, 1.0)
                vec[t] = count * idf_val

            # L2 normalize
            norm = math.sqrt(sum(v * v for v in vec.values()))
            if norm > 0:
                for t in vec:
                    vec[t] /= norm

            self.doc_faq_map.append(fid)
            self.doc_vectors.append(vec)

    def match(self, question: str) -> Tuple[str, List[Tuple[str, float]], Optional[str]]:
        """
        Matches a question against all indexed FAQs.
        Returns:
            (decision, ranked_scores, top_faq_id)
            decision: "answered" | "needs_ai" | "suggested" | "not_found"
            ranked_scores: list of (faq_id, score) sorted desc
        """
        norm_q = normalize_text(question)
        if not norm_q or not self.doc_vectors:
            return "not_found", [], None

        q_tokens = extract_char_ngrams(norm_q)
        if not q_tokens:
            return "not_found", [], None

        # Build query TF-IDF vector
        q_tf = Counter(q_tokens)
        q_vec = {}
        for t, count in q_tf.items():
            if t in self.idf:
                q_vec[t] = count * self.idf[t]

        q_norm = math.sqrt(sum(v * v for v in q_vec.values()))
        if q_norm == 0:
            return "not_found", [], None

        for t in q_vec:
            q_vec[t] /= q_norm

        # Cosine dot product against all document variants
        faq_scores: Dict[str, float] = defaultdict(float)
        for doc_idx, doc_vec in enumerate(self.doc_vectors):
            fid = self.doc_faq_map[doc_idx]
            # Dot product of sparse vectors
            dot = 0.0
            for t, q_val in q_vec.items():
                if t in doc_vec:
                    dot += q_val * doc_vec[t]
            if dot > faq_scores[fid]:
                faq_scores[fid] = dot

        # Sort FAQs by best score descending
        ranked = sorted(faq_scores.items(), key=lambda x: x[1], reverse=True)
        if not ranked:
            return "not_found", [], None

        top_id, top_score = ranked[0]
        second_score = ranked[1][1] if len(ranked) > 1 else 0.0
        margin = top_score - second_score

        high_thresh = float(getattr(settings, "FAQ_MATCH_HIGH", 0.55))
        low_thresh = float(getattr(settings, "FAQ_MATCH_LOW", 0.30))
        margin_thresh = float(getattr(settings, "FAQ_MARGIN", 0.08))
        ai_mode = str(getattr(settings, "AI_MODE", "mock")).lower()

        # Decision rules
        if top_score >= high_thresh and (len(ranked) == 1 or margin >= margin_thresh):
            return "answered", ranked, top_id
        elif top_score >= low_thresh:
            if ai_mode == "gemini":
                return "needs_ai", ranked, top_id
            else:
                return "suggested", ranked, top_id
        else:
            return "not_found", ranked, None


# Global singleton instance
faq_matcher = TFIDFMatcher()
FAQMatcher = TFIDFMatcher


def get_matcher() -> TFIDFMatcher:
    return faq_matcher


def build_faq_matcher(db=None, force_rebuild=False) -> TFIDFMatcher:
    if db is not None:
        faq_matcher.build_from_db(db, force=force_rebuild)
    return faq_matcher
