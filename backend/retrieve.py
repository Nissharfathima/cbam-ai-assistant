
import requests
import chromadb
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

OLLAMA_URL = "http://localhost:11434/api/embed"

client = chromadb.PersistentClient(
    path=str(BASE_DIR / "vector_store")
)

def retrieve_chunks(question, top_k=5):
    # Look up the collection on every call so a re-ingest is picked up
    # without restarting the API
    collection = client.get_collection(
        name="cbam_documents"
    )

    # Convert the question into an embedding
    response = requests.post(
        OLLAMA_URL,
        json={
            "model": "nomic-embed-text",
            "input": question
        },
        timeout=120
    )

    response.raise_for_status()

    question_embedding = response.json()["embeddings"][0]

    # Search ChromaDB for similar document chunks
    results = collection.query(
        query_embeddings=[question_embedding],
        n_results=top_k
    )

    retrieved_chunks = []

    for i, document in enumerate(results["documents"][0]):
        metadata = results["metadatas"][0][i]

        retrieved_chunks.append({
            "text": document,
            "source": metadata["source"],
            "page": metadata["page"]
        })

    return retrieved_chunks


if __name__ == "__main__":
    question = input("Ask a CBAM question: ")

    chunks = retrieve_chunks(question)

    for index, chunk in enumerate(chunks, start=1):
        print(f"\n--- Result {index} ---")
        print(f"Source: {chunk['source']}")
        print(f"Page: {chunk['page']}")
        print(chunk["text"])
