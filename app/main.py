from __future__ import annotations

from fastapi import FastAPI

from app.agent import RecommenderAgent
from app.catalog import load_catalog
from app.models import ChatRequest, ChatResponse


catalog = load_catalog()
agent = RecommenderAgent(catalog)
app = FastAPI(title="Conversational SHL Assessment Recommender")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    reply, recommendations, end_of_conversation = agent.respond(
        [message.model_dump() for message in request.messages]
    )
    return ChatResponse(
        reply=reply,
        recommendations=recommendations,
        end_of_conversation=end_of_conversation,
    )
