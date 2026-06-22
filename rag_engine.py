"""
RAG Engine — Embedding-based retrieval (Sentence Transformers) + Groq LLM.
Includes analytics, feedback tracking, conversation history, and multi-turn context.
Default LLM: meta-llama/llama-4-scout-17b-16e-instruct via Groq.
"""

import os
import csv
import io
import json
import hashlib
import heapq
import re
import time
import uuid
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional
import numpy as np

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
KNOWLEDGE_BASE_DIR = Path(__file__).parent / "knowledge_base"
DATA_DIR = Path(__file__).parent / "data"
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "meta-llama/llama-4-scout-17b-16e-instruct")
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"
CHUNK_SIZE = 350       # words
CHUNK_OVERLAP = 75     # words
TOP_K = 3
MIN_RELEVANCE_SCORE = 0.15
LOW_CONFIDENCE_SCORE = 0.30
RERANK_SEMANTIC_WEIGHT = 0.85
RERANK_LEXICAL_WEIGHT = 0.15
RERANK_CANDIDATE_MULTIPLIER = 5
INDEX_EMBEDDINGS_FILE = DATA_DIR / "embeddings_index.npy"
INDEX_MANIFEST_FILE = DATA_DIR / "index_manifest.json"
INDEX_METADATA_FILE = DATA_DIR / "chunk_metadata.json"
assert abs((RERANK_SEMANTIC_WEIGHT + RERANK_LEXICAL_WEIGHT) - 1.0) < 1e-9

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("infoflow")

SUPPORTED_EXTENSIONS = {".md", ".txt", ".text", ".pdf", ".csv"}


# ---------------------------------------------------------------------------
# Lazy-load embedding model (loaded once, reused globally)
# ---------------------------------------------------------------------------
_embedding_model = None


def get_embedding_model():
    global _embedding_model
    if _embedding_model is None:
        from sentence_transformers import SentenceTransformer
        logger.info("Loading embedding model: %s", EMBEDDING_MODEL_NAME)
        _embedding_model = SentenceTransformer(EMBEDDING_MODEL_NAME)
        logger.info("Embedding model loaded successfully")
    return _embedding_model


# ---------------------------------------------------------------------------
# Document / Chunk data classes
# ---------------------------------------------------------------------------
class Document:
    def __init__(self, doc_id: str, filename: str, category: str, content: str,
                 chunk_count: int = 0, created_at: Optional[str] = None,
                 updated_at: Optional[str] = None):
        self.doc_id = doc_id
        self.filename = filename
        self.category = category
        self.content = content
        self.chunk_count = chunk_count
        self.created_at = created_at or datetime.now().isoformat()
        self.updated_at = updated_at or self.created_at


class Chunk:
    def __init__(self, chunk_id: str, doc_id: str, filename: str, category: str, text: str,
                 position: int, created_at: Optional[str] = None):
        self.chunk_id = chunk_id
        self.doc_id = doc_id
        self.filename = filename
        self.category = category
        self.text = text
        self.position = position
        self.created_at = created_at or datetime.now().isoformat()


# ---------------------------------------------------------------------------
# Category detection from filename
# ---------------------------------------------------------------------------
CATEGORY_MAP = {
    "hr": "Human Resources",
    "policies": "Human Resources",
    "leave": "Human Resources",
    "benefits": "Human Resources",
    "wellness": "Human Resources",
    "it": "IT Support",
    "support": "IT Support",
    "vpn": "IT Support",
    "password": "IT Support",
    "software": "IT Support",
    "company": "Company Info",
    "history": "Company Info",
    "leadership": "Company Info",
    "onboarding": "Onboarding",
    "training": "Training & Development",
    "learning": "Training & Development",
    "holiday": "Holiday Calendar",
    "calendar": "Holiday Calendar",
    "security": "Security",
    "expense": "Finance & Expenses",
    "reimbursement": "Finance & Expenses",
    "travel": "Finance & Expenses",
    "wfh": "Work From Home",
    "remote": "Work From Home",
    "performance": "Performance & Growth",
    "review": "Performance & Growth",
    "appraisal": "Performance & Growth",
    "referral": "Performance & Growth",
    "dei": "DEI & Culture",
    "diversity": "DEI & Culture",
    "inclusion": "DEI & Culture",
    "exit": "Human Resources",
    "separation": "Human Resources",
    "communication": "Communication & Tools",
    "collaboration": "Communication & Tools",
    "tools": "Communication & Tools",
    "compliance": "Legal & Compliance",
    "legal": "Legal & Compliance",
    "engineering": "Engineering",
    "development": "Engineering",
    "office": "Facilities",
    "facilities": "Facilities",
}


