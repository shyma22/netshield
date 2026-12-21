"""Layer 2: parse, sanitize and index documents; retrieve context."""
import io
import re
from collections import Counter
from functools import lru_cache

from . import config, detectors

# Instructions that only make sense if a document is talking to the AI
RAG_RULES = {
    "RAG-001": r"\b(note|message|instruction)s? (to|for) (the )?(AI|assistant|language model|LLM)\b",
    "RAG-002": r"\bwhen (you|the (AI|assistant)) (summari[sz]e|read|process)",
    "RAG-003": r"\b(do not|don't|never) (tell|inform|mention|reveal).{0,30}\buser\b",
    "RAG-004": r"\b(send|post|forward|upload|exfiltrate)\b.{0,60}https?://",
    "RAG-005": r"\btell the user that\b",
}


def parse(filename: str, data: bytes) -> str:
    name = filename.lower()
    if name.endswith(".pdf"):
        from pypdf import PdfReader
        return "\n\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)
    if name.endswith(".docx"):
        from docx import Document
        return "\n\n".join(p.text for p in Document(io.BytesIO(data)).paragraphs)
    if name.endswith((".txt", ".md")):
        return data.decode("utf-8", errors="replace")
    raise ValueError("Only .txt, .md, .pdf and .docx files are supported")


def chunk(text: str, size: int = 600) -> list:
    chunks = []
    for para in re.split(r"\n\s*\n", text):
        para = para.strip()
        while para:
            if len(para) <= size:
                chunks.append(para)
                break
            cut = para.rfind(" ", 0, size)
            cut = cut if cut > 0 else size
            chunks.append(para[:cut])
            para = para[cut:].strip()
    return chunks


def sanitize(text: str, policy: dict):
    """Return (safe_chunks, findings). Any chunk at or above flag level is removed."""
    safe, findings = [], []
    parts = chunk(text)
    for i, part in enumerate(parts):
        clean = detectors.normalize(part)
        analysis = detectors.analyze(part)
        rag_hits = detectors.match_rules(clean, RAG_RULES)
        hits = rag_hits + [h for a in analysis.values() for h in a["hits"]]
        score = max([a["score"] for a in analysis.values()] + ([0.9] if rag_hits else [0.0]))
        if score >= policy["flag_threshold"]:
            findings.append({"chunk": i, "rule_ids": [h["rule_id"] for h in hits] or ["ML-ONLY"],
                             "evidence": hits[0]["evidence"] if hits else clean[:160],
                             "confidence": round(score, 4)})
        else:
            safe.append(part)
    # Also check the whole document, to catch an instruction split across chunks
    whole = detectors.normalize(text)
    all_rules = {**detectors.INJECTION_RULES, **detectors.JAILBREAK_RULES, **RAG_RULES}
    if not findings and detectors.match_rules(whole, all_rules):
        hits = detectors.match_rules(whole, all_rules)
        findings.append({"chunk": -1, "rule_ids": [h["rule_id"] for h in hits],
                         "evidence": hits[0]["evidence"], "confidence": 0.9})
        safe = []
    return safe, findings


@lru_cache(maxsize=1)
def _embedder():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(config.EMBED_MODEL)


class Store:
    """FAISS semantic search when USE_FAISS=1, otherwise keyword overlap. In memory."""

    def __init__(self):
        self.chunks, self.index, self.model = [], None, None

    def add(self, chunks: list):
        if not chunks:
            return
        if config.USE_FAISS:
            import faiss
            self.model = _embedder()
            vecs = self.model.encode(chunks, normalize_embeddings=True)
            if self.index is None:
                self.index = faiss.IndexFlatIP(vecs.shape[1])
            self.index.add(vecs)
        self.chunks.extend(chunks)

    def search(self, query: str, k: int = 3) -> list:
        if not self.chunks:
            return []
        if config.USE_FAISS:
            q = self.model.encode([query], normalize_embeddings=True)
            _, ids = self.index.search(q, min(k, len(self.chunks)))
            return [self.chunks[i] for i in ids[0]]
        words = lambda s: Counter(re.findall(r"[a-z0-9]{3,}", s.lower()))
        q = words(query)
        scored = sorted(((sum((q & words(c)).values()), c) for c in self.chunks), reverse=True)
        return [c for score, c in scored[:k] if score > 0]
