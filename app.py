"""
InfoFlow AI — FastAPI Backend
Full-featured RAG knowledge assistant with analytics, feedback, and conversation history.
"""

import os
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List
from dotenv import load_dotenv

from rag_engine import RAGEngine, SUPPORTED_EXTENSIONS

load_dotenv()

# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------
app = FastAPI(title="InfoFlow AI", description="Internal Knowledge Hub powered by RAG", version="2.0.0")

app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"])

rag = RAGEngine()

STATIC_DIR = Path(__file__).parent / "static"
STATIC_DIR.mkdir(exist_ok=True)


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
class ChatRequest(BaseModel):
    query: str
    category: Optional[str] = None
    session_id: Optional[str] = None
    conversation_history: Optional[list] = None


class FeedbackRequest(BaseModel):
    query: str
    rating: str  # "up" or "down"
    comment: Optional[str] = ""


class SaveConversationRequest(BaseModel):
    session_id: str
    messages: list


# ---------------------------------------------------------------------------
# Chat API
# ---------------------------------------------------------------------------
@app.post("/api/chat")
async def chat(request: ChatRequest):
    if not request.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty")
    result = await rag.generate_answer(
        request.query, category=request.category,
        conversation_history=request.conversation_history)
    return result


# ---------------------------------------------------------------------------
# Document Management
# ---------------------------------------------------------------------------
@app.get("/api/documents")
async def list_documents():
    return {"documents": rag.list_documents()}


@app.post("/api/upload")
async def upload_documents(files: List[UploadFile] = File(...)):
    results, errors = [], []
    for file in files:
        ext = Path(file.filename).suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            errors.append({"filename": file.filename,
                           "error": f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"})
            continue
        data = await file.read()
        if len(data) > 10 * 1024 * 1024:
            errors.append({"filename": file.filename, "error": "File too large. Maximum size is 10MB."})
            continue
        try:
            doc = rag.add_document_bytes(file.filename, data)
            results.append({"filename": doc.filename, "doc_id": doc.doc_id,
                            "category": doc.category, "chunk_count": doc.chunk_count, "status": "success"})
        except Exception as e:
            errors.append({"filename": file.filename, "error": str(e)})
    return {"message": f"Processed {len(results) + len(errors)} file(s): {len(results)} succeeded, {len(errors)} failed.",
            "uploaded": results, "errors": errors}


@app.delete("/api/documents/{doc_id}")
async def delete_document(doc_id: str):
    if not rag.delete_document(doc_id):
        raise HTTPException(status_code=404, detail="Document not found")
    return {"message": "Document deleted successfully"}


# ---------------------------------------------------------------------------
# Categories & Stats
# ---------------------------------------------------------------------------
@app.get("/api/categories")
async def get_categories():
    return {"categories": rag.get_categories()}


@app.get("/api/stats")
async def get_stats():
    return rag.get_stats()


@app.get("/api/health")
async def health():
    groq_key = os.getenv("GROQ_API_KEY", "")
    return {
        "status": "ok",
        "engine": "embedding",
        "llm_provider": "groq",
        "llm_model": os.getenv("GROQ_MODEL", "meta-llama/llama-4-scout-17b-16e-instruct"),
        "api_key_configured": bool(groq_key),
    }


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------
@app.get("/api/analytics")
async def get_analytics():
    return rag.analytics.get_analytics()


# ---------------------------------------------------------------------------
# Feedback
# ---------------------------------------------------------------------------
@app.post("/api/feedback")
async def submit_feedback(request: FeedbackRequest):
    rag.analytics.log_feedback("", request.query, request.rating, request.comment or "")
    return {"message": "Feedback recorded. Thank you!"}


# ---------------------------------------------------------------------------
# Conversation History
# ---------------------------------------------------------------------------
@app.post("/api/conversations")
async def save_conversation(request: SaveConversationRequest):
    rag.analytics.save_conversation(request.session_id, request.messages)
    return {"message": "Conversation saved."}


@app.get("/api/conversations")
async def list_conversations():
    convos = rag.analytics.get_conversations()
    summaries = []
    for sid, data in convos.items():
        msgs = data.get("messages", [])
        first_query = next((m["content"] for m in msgs if m.get("role") == "user"), "New conversation")
        summaries.append({
            "session_id": sid,
            "title": first_query[:60] + ("..." if len(first_query) > 60 else ""),
            "message_count": len(msgs),
            "updated_at": data.get("updated_at", ""),
        })
    return {"conversations": sorted(summaries, key=lambda x: x["updated_at"], reverse=True)}


@app.get("/api/conversations/{session_id}")
async def get_conversation(session_id: str):
    msgs = rag.analytics.get_conversation(session_id)
    if not msgs:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"session_id": session_id, "messages": msgs}


@app.delete("/api/conversations/{session_id}")
async def delete_conversation(session_id: str):
    if not rag.analytics.delete_conversation(session_id):
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"message": "Conversation deleted."}


# ---------------------------------------------------------------------------
# Frontend Serving
# ---------------------------------------------------------------------------
@app.get("/")
async def serve_index():
    index_path = STATIC_DIR / "index.html"
    if index_path.exists():
        return FileResponse(index_path)
    return JSONResponse({"message": "InfoFlow AI API is running. Frontend not found."})


@app.get("/analytics")
async def serve_analytics():
    analytics_path = STATIC_DIR / "analytics.html"
    if analytics_path.exists():
        return FileResponse(analytics_path)
    return JSONResponse({"message": "Analytics page not found."})


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 9000))
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="info")
