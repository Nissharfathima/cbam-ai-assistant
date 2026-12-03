
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Literal

from backend.chat import ask_question


app = FastAPI(
    title="CBAM AI Assistant",
    description="Local AI assistant for CBAM documents",
    version="1.0.0"
)


# Allow requests from your React development server
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)



class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    question: str
    history: list[ChatMessage] = Field(default_factory=list)


class ChatResponse(BaseModel):
    answer: str



@app.get("/")
def health_check():
    return {
        "status": "running",
        "message": "CBAM AI Assistant API is running"
    }



@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):

    question = request.question.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty"
        )

    try:
        # Convert Pydantic messages into dictionaries
        history = [
            message.model_dump()
            for message in request.history
        ]

        answer = ask_question(
            question,
            history=history
        )

        return ChatResponse(
            answer=answer
        )

    except Exception as error:
        print(f"Chat error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Unable to generate an answer. Please check Ollama and the vector database."
        )
