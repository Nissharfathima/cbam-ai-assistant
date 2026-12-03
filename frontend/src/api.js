const API_URL = "http://localhost:8000";

// POST /chat  { question, history } -> { answer }
// history: [{ role: "user" | "assistant", content: "..." }, ...]
export async function sendQuestion(question, history, signal) {
  const response = await fetch(`${API_URL}/chat`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      question: question,
      history: history,
    }),
    signal, // lets the Stop button cancel the request
  });

  if (!response.ok) {
    throw new Error("Failed to get answer from assistant");
  }

  const data = await response.json();

  return data.answer;
}

// GET /  -> health check (used for the online/offline indicator)
export async function checkHealth() {
  const response = await fetch(`${API_URL}/`);

  if (!response.ok) {
    throw new Error("API unavailable");
  }

  return response.json();
}
