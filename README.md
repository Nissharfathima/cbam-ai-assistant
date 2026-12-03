# CBAM AI Assistant

A local Retrieval-Augmented Generation (RAG) chatbot that answers questions about CBAM compliance using document retrieval and a locally running language model.

No cloud APIs and no API keys. Everything runs on your machine.

**Version 2.0.0**: conversation history, section-based chunking, a larger local model and a simplified prompt. See [What's new in Version 2](#whats-new-in-version-2).

## Screenshots

### Version 2

**Conversation history: the request payload sent to `/chat` carries earlier turns**

<img src="docs/images/v2-conversation-history.png" width="900" alt="Chat answering 'Which products are covered by CBAM?' with all six sectors, followed by 'What is CN'. Browser DevTools Network tab shows the /chat request payload containing a history array of previous user and assistant messages">

**Follow-up question answered from the CN-code table**

<img src="docs/images/v2-follow-up-cn-codes.png" width="700" alt="Chat explaining Combined Nomenclature (CN), then answering a question about CN codes by listing the cement CN codes from the knowledge base">

### Version 1

**Home screen with suggested questions**

<img src="docs/images/home-screen.png" width="700" alt="CBAM AI Assistant home screen showing six suggested CBAM questions and a message box">

**Answer grounded in the source document**

<img src="docs/images/chat-answer.png" width="700" alt="CBAM AI Assistant answering 'Which products are covered by CBAM?' with the six covered sectors, citing page 9 of the knowledge base PDF">

## What's new in Version 2

### The problem

Asked *"Which products are covered by CBAM?"*, Version 1 often listed only four of the six sectors and left out **aluminium** and **hydrogen**. At one point it even listed products the document explicitly **excludes**.

Debugging showed that the model wasn't the main issue. Retrieval was.

### What was wrong, and how it was fixed

| # | Problem found | Root cause | Fix |
|---|---|---|---|
| 1 | Sectors missing from answers | Fixed 1,000-character chunks glued the "six sectors" sentence to half of a CN-code table. The table was cut before the aluminium and hydrogen rows, so the model followed the table. | **Section-based chunking**: split on the document's own headings (`2.1.1`, `A.4.1`, …), so each section is one self-contained chunk. |
| 2 | Huge or broken chunks | Large tables (up to ~9,600 characters) and rows cut mid-line | Size cap of ~1,500 characters, splitting **only between lines**. The section heading is repeated in every part. |
| 3 | Noise in chunks | Page headers, page numbers and table-of-contents pages were embedded as content | Skip the cover and TOC pages and strip repeated headers before chunking. |
| 4 | Old answers after changing the PDF | Re-ingesting added chunks without removing old ones, and the API cached the collection | Clear the collection on every ingest, and look it up on each request. |
| 5 | Follow-up questions ignored context | The frontend never sent history, and the retrieval query ignored it | Send `history` with each request. Combine the previous and current question for retrieval. Strip citations from past answers. |
| 6 | Wrong items and misread negations | `llama3.2:1b` dropped list items and read "not included" as "included" | Switched to `llama3.2:3b`. |
| 7 | Model refused to answer | A prompt of about 20 "do not" rules made the 3B model over-cautious, and it didn't connect "products" to "sectors" | **A short, positive prompt** (7 guidelines), with one line connecting the user's wording to the document's wording. |

### Results

| Metric | Version 1 | Version 2 |
|---|---|---|
| Chunks in vector store | 273 (fixed-size) | 179 (one topic each) |
| "Which products are covered?" | 4 of 6 sectors | **All 6 sectors** |
| Follow-up questions | Not supported | Supported via conversation history |
| Prompt size for that question | ~1,150 tokens | ~950 tokens |

### Key learnings

1. **Chunking matters more than the model.** Switching models didn't fix the missing sectors. Fixing the chunks did.
2. **Read the document before writing the chunker.** Its headings, page headers, TOC and tables decide the strategy.
3. **Every chunk should make sense on its own.** Repeat the heading in every part.
4. **Check the retrieved chunks before blaming the LLM.** Printing them showed the real problem straight away.
5. **Small models need a few positive instructions, not long lists of prohibitions.**

### Known limitations

- A question that asks about several sectors at once (for example, CN codes for all six) may be answered for only the first one, because only the top 3 sections are retrieved.
- Answers can refer to internal source IDs (S1–S5) instead of regulation names.
- The sources list includes every retrieved chunk, not only the ones the answer used.
- On CPU, the 3B model takes roughly 30–60 seconds per answer.

### Next steps

- **Retrieval accuracy**: hybrid search (keywords plus vectors) for exact CN codes, re-ranking, and splitting multi-part questions into several queries.
- **Response time**: streaming responses token by token, and GPU acceleration where available.
- **Source citations**: map S1–S5 to regulation names, and cite only the sections the answer used.
- **Evaluation**: a small test set of questions with expected answers, to measure each change.

## Tech Stack

- React – Frontend (built with Vite)
- FastAPI – Backend API
- Ollama – Local LLM and embeddings
- ChromaDB – Vector database
- PyMuPDF – PDF text extraction

## Prerequisites

Install the following before running the application:

- Python (3.10 or newer)
- Node.js and npm (Node 18 or newer)
- Ollama: https://ollama.com/download

## 1. Clone the Repository

```bash
git clone https://github.com/Nissharfathima/cbam-ai-assistant.git
cd cbam-ai-assistant
```

## 2. Set Up Ollama

Install Ollama and download the required models:

```bash
ollama pull nomic-embed-text
```

Download the chat model used in `backend/chat.py` (default: `llama3.2:3b`):

```bash
ollama pull llama3.2:3b
```

To use a different model, pull it and change `CHAT_MODEL` in [`backend/chat.py`](backend/chat.py).

Make sure Ollama is running. It usually starts automatically after install. If not, run `ollama serve`.

## 3. Set Up the Backend

Create and activate a Python virtual environment:

```bash
cd backend
python -m venv venv
```

Windows:

```bash
venv\Scripts\activate
```

macOS / Linux:

```bash
source venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Return to the project root:

```bash
cd ..
```

## 4. Add Documents and Create the Vector Database

The repository includes a sample document, `documents/EU_CBAM_Knowledge_Base_RAG_public.pdf`, a combined CBAM knowledge base built from five public EU sources (Regulation (EU) 2023/956, amending Regulation (EU) 2025/2083, the Commission CBAM factsheet and importer guidance, and the CN-code default values table). You can run ingestion right away.

The ingestion script reads the PDF named in `PDF_PATH` at the top of [`backend/ingest.py`](backend/ingest.py). To use your own permitted PDF, place it in the `documents/` folder and update that filename.

Run the ingestion script from the project root:

```bash
python -m backend.ingest
```

This extracts text from the PDFs, creates chunks, generates embeddings, and stores them in ChromaDB (the `vector_store/` folder).

Re-run this step whenever you add or change documents.

## 5. Start the Backend API

From the project root, with the virtual environment still active, run:

```bash
uvicorn backend.api:app --reload
```

The API will be available at:

http://127.0.0.1:8000

FastAPI documentation:

http://127.0.0.1:8000/docs

## 6. Start the Frontend

Open a new terminal:

```bash
cd frontend
npm install
npm start
```

Open the frontend URL shown in your terminal (by default http://localhost:5173).

## How It Works

1. User enters a question in the React UI.
2. FastAPI receives the question.
3. The question is converted into an embedding.
4. ChromaDB retrieves relevant document chunks.
5. The retrieved context is sent to Ollama.
6. The local LLM generates an answer based on the retrieved context.

```
PDF ──► extract lines ──► group by section heading ──► split long sections
                                    │
                                    ▼
                   embed (nomic-embed-text) ──► ChromaDB
                                                    │
Question + previous question ──► embed ──► similarity search
                                           (top 3 sections + neighbouring parts) ◄─┘
                              │
                              ▼
            local LLM answers using only that context
                              │
                              ▼
              FastAPI  /chat  ──►  React chat UI
```

## Project Structure

```
cbam-ai-assistant/
├── backend/
│   ├── ingest.py        # Extract, chunk by section, embed and store in ChromaDB
│   ├── retrieve.py      # Find the most relevant chunks for a question
│   ├── chat.py          # Build the prompt and call the local LLM
│   ├── api.py           # FastAPI app (GET /, POST /chat)
│   └── requirements.txt
├── frontend/            # React chat UI
├── documents/           # Source PDFs
└── vector_store/        # ChromaDB data (generated during ingestion)
```

## API

| Method | Endpoint | Body                              | Response                       |
|--------|----------|-----------------------------------|--------------------------------|
| GET    | `/`      | none                              | `{ "status": "running", ... }` |
| POST   | `/chat`  | `{ "question": "What is CBAM?", "history": [] }` | `{ "answer": "..." }`          |

`history` is optional: a list of earlier turns, each `{ "role": "user" | "assistant", "content": "..." }`. The backend uses the last 6 messages.

Example:

```bash
curl -X POST http://127.0.0.1:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"question": "What is CBAM?"}'
```

## Configuration

| What               | Where |
|--------------------|-------|
| Chat model         | `CHAT_MODEL` in [`backend/chat.py`](backend/chat.py) |
| Embedding model    | `"model"` in [`backend/ingest.py`](backend/ingest.py) and [`backend/retrieve.py`](backend/retrieve.py) (keep them the same) |
| PDF to ingest      | `PDF_PATH` in [`backend/ingest.py`](backend/ingest.py) |
| API URL (frontend) | `API_URL` in [`frontend/src/api.js`](frontend/src/api.js) |
| Allowed origins    | `allow_origins` in [`backend/api.py`](backend/api.py) |

## Troubleshooting

| Problem | Fix |
|---------|-----|
| UI shows **API offline** | Start the backend (step 5) and make sure it's on port 8000. |
| `Collection [cbam_documents] does not exist` | Run the ingestion step (step 4) first. |
| `Failed to get answer from assistant` / HTTP 500 | Ollama isn't running or a model is missing. Run `ollama list` and pull the models from step 2. |
| `ModuleNotFoundError: No module named 'backend'` | Run `ingest` and `uvicorn` from the **project root**, not from inside `backend/`. |
| PowerShell blocks `venv\Scripts\activate` | Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once. |
| CORS error in the browser console | Add your frontend's URL to `allow_origins` in `backend/api.py`. |
| Answers are slow | Normal on CPU. A local model can take 10 to 60 seconds per answer. |

## Notes

- The application runs locally and requires Ollama.
- The vector database is generated locally during ingestion.
- Do not commit confidential documents, credentials, or environment files.
- Sample document: `EU_CBAM_Knowledge_Base_RAG_public.pdf` restructures and summarises public EU sources. Source: © European Union, reused under the Commission reuse policy (CC BY 4.0).
- This is a learning project. Answers may be incomplete or wrong. Always check the original regulation before making compliance decisions.

## Author

Built by **Nisshar Fathima** ([@Nissharfathima](https://github.com/Nissharfathima)).