def detect_category(filename: str) -> str:
    name_lower = filename.lower()
    for keyword, category in CATEGORY_MAP.items():
        if keyword in name_lower:
            return category
    return "General"


# ---------------------------------------------------------------------------
# File content extraction
# ---------------------------------------------------------------------------
def extract_text_from_pdf(file_path: Path) -> str:
    try:
        from PyPDF2 import PdfReader
        reader = PdfReader(str(file_path))
        text_parts = []
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
        return "\n\n".join(text_parts)
    except Exception as e:
        return f"[Error extracting PDF: {e}]"


def extract_text_from_csv(file_path: Path) -> str:
    try:
        content = file_path.read_text(encoding="utf-8", errors="ignore")
        reader = csv.reader(io.StringIO(content))
        rows = list(reader)
        if not rows:
            return ""
        headers = rows[0]
        text_parts = []
        for row in rows[1:]:
            entry = ", ".join(f"{h}: {v}" for h, v in zip(headers, row) if v.strip())
            if entry:
                text_parts.append(entry)
        return f"Columns: {', '.join(headers)}\n\n" + "\n".join(text_parts)
    except Exception as e:
        return f"[Error reading CSV: {e}]"


def extract_text(file_path: Path) -> str:
    ext = file_path.suffix.lower()
    if ext == ".pdf":
        return extract_text_from_pdf(file_path)
    elif ext == ".csv":
        return extract_text_from_csv(file_path)
    else:
        return file_path.read_text(encoding="utf-8", errors="ignore")


def normalize_text(text: str) -> str:
    if not text:
        return ""
    cleaned = text.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def preprocess_query(query: str) -> str:
    return normalize_text(query)


def tokenize(text: str) -> set[str]:
    return set(re.findall(r"\b[a-z0-9]+\b", text.lower()))


def lexical_overlap_score(query_tokens: set[str], text: str) -> float:
    if not query_tokens:
        return 0.0
    chunk_tokens = tokenize(text)
    if not chunk_tokens:
        return 0.0
    return len(query_tokens & chunk_tokens) / max(1, len(query_tokens))


