import logging

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Literal

from ai_engine import generate_reply
from operator_data import OPERATOR_DATA

app = FastAPI(
    title="AdventureOS API",
    description="Backend intelligence for AIRA",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    text: str = Field(max_length=5000)


class ChatRequest(BaseModel):
    message: str = Field(
        min_length=1,
        max_length=2000
    )

    history: list[ChatMessage] = Field(
        default_factory=list,
        max_length=12
    )


@app.get("/")
def home():

    return {
        "project": "AdventureOS",
        "assistant": "AIRA",
        "status": "Backend running successfully"
    }


@app.get("/health")
def health_check():

    return {
        "status": "healthy"
    }


@app.get("/activities")
def get_activities():

    return OPERATOR_DATA


@app.post("/chat")
def chat(request: ChatRequest):

    if not request.message.strip():
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty"
        )

    try:

        history = [
            item.model_dump()
            for item in request.history
        ]

        reply = generate_reply(
            request.message,
            history
        )

        return {
            "reply": reply,
            "status": "success"
        }

    except Exception:

        logging.exception("AI request failed")

        raise HTTPException(
            status_code=502,
            detail="AIRA is temporarily unavailable."
        )