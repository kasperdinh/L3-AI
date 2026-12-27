from __future__ import annotations

import math
import re
import time
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.config import DOCS_DIR

# Only customer-facing knowledge base files are indexed (exclude internal API docs)
EXCLUDED_DOCS = {"api-contract.md"}

VI_STOPWORDS = {
    "la", "va", "khong", "duoc", "trong", "khi", "voi", "nhu", "the", "nao",
    "nhieu", "toi", "minh", "ban", "em", "anh", "muon", "can", "hoi", "ve",
    "tai", "cac", "nhung", "mot", "se", "dang", "hay", "hoac", "shop", "nhe",
    "gi", "sao", "thi", "cung", "rat", "da",
}


def strip_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch)).replace("đ", "d").replace("Đ", "D")


def tokenize_vi(text: str) -> List[str]:
    # Strip accented auxiliary verb "có" before accent removal so "cổ" (collar) and "co" (stretch) stay intact
    pre_clean = re.sub(r"\bcó\b", " ", text.lower())
    clean = strip_accents(pre_clean)
    raw_tokens = re.findall(r"[a-z0-9]+", clean)
    tokens = [t for t in raw_tokens if len(t) > 1 and t not in VI_STOPWORDS]
    # Add bigrams for stronger Vietnamese compound-word matching (e.g. "doi tra", "bao hanh")
    bigrams = [f"{tokens[i]}_{tokens[i + 1]}" for i in range(len(tokens) - 1)]
    return tokens + bigrams


def format_hits_as_grounded_context(hits: List[Dict[str, Any]]) -> str:
    """Render retrieved chunks with explicit id, title, and updated_date metadata (PE 15)."""
    blocks: List[str] = []
    for h in hits:
        header = (
            f"[{h.get('chunk_id', '')} | {h.get('title', '')} | "
            f"updated_date={h.get('updated_date', '')} | source={h.get('source', '')}]"
        )
        blocks.append(f"{header}\n{h.get('content', '').strip()}")
    return "\n\n---\n\n".join(blocks)


@dataclass(frozen=True)
class DocChunk:
    chunk_id: str
    source: str
    title: str
    section: str
    doc_type: str
    updated_date: str
    content: str
    tokens: List[str] = field(default_factory=list)


@dataclass(frozen=True)
class RetrievalHit:
    chunk_id: str
    source: str
    title: str
    section: str
    doc_type: str
    updated_date: str
    content: str
    score: float

    def to_dict(self) -> Dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "source": self.source,
            "title": self.title,
            "section": self.section,
            "doc_type": self.doc_type,
            "updated_date": self.updated_date,
            "content": self.content,
            "score": round(self.score, 4),
        }


def _infer_doc_type(filename: str) -> str:
    stem = Path(filename).stem.lower()
    if "size" in stem:
        return "size_guide"
    if "fabric" in stem:
        return "fabric_care"
    if "styling" in stem:
        return "styling"
    if "return" in stem or "warranty" in stem:
        return "policy"
    if "shipping" in stem or "faq" in stem:
        return "shipping_faq"
    return "general"


