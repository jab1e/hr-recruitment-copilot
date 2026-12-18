"""HR Policy Copilot RAG service: ingestion, BM25/TF-IDF retrieval, grounded Indonesian QA."""

from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from io import BytesIO
from pathlib import Path

import fitz  # pymupdf
from docx import Document
from sqlalchemy.orm import Session

from app.config import settings
from app.models import PolicyChunk, PolicyDocument

_STOPWORDS_ID = {
    "yang", "dan", "di", "ke", "dari", "untuk", "dengan", "pada", "adalah",
    "ini", "itu", "atau", "juga", "oleh", "sebagai", "dalam", "akan", "dapat",
    "tidak", "ada", "apa", "bagaimana", "berapa", "kapan", "siapa", "mana",
    "saya", "kami", "kita", "anda", "mereka", "jika", "bila", "apabila", "harus",
    "wajib", "boleh", "bisa", "telah", "sudah", "belum", "lebih", "kurang",
}


def _tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return [t for t in tokens if len(t) > 1 and t not in _STOPWORDS_ID]


def extract_policy_text(filename: str, content: bytes) -> str:
    """Extract plain text from PDF, DOCX, or UTF-8 text/markdown."""
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        doc = fitz.open(stream=content, filetype="pdf")
        pages = [page.get_text("text") for page in doc]
        return "\n".join(pages).strip()
    if ext == ".docx":
        doc = Document(BytesIO(content))
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip()).strip()
    return content.decode("utf-8", errors="replace").strip()


def split_policy_chunks(text: str) -> list[tuple[str, str]]:
    """Split policy text by Pasal / BAB headings or fallback to paragraphs."""
    if not text.strip():
        return []

    pattern = re.compile(r"(?m)^(?=(?:Pasal\s+\d+|BAB\s+[IVXLCDM\d]+))", re.IGNORECASE)
    parts = [p.strip() for p in pattern.split(text) if p.strip()]

    if len(parts) <= 1:
        parts = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]

    chunks: list[tuple[str, str]] = []
    for idx, part in enumerate(parts, start=1):
        first_line = part.splitlines()[0].strip()
        m_pasal = re.match(r"^(Pasal\s+\d+[^\n]*)", first_line, re.IGNORECASE)
        m_bab = re.match(r"^(BAB\s+[IVXLCDM\d]+[^\n]*)", first_line, re.IGNORECASE)
        if m_pasal:
            label = m_pasal.group(1)[:250]
        elif m_bab:
            label = m_bab.group(1)[:250]
        else:
            label = f"Bagian {idx}"
        chunks.append((label, part))
    return chunks


def ingest_policy_document(
    db: Session,
    title: str,
    category: str,
    filename: str,
    content: bytes,
    user_id: int,
) -> PolicyDocument:
    """Extract, chunk, store file, and persist PolicyDocument + PolicyChunk rows."""
    file_hash = hashlib.sha256(content).hexdigest()
    policies_dir = Path(settings.STORAGE_DIR) / "policies"
    policies_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{file_hash[:12]}_{Path(filename).name}"
    storage_path = policies_dir / safe_name
    storage_path.write_bytes(content)

    text = extract_policy_text(filename, content)
    raw_chunks = split_policy_chunks(text)

    doc = PolicyDocument(
        title=title.strip(),
        category=category.strip(),
        original_filename=Path(filename).name,
        file_hash=file_hash,
        storage_path=str(storage_path),
        chunk_count=len(raw_chunks),
        uploaded_by=user_id,
    )
    db.add(doc)
    db.flush()

    for idx, (label, chunk_text) in enumerate(raw_chunks):
        db.add(
            PolicyChunk(
                document_id=doc.id,
                chunk_index=idx,
                section_label=label,
                content_text=chunk_text,
            )
        )

    db.commit()
    db.refresh(doc)
    return doc


def retrieve_policy_chunks(db: Session, question: str, top_k: int = 4) -> list[dict]:
    """Retrieve top-k relevant PolicyChunks using pure-Python BM25."""
    q_tokens = _tokenize(question)
    if not q_tokens:
        return []

    rows = (
        db.query(PolicyChunk, PolicyDocument)
        .join(PolicyDocument, PolicyChunk.document_id == PolicyDocument.id)
        .all()
    )
    if not rows:
        return []

    docs_tokens = [_tokenize(f"{chunk.section_label} {chunk.content_text}") for chunk, _ in rows]
    n_docs = len(docs_tokens)
    avgdl = sum(len(dt) for dt in docs_tokens) / max(n_docs, 1)

    df: Counter[str] = Counter()
    for dt in docs_tokens:
        for term in set(dt):
            df[term] += 1

    k1 = 1.5
    b = 0.75
    scored: list[tuple[float, PolicyChunk, PolicyDocument]] = []

    for (chunk, doc), dt in zip(rows, docs_tokens):
        if not dt:
            continue
        tf = Counter(dt)
        dl = len(dt)
        score = 0.0
        for qt in q_tokens:
            if qt not in tf:
                continue
            idf = math.log((n_docs - df[qt] + 0.5) / (df[qt] + 0.5) + 1.0)
            freq = tf[qt]
            denom = freq + k1 * (1.0 - b + b * (dl / max(avgdl, 1.0)))
            score += idf * (freq * (k1 + 1.0)) / denom
        if score > 0.0:
            scored.append((score, chunk, doc))

    scored.sort(key=lambda x: x[0], reverse=True)
    results = []
    for score, chunk, doc in scored[:top_k]:
        excerpt = chunk.content_text[:320].strip()
        if len(chunk.content_text) > 320:
            excerpt += "..."
        results.append(
            {
                "document_id": doc.id,
                "document_title": doc.title,
                "section_label": chunk.section_label,
                "excerpt": excerpt,
                "score": round(score, 4),
            }
        )
    return results


def answer_policy_question(db: Session, question: str) -> dict:
    """Answer a policy question grounded in retrieved chunks, or return polite fallback."""
    citations = retrieve_policy_chunks(db, question, top_k=4)
    if not citations:
        return {
            "answer": "Maaf, informasi tersebut tidak ditemukan dalam dokumen SOP/Peraturan Perusahaan yang tersedia.",
            "citations": [],
            "provider_used": "none",
        }

    top = citations[0]
    summary_parts = [
        f"Berdasarkan **{c['document_title']} ({c['section_label']})**: {c['excerpt']}"
        for c in citations[:2]
    ]
    answer = "\n\n".join(summary_parts)
    return {
        "answer": answer,
        "citations": citations,
        "provider_used": "mock",
    }
