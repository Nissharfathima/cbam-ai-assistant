
import requests

from backend.retrieve import retrieve_chunks


OLLAMA_CHAT_URL = "http://localhost:11434/api/chat"

# Change this if your installed chat model has a different name.
CHAT_MODEL = "llama3.2:3b"


def ask_question(question):
    # Retrieve relevant chunks from ChromaDB
    chunks = retrieve_chunks(question, top_k=5)

    if not chunks:
        return "I couldn't find relevant information in the documents."

    # Build context from retrieved chunks
    context_parts = []

    for chunk in chunks:
        context_parts.append(
            f"""
Source: {chunk['source']}
Page: {chunk['page']}

Content:
{chunk['text']}
"""
        )

    context = "\n\n".join(context_parts)

    # Instructions for the local LLM
    system_prompt = """
You are a helpful CBAM compliance assistant.

Answer the user's question using only the provided document context.

Rules:
- Do not invent facts.
- If the context does not contain the answer, say so.
- Explain regulatory concepts clearly.
- Include source filenames and page numbers when relevant.
"""

    user_prompt = f"""
Document context:
{context}

Question:
{question}
"""

    # Generate the answer using Ollama
    response = requests.post(
        OLLAMA_CHAT_URL,
        json={
            "model": CHAT_MODEL,
            "messages": [
                {
                    "role": "system",
                    "content": system_prompt
                },
                {
                    "role": "user",
                    "content": user_prompt
                }
            ],
            "stream": False
        },
        timeout=300
    )

    response.raise_for_status()

    result = response.json()

    return result["message"]["content"]


if __name__ == "__main__":
    while True:
        question = input("\nAsk your CBAM assistant (type 'exit' to quit): ")

        if question.lower() == "exit":
            break

        answer = ask_question(question)

        print("\nAssistant:")
        print(answer)