class RAGRetriever:
    """Header-aware markdown chunker + BM25 retriever with citation metadata and abstain threshold."""

    def __init__(
        self,
        docs_dir: Path = DOCS_DIR,
        min_score_threshold: float = 3.0,
        min_keyword_overlap: int = 1,
        min_coverage_ratio: float = 0.45,
    ) -> None:
        self.docs_dir = Path(docs_dir)
        self.min_score_threshold = min_score_threshold
        self.min_keyword_overlap = min_keyword_overlap
        self.min_coverage_ratio = min_coverage_ratio
        self.chunks: List[DocChunk] = []
        self._doc_freqs: Counter[str] = Counter()
        self._avg_dl: float = 1.0
        self._build_index()

    def _build_index(self) -> None:
        chunks: List[DocChunk] = []
        if self.docs_dir.exists():
            for md_file in sorted(self.docs_dir.glob("*.md")):
                if md_file.name in EXCLUDED_DOCS:
                    continue
                rel_source = f"docs/{md_file.name}"
                doc_type = _infer_doc_type(md_file.name)
                text = md_file.read_text(encoding="utf-8")
                updated_date = time.strftime("%Y-%m-%d", time.gmtime(md_file.stat().st_mtime))
                chunks.extend(self._chunk_markdown(rel_source, doc_type, text, updated_date=updated_date))

        self.chunks = chunks
        df: Counter[str] = Counter()
        total_len = 0
        for ch in chunks:
            total_len += len(ch.tokens)
            for tok in set(ch.tokens):
                df[tok] += 1
        self._doc_freqs = df
        self._avg_dl = (total_len / len(chunks)) if chunks else 1.0

    @staticmethod
    def _chunk_markdown(source: str, doc_type: str, text: str, updated_date: str = "") -> List[DocChunk]:
        lines = text.splitlines()
        doc_title = Path(source).stem
        current_section = "Tổng quan"
        buffer: List[str] = []
        raw_sections: List[tuple[str, str]] = []

        for line in lines:
            stripped = line.strip()
            if stripped.startswith("# "):
                doc_title = stripped[2:].strip()
                continue
            if stripped.startswith("## "):
                body = "\n".join(buffer).strip()
                if body:
                    raw_sections.append((current_section, body))
                current_section = stripped[3:].strip()
                buffer = []
            else:
                buffer.append(line)

        tail = "\n".join(buffer).strip()
        if tail:
            raw_sections.append((current_section, tail))

        result: List[DocChunk] = []
        stem = Path(source).stem
        for idx, (sec, body) in enumerate(raw_sections, start=1):
            # Weight title and section headings higher than body text for precise ranking
            index_text = f"{doc_title} {sec} {sec} {body}"
            result.append(
                DocChunk(
                    chunk_id=f"{stem}#{idx}",
                    source=source,
                    title=doc_title,
                    section=sec,
                    doc_type=doc_type,
                    updated_date=updated_date,
                    content=body,
                    tokens=tokenize_vi(index_text),
                )
            )
        return result

    def _bm25_score(self, query_tokens: List[str], chunk: DocChunk, k1: float = 1.5, b: float = 0.75) -> float:
        n_docs = len(self.chunks)
        if n_docs == 0 or not chunk.tokens:
            return 0.0
        tf = Counter(chunk.tokens)
        dl = len(chunk.tokens)
        score = 0.0
        for tok in set(query_tokens):
            freq = tf.get(tok, 0)
            if freq == 0:
                continue
            df = self._doc_freqs.get(tok, 0)
            idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
            weight = 1.5 if "_" in tok else 1.0  # slight boost for compound bigrams
            denom = freq + k1 * (1.0 - b + b * dl / self._avg_dl)
            score += weight * idf * (freq * (k1 + 1.0)) / denom
        return score

    def search(
        self,
        query: str,
        top_k: int = 3,
        doc_type: Optional[str] = None,
    ) -> Dict[str, Any]:
        query_tokens = tokenize_vi(query)
        if not query_tokens:
            return {"abstain": True, "reason": "Câu hỏi không chứa từ khóa tra cứu hợp lệ.", "hits": []}

        q_unigrams = {t for t in query_tokens if "_" not in t}
        scored: List[RetrievalHit] = []
        for ch in self.chunks:
            if doc_type and ch.doc_type != doc_type:
                continue
            overlap = len(q_unigrams.intersection(ch.tokens))
            if overlap < self.min_keyword_overlap:
                continue
            score = self._bm25_score(query_tokens, ch)
            if score > 0:
                scored.append(
                    RetrievalHit(
                        chunk_id=ch.chunk_id,
                        source=ch.source,
                        title=ch.title,
                        section=ch.section,
                        doc_type=ch.doc_type,
                        updated_date=ch.updated_date,
                        content=ch.content,
                        score=score,
                    )
                )

        # Prefer higher BM25 score; tie-break by most recent updated_date (PE 15)
        scored.sort(key=lambda h: (round(h.score, 4), h.updated_date), reverse=True)
        top_hits = scored[:top_k]

        if not top_hits or top_hits[0].score < self.min_score_threshold:
            return {
                "abstain": True,
                "reason": "Tài liệu nội bộ hiện không có đủ thông tin đáng tin cậy để trả lời câu hỏi này.",
                "hits": [],
                "top_score": round(top_hits[0].score, 4) if top_hits else 0.0,
            }

        best_chunk = next(ch for ch in self.chunks if ch.chunk_id == top_hits[0].chunk_id)
        best_unigrams = {t for t in best_chunk.tokens if "_" not in t}
        coverage = len(q_unigrams.intersection(best_unigrams)) / max(len(q_unigrams), 1)
        if len(q_unigrams) >= 4 and coverage < self.min_coverage_ratio:
            return {
                "abstain": True,
                "reason": "Tài liệu nội bộ hiện không có đủ thông tin đáng tin cậy để trả lời câu hỏi này.",
                "hits": [],
                "top_score": round(top_hits[0].score, 4),
                "coverage": round(coverage, 3),
            }

        return {
            "abstain": False,
            "reason": "",
            "hits": [h.to_dict() for h in top_hits],
            "top_score": round(top_hits[0].score, 4),
            "coverage": round(coverage, 3),
        }