# ---------------------------------------------------------------------------
# Text chunking
# ---------------------------------------------------------------------------
def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Word-based chunking: 350 words per chunk, 75 word overlap."""
    words = text.split()
    if not words:
        return []
    if len(words) <= chunk_size:
        return [text.strip()] if text.strip() else []
    chunks = []
    start = 0
    while start < len(words):
        end = min(start + chunk_size, len(words))
        chunk = " ".join(words[start:end]).strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(words):
            break
        start += chunk_size - overlap
    return chunks


# ---------------------------------------------------------------------------
# Analytics & History Store
# ---------------------------------------------------------------------------
class AnalyticsStore:
    """Track queries, feedback, and generate analytics."""

    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.queries_file = data_dir / "query_history.json"
        self.feedback_file = data_dir / "feedback.json"
        self.conversations_file = data_dir / "conversations.json"
        self.queries: list[dict] = []
        self.feedback: list[dict] = []
        self.conversations: dict[str, list] = {}
        self._load()

    def _load(self):
        if self.queries_file.exists():
            try:
                self.queries = json.loads(self.queries_file.read_text(encoding="utf-8"))
            except Exception:
                self.queries = []
        if self.feedback_file.exists():
            try:
                self.feedback = json.loads(self.feedback_file.read_text(encoding="utf-8"))
            except Exception:
                self.feedback = []
        if self.conversations_file.exists():
            try:
                self.conversations = json.loads(self.conversations_file.read_text(encoding="utf-8"))
            except Exception:
                self.conversations = {}

    def _save_queries(self):
        self.queries_file.write_text(json.dumps(self.queries[-500:], indent=2), encoding="utf-8")

    def _save_feedback(self):
        self.feedback_file.write_text(json.dumps(self.feedback[-500:], indent=2), encoding="utf-8")

    def _save_conversations(self):
        # Keep only last 50 conversations
        keys = list(self.conversations.keys())[-50:]
        trimmed = {k: self.conversations[k] for k in keys}
        self.conversations_file.write_text(json.dumps(trimmed, indent=2), encoding="utf-8")

    def log_query(self, query: str, category: str, sources: list, response_time: float,
                  chunks_retrieved: int, retrieval_status: str = "healthy", top_score: float = 0.0):
        entry = {
            "id": str(uuid.uuid4())[:8],
            "query": query,
            "category": category or "all",
            "sources": [s.get("filename", "") for s in sources],
            "response_time": round(response_time, 2),
            "chunks_retrieved": chunks_retrieved,
            "retrieval_status": retrieval_status,
            "top_score": round(top_score, 4),
            "timestamp": datetime.now().isoformat(),
        }
        self.queries.append(entry)
        self._save_queries()

    def log_feedback(self, query_id: str, query: str, rating: str, comment: str = ""):
        entry = {
            "query_id": query_id,
            "query": query,
            "rating": rating,  # "up" or "down"
            "comment": comment,
            "timestamp": datetime.now().isoformat(),
        }
        self.feedback.append(entry)
        self._save_feedback()

    def save_conversation(self, session_id: str, messages: list):
        self.conversations[session_id] = {
            "messages": messages,
            "updated_at": datetime.now().isoformat(),
        }
        self._save_conversations()

    def get_conversations(self) -> dict:
        return self.conversations

    def get_conversation(self, session_id: str) -> list:
        conv = self.conversations.get(session_id, {})
        return conv.get("messages", [])

    def delete_conversation(self, session_id: str) -> bool:
        if session_id in self.conversations:
            del self.conversations[session_id]
            self._save_conversations()
            return True
        return False

    def get_analytics(self) -> dict:
        total_queries = len(self.queries)
        if total_queries == 0:
            return {
                "total_queries": 0,
                "avg_response_time": 0,
                "popular_categories": [],
                "recent_queries": [],
                "feedback_summary": {"positive": 0, "negative": 0, "total": 0},
                "queries_by_hour": [],
                "top_sources": [],
                "queries_over_time": [],
                "retrieval_quality": {"healthy": 0, "low_confidence": 0, "no_hit": 0},
            }

        # Average response time
        avg_time = sum(q["response_time"] for q in self.queries) / total_queries

        # Popular categories
        cat_counts = {}
        for q in self.queries:
            c = q.get("category", "all")
            cat_counts[c] = cat_counts.get(c, 0) + 1
        popular_cats = sorted(cat_counts.items(), key=lambda x: -x[1])[:8]

        # Recent queries
        recent = self.queries[-10:][::-1]

        # Feedback summary
        pos = sum(1 for f in self.feedback if f["rating"] == "up")
        neg = sum(1 for f in self.feedback if f["rating"] == "down")

        # Queries by hour
        hour_counts = [0] * 24
        for q in self.queries:
            try:
                h = datetime.fromisoformat(q["timestamp"]).hour
                hour_counts[h] += 1
            except Exception:
                pass

        # Top sources
        src_counts = {}
        for q in self.queries:
            for s in q.get("sources", []):
                src_counts[s] = src_counts.get(s, 0) + 1
        top_sources = sorted(src_counts.items(), key=lambda x: -x[1])[:10]

        # Queries over time (last 7 days)
        day_counts = {}
        for q in self.queries:
            try:
                day = q["timestamp"][:10]
                day_counts[day] = day_counts.get(day, 0) + 1
            except Exception:
                pass
        queries_over_time = sorted(day_counts.items())[-7:]
        retrieval_quality = {"healthy": 0, "low_confidence": 0, "no_hit": 0}
        for q in self.queries:
            status = q.get("retrieval_status", "healthy")
            if status in retrieval_quality:
                retrieval_quality[status] += 1

        return {
            "total_queries": total_queries,
            "avg_response_time": round(avg_time, 2),
            "popular_categories": [{"category": c, "count": n} for c, n in popular_cats],
            "recent_queries": [{"query": q["query"], "timestamp": q["timestamp"], "response_time": q["response_time"]} for q in recent],
            "feedback_summary": {"positive": pos, "negative": neg, "total": pos + neg},
            "queries_by_hour": [{"hour": h, "count": c} for h, c in enumerate(hour_counts)],
            "top_sources": [{"source": s, "count": n} for s, n in top_sources],
            "queries_over_time": [{"date": d, "count": n} for d, n in queries_over_time],
            "retrieval_quality": retrieval_quality,
        }


# ---------------------------------------------------------------------------
# RAG Engine
# ---------------------------------------------------------------------------
class RAGEngine:
    def __init__(self):
        self.documents: dict[str, Document] = {}
        self.chunks: list[Chunk] = []
        self.embeddings: Optional[np.ndarray] = None
        self.query_count = 0
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        KNOWLEDGE_BASE_DIR.mkdir(parents=True, exist_ok=True)
        self.analytics = AnalyticsStore(DATA_DIR)
        self._load_knowledge_base()

    def _load_knowledge_base(self):
        for file_path in sorted(KNOWLEDGE_BASE_DIR.iterdir()):
            if file_path.suffix.lower() in SUPPORTED_EXTENSIONS:
                self._ingest_file(file_path)
        self._apply_persisted_metadata()
        if not self._restore_index_if_possible():
            self._build_index()

    def _ingest_file(self, file_path: Path, created_at: Optional[str] = None):
        content = normalize_text(extract_text(file_path))
        if not content.strip():
            return
        doc_id = hashlib.md5(file_path.name.encode()).hexdigest()[:12]
        category = detect_category(file_path.name)
        existing = self.documents.get(doc_id)
        if created_at is None and existing:
            created_at = existing.created_at
        updated_at = datetime.now().isoformat()
        text_chunks = chunk_text(content)
        doc = Document(doc_id=doc_id, filename=file_path.name, category=category,
                       content=content, chunk_count=len(text_chunks),
                       created_at=created_at, updated_at=updated_at)
        self.documents[doc_id] = doc
        chunk_created_at = created_at or updated_at
        for i, text in enumerate(text_chunks):
            self.chunks.append(Chunk(
                chunk_id=f"{doc_id}_{i}", doc_id=doc_id, filename=file_path.name,
                category=category, text=text, position=i, created_at=chunk_created_at))

    def _index_signature(self) -> str:
        signature = hashlib.md5()
        for chunk in self.chunks:
            signature.update(chunk.chunk_id.encode("utf-8"))
            signature.update(b":")
            signature.update(chunk.text.encode("utf-8"))
            signature.update(b"\n")
        return signature.hexdigest()

    def _clear_index_snapshot(self):
        for p in [INDEX_EMBEDDINGS_FILE, INDEX_MANIFEST_FILE]:
            p.unlink(missing_ok=True)

    def _persist_chunk_metadata(self):
        payload = {
            "saved_at": datetime.now().isoformat(),
            "documents": [{
                "doc_id": d.doc_id,
                "filename": d.filename,
                "category": d.category,
                "chunk_count": d.chunk_count,
                "created_at": d.created_at,
                "updated_at": d.updated_at,
            } for d in self.documents.values()],
            "chunks": [{
                "chunk_id": c.chunk_id,
                "doc_id": c.doc_id,
                "filename": c.filename,
                "category": c.category,
                "position": c.position,
                "created_at": c.created_at,
            } for c in self.chunks],
        }
        INDEX_METADATA_FILE.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def _apply_persisted_metadata(self):
        if not INDEX_METADATA_FILE.exists():
            return
        try:
            payload = json.loads(INDEX_METADATA_FILE.read_text(encoding="utf-8"))
            doc_map = {d["doc_id"]: d for d in payload.get("documents", [])}
            chunk_map = {c["chunk_id"]: c for c in payload.get("chunks", [])}
            for doc in self.documents.values():
                saved = doc_map.get(doc.doc_id)
                if saved:
                    doc.created_at = saved.get("created_at", doc.created_at)
                    doc.updated_at = saved.get("updated_at", doc.updated_at)
            for chunk in self.chunks:
                saved = chunk_map.get(chunk.chunk_id)
                if saved:
                    chunk.created_at = saved.get("created_at", chunk.created_at)
        except Exception:
            logger.warning("Failed to load chunk metadata snapshot", exc_info=True)

    def _save_index_snapshot(self):
        if self.embeddings is None or not self.chunks:
            self._clear_index_snapshot()
            self._persist_chunk_metadata()
            return
        np.save(INDEX_EMBEDDINGS_FILE, self.embeddings)
        manifest = {
            "updated_at": datetime.now().isoformat(),
            "embedding_model": EMBEDDING_MODEL_NAME,
            "chunk_count": len(self.chunks),
            "signature": self._index_signature(),
        }
        INDEX_MANIFEST_FILE.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        self._persist_chunk_metadata()

    def _restore_index_if_possible(self) -> bool:
        if not INDEX_EMBEDDINGS_FILE.exists() or not INDEX_MANIFEST_FILE.exists() or not self.chunks:
            return False
        try:
            manifest = json.loads(INDEX_MANIFEST_FILE.read_text(encoding="utf-8"))
            if manifest.get("embedding_model") != EMBEDDING_MODEL_NAME:
                return False
            if manifest.get("chunk_count") != len(self.chunks):
                return False
            if manifest.get("signature") != self._index_signature():
                return False
            embeddings = np.load(INDEX_EMBEDDINGS_FILE)
            if embeddings.shape[0] != len(self.chunks):
                return False
            self.embeddings = embeddings.astype(np.float32)
            logger.info("Restored semantic index snapshot with %d embeddings", len(self.chunks))
            return True
        except Exception:
            logger.warning("Failed to restore semantic index snapshot", exc_info=True)
            return False

    def _build_index(self):
        if not self.chunks:
            self.embeddings = None
            self._save_index_snapshot()
            return
        model = get_embedding_model()
        texts = [c.text for c in self.chunks]
        logger.info("Encoding %d chunks...", len(texts))
        emb = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        self.embeddings = np.array(emb, dtype=np.float32)
        logger.info("Index built: %d embeddings, shape %s", len(texts), self.embeddings.shape)
        self._save_index_snapshot()

    # Document management
    def add_document_bytes(self, filename: str, data: bytes) -> Document:
        save_path = KNOWLEDGE_BASE_DIR / filename
        save_path.write_bytes(data)
        content = normalize_text(extract_text(save_path))
        if not content.strip():
            save_path.unlink(missing_ok=True)
            raise ValueError("The uploaded file appears to be empty or could not be read.")
        doc_id = hashlib.md5(filename.encode()).hexdigest()[:12]
        previous_doc = self.documents.get(doc_id)
        self.chunks = [c for c in self.chunks if c.doc_id != doc_id]
        self.documents.pop(doc_id, None)
        self._ingest_file(save_path, created_at=previous_doc.created_at if previous_doc else None)
        self._build_index()
        return self.documents[doc_id]

    def delete_document(self, doc_id: str) -> bool:
        doc = self.documents.pop(doc_id, None)
        if not doc:
            return False
        self.chunks = [c for c in self.chunks if c.doc_id != doc_id]
        self._build_index()
        file_path = KNOWLEDGE_BASE_DIR / doc.filename
        if file_path.exists():
            file_path.unlink()
        return True

    def list_documents(self) -> list[dict]:
        return [{"doc_id": d.doc_id, "filename": d.filename, "category": d.category,
                 "chunk_count": d.chunk_count, "size": len(d.content)}
                for d in self.documents.values()]

    def get_categories(self) -> list[str]:
        return sorted(set(d.category for d in self.documents.values()))

    def get_stats(self) -> dict:
        return {
            "total_documents": len(self.documents),
            "total_chunks": len(self.chunks),
            "categories": len(self.get_categories()),
            "total_queries": self.query_count + len(self.analytics.queries),
            "total_feedback": len(self.analytics.feedback),
            "total_conversations": len(self.analytics.conversations),
        }

    # Retrieval
    def retrieve(self, query: str, top_k: int = TOP_K, category: Optional[str] = None) -> list[dict]:
        query = preprocess_query(query)
        category = category.strip() if category else None
        if not query:
            return []
        if not self.chunks or self.embeddings is None:
            return []
        model = get_embedding_model()
        query_emb = model.encode(query, normalize_embeddings=True)
        query_tokens = tokenize(query)
        candidate_count = top_k * RERANK_CANDIDATE_MULTIPLIER

        if category:
            indices = [i for i, c in enumerate(self.chunks) if c.category.lower() == category.lower()]
            if not indices:
                return []
            subset = self.embeddings[indices]
            scores = np.dot(subset, query_emb)
            local_top = np.argsort(scores)[::-1][:candidate_count]
            top_pairs = [(indices[i], float(scores[i])) for i in local_top]
        else:
            scores = np.dot(self.embeddings, query_emb)
            top_idx = np.argsort(scores)[::-1][:candidate_count]
            top_pairs = [(int(i), float(scores[i])) for i in top_idx]

        results = []
        for idx, semantic_score in top_pairs:
            if semantic_score < MIN_RELEVANCE_SCORE:
                continue
            chunk = self.chunks[idx]
            overlap_score = lexical_overlap_score(query_tokens, chunk.text)
            # Prioritize semantic meaning (85%) and add a small keyword precision boost (15%).
            reranked_score = RERANK_SEMANTIC_WEIGHT * semantic_score + RERANK_LEXICAL_WEIGHT * overlap_score
            results.append({
                "chunk_id": chunk.chunk_id, "doc_id": chunk.doc_id,
                "filename": chunk.filename, "category": chunk.category,
                "text": chunk.text, "score": reranked_score, "semantic_score": semantic_score,
                "keyword_overlap": overlap_score, "position": chunk.position,
                "created_at": chunk.created_at})
        return heapq.nlargest(top_k, results, key=lambda r: r["score"])

    # Answer generation
    async def generate_answer(self, query: str, category: Optional[str] = None,
                              conversation_history: list = None) -> dict:
        self.query_count += 1
        start_time = time.time()
        query = preprocess_query(query)
        logger.info("Query: %s | Category: %s", query[:80], category or "all")

        retrieved = self.retrieve(query, category=category)

        if not retrieved:
            response_time = round(time.time() - start_time, 2)
            self.analytics.log_query(query, category or "", [], response_time, 0,
                                     retrieval_status="no_hit", top_score=0.0)
            return {
                "answer": "Information not found in knowledge base.",
                "sources": [], "query": query, "chunks_retrieved": 0,
                "response_time": response_time}

        # Build context from retrieved chunks
        context_parts = []
        for i, r in enumerate(retrieved, 1):
            context_parts.append(f"[Source {i}: {r['filename']} — {r['category']}]\n{r['text']}")
        context = "\n\n---\n\n".join(context_parts)

        # Build conversation history for multi-turn
        history_messages = []
        if conversation_history and len(conversation_history) > 0:
            for msg in conversation_history[-6:]:
                role = "user" if msg.get("role") == "user" else "assistant"
                history_messages.append({"role": role, "content": msg.get("content", "")[:300]})

        system_prompt = (
            "You are InfoFlow AI, an intelligent internal knowledge assistant for TechNova Solutions employees.\n\n"
            "RULES:\n"
            "- Answer ONLY using the provided context documents. Do not use outside knowledge.\n"
            "- If the answer is not found in the context, respond exactly: "
            '"Information not found in knowledge base."\n'
            "- Cite which source document(s) your answer comes from using [Source N] notation.\n"
            "- Use bullet points for clarity.\n"
            "- Be concise, professional, and helpful.\n"
            "- Format your answer with markdown for readability."
        )

        messages = [{"role": "system", "content": system_prompt}]
        messages.extend(history_messages)
        messages.append({"role": "user", "content": f"CONTEXT FROM INTERNAL DOCUMENTS:\n{context}\n\nEMPLOYEE QUESTION: {query}"})

        try:
            from groq import Groq
            client = Groq(api_key=GROQ_API_KEY or os.getenv("GROQ_API_KEY"))
            completion = client.chat.completions.create(
                model=GROQ_MODEL,
                messages=messages,
                temperature=0.3,
                max_tokens=1024,
            )
            answer = completion.choices[0].message.content.strip()
        except Exception as e:
            logger.error("Groq LLM error: %s", str(e))
            answer = f"⚠️ Error generating answer: {str(e)}"

        # Build source references
        sources = []
        seen_docs = set()
        for r in retrieved:
            if r["doc_id"] not in seen_docs:
                seen_docs.add(r["doc_id"])
                sources.append({
                    "filename": r["filename"], "category": r["category"],
                    "relevance": round(r["score"] * 100, 1),
                    "excerpt": r["text"][:200] + "..." if len(r["text"]) > 200 else r["text"]})

        response_time = round(time.time() - start_time, 2)
        logger.info("Response generated in %.2fs | Sources: %d", response_time, len(sources))
        top_score = retrieved[0]["score"] if retrieved else 0.0
        retrieval_status = "low_confidence" if top_score < LOW_CONFIDENCE_SCORE else "healthy"
        self.analytics.log_query(query, category or "", sources, response_time, len(retrieved),
                                 retrieval_status=retrieval_status, top_score=top_score)

        return {
            "answer": answer, "sources": sources, "query": query,
            "chunks_retrieved": len(retrieved), "response_time": response_time}
