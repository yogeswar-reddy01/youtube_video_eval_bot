# YouTube RAG Bot — AI-Powered YouTube Video Q&A using RAG, Hybrid Search & LLMs

> Chat with a YouTube video's English transcript and get answers linked to the relevant moments. The project combines semantic retrieval, BM25 keyword search, cross-encoder reranking, and Ollama or Google Gemini.

[![Python](https://img.shields.io/badge/Python-3.11+-blue?logo=python)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-green?logo=fastapi)](https://fastapi.tiangolo.com)
[![LangChain](https://img.shields.io/badge/LangChain-RAG%20Pipeline-blue)](https://langchain.com)
[![Qdrant](https://img.shields.io/badge/Qdrant-Vector%20Database-red)](https://qdrant.tech)
[![Ollama](https://img.shields.io/badge/Ollama-Local%20LLM-black)](https://ollama.com)
[![RAGAS](https://img.shields.io/badge/RAGAS-Evaluated-purple)](https://docs.ragas.io)
[![LangSmith](https://img.shields.io/badge/LangSmith-Observability-orange)](https://smith.langchain.com)
[![License](https://img.shields.io/badge/License-MIT-yellow)](LICENSE)

---

## What Is YouTube RAG Bot?

**YouTube RAG Bot** turns the English transcript of a YouTube video into an interactive knowledge base. Ask natural-language questions and get answers grounded in what the speaker said, with timestamps linked to relevant parts of the transcript.

It includes **TubeTalk**, a Chrome Extension popup for chatting about the video while you watch. Each answer includes a timestamp and a button to jump to that part of the video.

---

## Features

- **Hybrid retrieval** — combines dense vector search (`intfloat/e5-base-v2`) with BM25 keyword search, then merges and deduplicates results for higher recall than either approach alone
- **Query rewriting + expansion** — LLM rewrites and expands the user's query into multiple variants before retrieval, catching relevant content the original phrasing would miss
- **Cross-encoder reranking** — `cross-encoder/ms-marco-MiniLM-L-6-v2` rescores all retrieved chunks for precision, reducing noisy context passed to the LLM
- **Transcript-grounded timestamps** — answer sentences are matched back to relevant transcript chunks, and timestamps are assigned from those chunks rather than trusted from generated text
- **Chrome Extension** — a dark-themed chat popup with video readiness status, suggested questions, per-video chat history, and clickable jump-to-timestamp buttons
- **Short transcript chunks** — 40-word windows keep timestamps more precise; older indexed videos are automatically re-embedded when processed
- **Local LLM inference** — uses Ollama (Phi-3) by default; no model API key is needed for generation
- **Multi-LLM support** — optionally switch generation to Google Gemini with environment variables
- **RAGAS evaluation** — pipeline benchmarked on Faithfulness (0.75) and Answer Relevancy (0.71) using a custom evaluation dataset
- **LangSmith observability** — full trace visibility for every retrieval and generation step; latency, token counts, and prompt inspection out of the box

---

## Architecture

```
YouTube Video URL
       │
       ▼
Transcript Extraction          ← youtube_transcript_api
       │
       ▼
Chunking (40-word windows)     ← timestamp-aware segments
       │
       ▼
Embedding (intfloat/e5-base-v2)
       │
       ▼
Qdrant Vector Store            ← per-video namespace filtering
       │
──── Query Time ────────────────────────────────────────
       │
       ▼
Query Rewriting + Expansion    ← LLM generates 3 variants
       │
       ▼
Hybrid Retrieval
├── Dense Vector Search        ← semantic similarity
└── BM25 Keyword Search        ← exact term matching
       │
       ▼
Deduplication + Merging
       │
       ▼
Cross-Encoder Reranking        ← ms-marco-MiniLM-L-6-v2
       │
       ▼
Top-5 Context Chunks
       │
       ▼
LLM Generation (Phi3 / Gemini)
       │
       ▼
Timestamp-Grounded JSON Response
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend API | FastAPI + Uvicorn |
| RAG Framework | LangChain |
| LLM (local) | Ollama — Phi3 |
| LLM (cloud) | Google Gemini |
| Embeddings | HuggingFace `intfloat/e5-base-v2` |
| Vector Database | Qdrant |
| Keyword Search | BM25 (rank-bm25) |
| Reranking | `cross-encoder/ms-marco-MiniLM-L-6-v2` |
| Transcript Extraction | youtube-transcript-api |
| Chrome Extension | Manifest V3 |
| Evaluation | RAGAS |
| Observability | LangSmith |

---

## Quick Start

### Prerequisites

- Python 3.11+
- [Ollama](https://ollama.com) installed
- [Qdrant](https://qdrant.tech) running locally (Docker recommended)

### 1. Clone and install

```powershell
git clone https://github.com/yogeswar-reddy01/youtube_video_eval_bot.git
cd youtube_video_eval_bot
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Activate the environment in PowerShell with `.\.venv\Scripts\Activate.ps1` if you prefer, or use `.venv\Scripts\python.exe` for commands below.

### 2. Start Qdrant

Run this only if Qdrant is not already running. A named container makes it easy to start again without creating a second container that conflicts on port `6333`.

```powershell
docker run -d --name youtube-rag-qdrant -p 6333:6333 -p 6334:6334 qdrant/qdrant
```

If the named container already exists but is stopped, start it with `docker start youtube-rag-qdrant`. Check whether it is running with `docker ps`; do not launch a second container on an occupied port.

### 3. Pull Ollama models

```bash
ollama pull phi3
ollama pull nomic-embed-text
```

Ollama should be running locally. The embedding model is downloaded from Hugging Face when the app first loads.

### 4. Configure environment

Ollama is the default LLM provider, so no `.env` file or API key is required for local generation. To use Gemini instead, create a `.env` file:

```env
LLM_PROVIDER=gemini
GOOGLE_API_KEY=your_google_api_key
```

To enable LangSmith tracing, also add:

```env
LANGCHAIN_API_KEY=your_langsmith_key
LANGCHAIN_PROJECT=youtube-rag-bot
```

### 5. Start the server

```powershell
.\.venv\Scripts\python.exe -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Open the API at <http://127.0.0.1:8000> or the interactive Swagger page at <http://127.0.0.1:8000/docs>. Keep this terminal open while using the extension. If port `8000` is already occupied, use the existing server rather than starting another copy.

---

## API Endpoints

### Process a YouTube Video

```bash
GET /process?video_id=VIDEO_ID
```

Extracts the English transcript, creates 40-word timestamped chunks, generates embeddings, and stores vectors in Qdrant. Run this once per video before asking questions. Processing an older index automatically rebuilds that video's chunks using the current chunk format.

The video must have English captions available. If captions are disabled or unavailable, the endpoint returns a clear error instead of indexing the video.

### Ask a Question

```bash
GET /ask?query=YOUR_QUESTION&video_id=VIDEO_ID
```

Runs query rewriting, retrieval, BM25 ranking, cross-encoder reranking, and LLM generation. The API returns answer segments with timestamps assigned from their matching transcript chunks.

**Example response:**

```json
{
  "segments": [
    {
      "sentence": "The speaker explains how embeddings capture semantic meaning for better search.",
      "timestamp": "01:23"
    },
    {
      "sentence": "RAG pipelines combine retrieval with generation to reduce hallucinations.",
      "timestamp": "02:10"
    }
  ]
}
```

---

## Chrome Extension

The extension opens a chat popup from the Chrome toolbar; answers appear in that popup, not as an overlay on the video.

**Setup:**

1. Open Chrome → `chrome://extensions`
2. Enable **Developer mode**
3. Click **Load unpacked** → select the `youtube-qa-extension/` folder
4. Open a YouTube video and click the extension icon to open the **TubeTalk** popup
5. Wait for the **Video ready** status, then choose a suggested prompt or type a question and press **Enter** or click **Ask**
6. Read the transcript-grounded answer and click **Jump** to seek to its timestamp

The backend must be running at `http://127.0.0.1:8000`. The extension requires a YouTube watch page (or `youtu.be` link) and a video with English captions. The popup displays a helpful error if the backend is unreachable or captions are unavailable.

**Features:**
- Automatically detects the current video's ID
- Keeps chat history separately for each video
- Provides prompt suggestions for summaries, key takeaways, real-world application, problems and solutions, and important moments
- Adds a clickable timestamp and jump button to each answer segment

After editing the extension files, return to `chrome://extensions` and click **Reload** on TubeTalk to load the changes.

**Example questions:**

- “Give me a quick summary of this video.”
- “What are the key takeaways I can apply in real life?”
- “What problem is discussed, and what solution is suggested?”
- “What are the most important moments and their timestamps?”
- “What does the speaker say about `<topic>`?”

Answers are based on transcript text only; the assistant does not analyze visual scenes. Ask about what is said in the video, and verify important answers against the linked timestamp.

---

## RAG Pipeline — Technical Details

### Retrieval Strategy

Standard RAG sends one query to a vector store. YouTube RAG Bot does more:

1. **Query rewriting** — the LLM rewrites the question to be more precise for semantic search
2. **Query expansion** — generates 3 alternate phrasings, retrieves for all of them
3. **Hybrid merge** — BM25 results are weighted ×2 and merged with vector results (BM25 catches exact terminology that semantic search misses)
4. **Deduplication** — removes duplicate chunks before reranking
5. **Cross-encoder reranking** — all candidates are re-scored with a cross-encoder for final precision

This multi-stage pipeline consistently outperforms single-query vector search on technical content.

### Chunking

Transcripts are chunked into 40-word windows with `start_time`, `end_time`, and a chunk-format version preserved as metadata. Existing videos are re-indexed when their stored chunk version is outdated. Each generated answer sentence is matched to its most relevant retrieved transcript chunk, and its timestamp is assigned from that chunk rather than trusting a timestamp generated by the LLM. Timestamps therefore identify the start of the best-matching chunk; they are not guaranteed to identify the exact word or frame.

---

## RAGAS Evaluation

The pipeline was benchmarked using RAGAS on a custom evaluation dataset.

| Metric | Score |
|---|---|
| Faithfulness | 0.75 |
| Answer Relevancy | 0.71 |

**Faithfulness** measures whether the generated answer is grounded in the retrieved context (hallucination resistance). **Answer Relevancy** measures how directly the answer addresses the question.

To run the evaluation yourself:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-evaluation.txt
.\.venv\Scripts\python.exe evaluation/run_ragas.py
```

Results are saved to `evaluation/ragas_results.json`.

---

## Project Structure

```
youtube_bot/
├── main.py                        # FastAPI app, lifespan, endpoints
├── service/
│   ├── ingestion_service.py       # Transcript → embeddings → Qdrant
│   ├── transcript_service.py      # YouTube transcript extraction + chunking
│   ├── vector_service.py          # Qdrant read/write, per-video filtering
│   ├── embedding_service.py       # HuggingFace e5-base-v2 singleton
│   ├── RAG_service.py             # Full RAG pipeline orchestration
│   ├── query_service.py           # Query rewriting + expansion
│   ├── BM25_service.py            # Keyword retrieval
│   ├── reranker_service.py        # Cross-encoder reranking
│   ├── LLM_service.py             # Multi-LLM factory (Ollama / Gemini)
│   └── qa_service.py              # Public API — process + answer
├── evaluation/
│   ├── eval_dataset.json          # Custom Q&A evaluation set
│   ├── generate_eval_answers.py   # Generate answers for evaluation
│   ├── run_ragas.py               # RAGAS evaluation runner
│   └── ragas_results.json         # Benchmark results
├── youtube-qa-extension/
│   ├── manifest.json              # Chrome Extension Manifest V3
│   ├── popup.html                 # TubeTalk chat popup UI
│   └── popup.js                   # Extension logic
├── tests/                         # Focused transcript and RAG tests
└── utils/
    └── logger.py
```

---

## Roadmap

- [ ] Docker Compose — one-command setup (app + Qdrant + Ollama)
- [ ] Streaming token responses
- [ ] Multi-video knowledge aggregation (ask across multiple videos)
- [ ] Conversational memory across turns
- [ ] Agentic RAG with LangGraph
- [ ] React frontend dashboard

---



---

## License

[MIT](LICENSE)

---

*Built with LangChain, Qdrant, Ollama, FastAPI, and the YouTube Transcript API.*
