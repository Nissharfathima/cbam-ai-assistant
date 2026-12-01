
import requests
import chromadb
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

OLLAMA_URL = "http://localhost:11434/api/embed"

client = chromadb.PersistentClient(
    path=str(BASE_DIR / "vector_store")
)


def retrieve_chunks(question, top_k=3):
    collection = client.get_collection(
        name="cbam_documents"
    )

    # Step 1: Embed the user's question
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

    # Step 2: Retrieve the most relevant chunks
    results = collection.query(
        query_embeddings=[question_embedding],
        n_results=top_k
    )

    retrieved_chunks = []
    seen_chunks = set()

    def add_chunk(chunk_id, document, metadata):
        if chunk_id in seen_chunks:
            return

        seen_chunks.add(chunk_id)

        retrieved_chunks.append({
            "text": document,
            "source": metadata["source"],
            "page": metadata["page"],
            "chunk_index": metadata.get("chunk_index")
        })

    # Step 3: Add the primary matching chunks
    for i, document in enumerate(results["documents"][0]):
        metadata = results["metadatas"][0][i]
        chunk_id = results["ids"][0][i]

        add_chunk(
            chunk_id,
            document,
            metadata
        )

    # Step 4: Retrieve neighboring chunks
    for chunk in list(retrieved_chunks):
        chunk_index = chunk.get("chunk_index")

        if chunk_index is None:
            continue

        page_chunks = collection.get(
            where={
                "$and": [
                    {"source": chunk["source"]},
                    {"page": chunk["page"]}
                ]
            },
            include=["documents", "metadatas"]
        )

        for i, metadata in enumerate(page_chunks["metadatas"]):
            neighbor_index = metadata.get("chunk_index")

            if neighbor_index is None:
                continue

            # Add previous or next chunk
            if abs(neighbor_index - chunk_index) == 1:
                add_chunk(
                    page_chunks["ids"][i],
                    page_chunks["documents"][i],
                    metadata
                )

    return retrieved_chunks



if __name__ == "__main__":
    question = input("Ask a CBAM question: ")

    chunks = retrieve_chunks(question)

    for index, chunk in enumerate(chunks, start=1):
        print(f"\n--- Result {index} ---")
        print(f"Source: {chunk['source']}")
        print(f"Page: {chunk['page']}")
        print(chunk["text"])
