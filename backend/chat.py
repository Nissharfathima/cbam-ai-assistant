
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

    chunks = retrieve_chunks(question, top_k=1)
    print("\n========== RETRIEVED CHUNKS ==========")

    for i, chunk in enumerate(chunks, 1):
        print(f"\nChunk {i}")
        print(f"Source: {chunk['source']}")
        print(f"Page: {chunk['page']}")
        print(f"Content:\n{chunk['text']}")
        print("-----------------------------------")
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

You are a document-based CBAM assistant.

Answer only using the provided document context.

Rules:
1. Do not use outside knowledge.
2. Do not invent or expand abbreviations.
3. Preserve regulatory names and references exactly.
4. Do not invent missing facts or complete partial tables.
5. Do not assign a CN code to a sector unless the
   context explicitly shows that association.
6. If the context contains only part of a table,
   clearly state that the retrieved context is partial.
7. Keep included goods and excluded goods separate.
8. If the answer is not fully supported by context,
   explain what information is missing.
9. Do not generate citations. The application adds them.

For CBAM scope questions:
- List the sectors explicitly stated in the context.
- Explain how goods are identified if that information
  is present.
- Include Annex references and CN code rules only
  when explicitly stated in the context.
- Do not infer sector-to-code mappings.
"""

    user_prompt = f"""
Document context:
{context}

Question:
{question}
Answer the user's question using the context above.
If the context does not contain the answer, say so.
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
    print("\n========== FINAL USER PROMPT ==========")
    print(user_prompt)
    print("=====================================")

    response = requests.post(
        OLLAMA_CHAT_URL,
        json={
            "model": CHAT_MODEL,
            "messages": messages,
            "stream": False,
            "keep_alive": "10m",
            "options": {
                "num_predict": 250,
                 "temperature": 0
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

    # ----------------------------------
    # 6. Prepare answer and citations
    # ----------------------------------
    answer = result["message"]["content"]

    # Collect unique source references
    sources = set()

    for chunk in chunks:
        sources.add((chunk["source"], chunk["page"]))

    # Format citations
    citation_text = "\n\nSources:\n"

    for source, page in sorted(sources):
        citation_text += f"- {source}, Page {page}\n"

    return answer + citation_text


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
