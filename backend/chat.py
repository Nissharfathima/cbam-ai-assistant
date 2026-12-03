
import requests
import time

from backend.retrieve import retrieve_chunks


OLLAMA_CHAT_URL = "http://localhost:11434/api/chat"

CHAT_MODEL = "llama3.2:3b"


def ask_question(question, history=None):

    history = history or []

    total_start = time.perf_counter()

  
    # ----------------------------------
    # 1. Prepare conversation history
    # ----------------------------------
    valid_history = []

    # Use only the most recent 6 messages
    for message in history[-6:]:

        role = message.get("role")
        content = message.get("content", "")

        if (
            role in ["user", "assistant"]
            and isinstance(content, str)
            and content.strip()
        ):
            # Drop the citation list the app appends to answers;
            # the model only needs the answer text itself
            content = content.split("\n\nSources:\n")[0]

            valid_history.append({
                "role": role,
                # Keep the beginning of long messages, not the end
                "content": content[:1200]
            })

    # ----------------------------------
    # 2. Build retrieval query
    # ----------------------------------
    # ----------------------------------
    retrieval_query = question

    previous_user_questions = [
        message["content"]
        for message in valid_history
        if message["role"] == "user"
    ]

    if previous_user_questions:
        previous_question = previous_user_questions[-1].lower()
        current_question = question.lower()

        # Follow-up about the scope of covered goods
        if (
            "covered" in previous_question
            or "products" in previous_question
            or "goods" in previous_question
        ) and (
            "8-digit" in current_question
            or "digit rule" in current_question
            or "these goods" in current_question
        ):
            retrieval_query = (
                "CBAM scope of goods covered under Annex I. "
                "CN code rule: where Annex I lists fewer than "
                "8 digits, all CN codes starting with those "
                "digits are covered."
            )

        else:
            retrieval_query = (
                previous_user_questions[-1]
                + "\n"
                + question
            )


    # ----------------------------------
    # 3. Retrieve relevant document chunks
    # ----------------------------------

    retrieval_start = time.perf_counter()

    print(f"\nRetrieval query: {retrieval_query}")

    chunks = retrieve_chunks(retrieval_query, top_k=3)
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
You are a CBAM compliance assistant. Answer the user's question using
only the document context provided.

Guidelines:
- Start with a direct answer, then give supporting details.
- When the context contains a list (sectors, goods, dates, steps),
  include every item in it.
- In CBAM, covered products and goods are grouped into sectors, so a
  question about covered products is answered with the covered sectors.
- Keep what is covered separate from what is excluded.
- Earlier messages only help you understand follow-up questions.
  Facts must come from the document context.
- If the context does not contain the answer, say so in one sentence.
- Do not add citations. The application adds them.
"""
    
    user_prompt = f"""Document context:
{context}

Question: {question}"""


    messages = [
        {
            "role": "system",
            "content": system_prompt
        }
    ]

    # Add previous conversation history if available
    messages.extend(valid_history)

    messages.append({
        "role": "user",
        "content": user_prompt
    })
    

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
                "num_predict": 600,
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

        history = []

        while True:

            question = input(
                "\nAsk your CBAM assistant (type 'exit' to quit): "
            )

            if question.lower() == "exit":
                break

            answer = ask_question(question, history)

            print("\nAssistant:")
            print(answer)

            # Store the conversation for the next question
            history.append({
                "role": "user",
                "content": question
            })

            history.append({
                "role": "assistant",
                "content": answer
            })
