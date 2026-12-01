
import requests
import time

from backend.retrieve import retrieve_chunks


OLLAMA_CHAT_URL = "http://localhost:11434/api/chat"

CHAT_MODEL = "llama3.2:1b"


def ask_question(question):

    total_start = time.perf_counter()

    # ----------------------------------
    # 1. Retrieve relevant document chunks
    # ----------------------------------
    retrieval_start = time.perf_counter()

    chunks = retrieve_chunks(question, top_k=3)

    retrieval_time = time.perf_counter() - retrieval_start

    if not chunks:
        print(f"Retrieval time: {retrieval_time:.2f} seconds")
        return "I couldn't find relevant information in the documents."

    # ----------------------------------
    # 2. Build document context
    # ----------------------------------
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

    # ----------------------------------
    # 3. System instructions
    # ----------------------------------
    system_prompt = """
You are a helpful CBAM compliance assistant.

Answer the user's question using only the provided document context.

Rules:
- Do not invent facts.
- If the context does not contain the answer, say so.
- Explain regulatory concepts clearly.
- Include source filenames and page numbers when relevant.
- Keep answers clear and concise.
"""

    user_prompt = f"""
Document context:
{context}

Question:
{question}
"""

    messages = [
        {
            "role": "system",
            "content": system_prompt
        },
        {
            "role": "user",
            "content": user_prompt
        }
    ]

    # ----------------------------------
    # 4. Generate answer using Ollama
    # ----------------------------------
    llm_start = time.perf_counter()

    response = requests.post(
        OLLAMA_CHAT_URL,
        json={
            "model": CHAT_MODEL,
            "messages": messages,
            "stream": False,
            "keep_alive": "10m",
            "options": {
                "num_predict": 250
            }
        },
        timeout=300
    )

    response.raise_for_status()

    result = response.json()

    llm_time = time.perf_counter() - llm_start

    # ----------------------------------
    # 5. Performance metrics
    # ----------------------------------
    total_time = time.perf_counter() - total_start

    eval_count = result.get("eval_count", 0)
    eval_duration = result.get("eval_duration", 0)

    prompt_eval_count = result.get("prompt_eval_count", 0)
    prompt_eval_duration = result.get("prompt_eval_duration", 0)

    # Ollama reports durations in nanoseconds
    generation_speed = 0

    if eval_duration > 0:
        generation_speed = eval_count / (eval_duration / 1_000_000_000)

    print("\n========== RAG PERFORMANCE ==========")
    print(f"Retrieved chunks: {len(chunks)}")
    print(f"Context characters: {len(context)}")
    print(f"Retrieval time: {retrieval_time:.2f} seconds")
    print(f"LLM request time: {llm_time:.2f} seconds")
    print(f"Total time: {total_time:.2f} seconds")
    print(f"Prompt tokens: {prompt_eval_count}")
    print(f"Generated tokens: {eval_count}")
    print(f"Generation speed: {generation_speed:.2f} tokens/sec")
    print("===================================\n")

    return result["message"]["content"]


if __name__ == "__main__":

    while True:

        question = input(
            "\nAsk your CBAM assistant (type 'exit' to quit): "
        )

        if question.lower() == "exit":
            break

        answer = ask_question(question)

        print("\nAssistant:")
        print(answer)
