import requests
import chromadb
import pymupdf
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

PDF_PATH = (
    BASE_DIR
    / "documents"
    / "EU_CBAM_Knowledge_Base_RAG_public.pdf"
)


def extract_text(pdf_path):
    pages = []

    with pymupdf.open(pdf_path) as document:
        for page_number, page in enumerate(document, start=1):
            text = page.get_text("text")

            if text.strip():
                pages.append({
                    "page": page_number,
                    "text": text
                })

    return pages



def create_chunks(pages, chunk_size=1000, overlap=150):
    chunks = []

    for page in pages:
        text = page["text"]
        start = 0

        while start < len(text):
            end = start + chunk_size
            chunk_text = text[start:end].strip()

            if chunk_text:
                chunks.append({
                    "chunk_index": len(chunks),
                    "page": page["page"],
                    "text": chunk_text
                })

            start += chunk_size - overlap

    return chunks



def embed_and_store(chunks):
    if not chunks:
        print("No chunks to store.")
        return

    # Connect to Ollama
    ollama_url = "http://localhost:11434/api/embed"

    # Connect to local ChromaDB
    client = chromadb.PersistentClient(
        path=str(BASE_DIR / "vector_store")
    )

    # Start fresh so chunks from previously ingested documents don't linger
    try:
        client.delete_collection("cbam_documents")
        print("Cleared existing collection: cbam_documents")
    except Exception:
        pass  # collection didn't exist yet

    collection = client.get_or_create_collection(
        name="cbam_documents",
        embedding_function=None
    )

    batch_size = 16
    total_chunks = len(chunks)

    for start in range(0, total_chunks, batch_size):
        batch = chunks[start:start + batch_size]

        texts = [chunk["text"] for chunk in batch]

        # Generate embeddings using Ollama
        response = requests.post(
            ollama_url,
            json={
                "model": "nomic-embed-text",
                "input": texts
            },
            timeout=120
        )

        response.raise_for_status()

        embeddings = response.json()["embeddings"]

        # Store chunks and embeddings in ChromaDB
        ids = [
            f"{PDF_PATH.stem}-chunk-{start + i}"
            for i in range(len(batch))
        ]

        metadatas = [
            {
                "source": PDF_PATH.name,
                "page": chunk["page"],
                "chunk_index": chunk["chunk_index"]
            }
            for chunk in batch
        ]

        collection.upsert(
            ids=ids,
            documents=texts,
            embeddings=embeddings,
            metadatas=metadatas
        )

        print(
            f"Stored {min(start + batch_size, total_chunks)}"
            f" / {total_chunks} chunks"
        )

    print("Embedding and storage completed!")
    print("Total chunks stored:", total_chunks)
    print("Vector database:", BASE_DIR / "vector_store")



def main():
    if not PDF_PATH.exists():
        print(f"PDF not found: {PDF_PATH}")
        print("Please check the PDF filename and documents folder.")
        return

    pages = extract_text(PDF_PATH)
    chunks = create_chunks(pages)
    

    print("PDF extraction completed!")
    print("Pages extracted:", len(pages))
    print("Chunks created:", len(chunks))
    embed_and_store(chunks)

    for index, chunk in enumerate(chunks[:3], start=1):
        print(f"\n--- Chunk {index}, Page {chunk['page']} ---")
        print(chunk["text"][:300])


if __name__ == "__main__":
    main()
