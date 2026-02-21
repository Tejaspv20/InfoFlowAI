# InfoFlow AI — Internal Knowledge Hub

An intelligent conversational AI chatbot that serves as a centralized knowledge hub for company employees. Powered by **RAG (Retrieval Augmented Generation)** with **Sentence Transformers** for embedding-based retrieval and **Groq** for fast LLM inference.

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Configure your API key
cp .env.example .env
# Edit .env and add your Groq API key (get one at https://console.groq.com/keys)

# 3. Start the server
python app.py
```

Open **http://localhost:8000** in your browser.

## Features

- 🤖 **RAG-powered Q&A** — Ask questions in natural language, get cited answers
- 📄 **Multi-file upload** — Drag & drop .md, .txt, .pdf, .csv files
- 🔍 **Category filtering** — Filter by HR, IT, Security, etc.
- 📊 **Live dashboard** — Document count, chunks, categories, query stats
- 💬 **Conversation history** — Multi-turn context and saved sessions
- 📈 **Analytics dashboard** — Query trends, feedback tracking, usage insights
- 🎨 **Premium UI** — Dark glassmorphism design with animations

## Architecture

```
Employee → Chat UI → FastAPI → Embedding Retrieval (Sentence Transformers) → Groq LLM → Answer + Sources
```

## Pre-loaded Knowledge Base

Sample documents covering HR policies, IT support, company info, onboarding, holidays, training, security, expenses, and more.

## Tech Stack

- **Backend**: Python, FastAPI, Sentence Transformers, NumPy
- **Frontend**: HTML, CSS, JavaScript
- **LLM**: Groq (Llama 4 Scout / Llama 4 Maverick)
- **Embeddings**: all-MiniLM-L6-v2 (via sentence-transformers)

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `GROQ_API_KEY` | *(required)* | Your Groq API key |
| `GROQ_MODEL` | `meta-llama/llama-4-scout-17b-16e-instruct` | Groq model for answer generation |
