# CBAM AI Assistant

A local Retrieval-Augmented Generation (RAG) chatbot that answers questions about CBAM compliance using document retrieval and a locally running language model.

No cloud APIs and no API keys. Everything runs on your machine.

**Version 1.0.0**: first release. Further optimisations are planned.

## Screenshots

**Home screen with suggested questions**

<img src="docs/images/home-screen.png" width="700" alt="CBAM AI Assistant home screen showing six suggested CBAM questions and a message box">

**Answer grounded in the source document**

<img src="docs/images/chat-answer.png" width="700" alt="CBAM AI Assistant answering 'Which products are covered by CBAM?' with the six covered sectors, citing page 9 of the knowledge base PDF">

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
PDF ──► extract text ──► chunk ──► embed (nomic-embed-text) ──► ChromaDB
                                                                  │
Question ──► embed ──► similarity search (top 5 chunks) ◄─────────┘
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
│   ├── ingest.py        # Extract, chunk, embed and store PDFs in ChromaDB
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
| POST   | `/chat`  | `{ "question": "What is CBAM?" }` | `{ "answer": "..." }`          |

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
