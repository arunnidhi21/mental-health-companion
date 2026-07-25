"""
main.py
-------
FastAPI backend for the Mental Health Support Companion.

Wraps the existing chatbot_engine.ChatSession in REST endpoints so a
React (or any) frontend can talk to it over HTTP. None of the safety
logic changes — this file is purely a transport layer on top of
crisis_detector.py / mood_tracker.py / chatbot_engine.py.

Run with:
    uvicorn main:app --reload --port 8000

Endpoints:
    POST /session          -> create a new chat session, returns session_id
    POST /chat              -> send a message, get reply + risk/mood metadata
    GET  /mood/{session_id}  -> full mood history for the dashboard chart
    GET  /health             -> liveness check
"""

import uuid
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from chatbot_engine import ChatSession

app = FastAPI(title="Mental Health Support Companion API")

# Allow the React dev server (and any deployed frontend origin) to call this
# API. Tighten allow_origins to your actual frontend URL before production
# deploy.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory session store: session_id -> ChatSession.
# Fine for a portfolio demo; swap for Redis/DB if you need sessions to
# survive a server restart or run across multiple backend instances.
SESSIONS: dict[str, ChatSession] = {}


class ChatRequest(BaseModel):
    session_id: str
    message: str


class ChatReply(BaseModel):
    reply: str
    risk_level: Literal["none", "low", "moderate", "high"]
    matched_terms: list[str]
    mood_score: float
    mood_trend: str
    turn: int


class SessionResponse(BaseModel):
    session_id: str


class MoodEntryOut(BaseModel):
    turn: int
    score: float
    text: str


def _get_session(session_id: str) -> ChatSession:
    session = SESSIONS.get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Unknown session_id. Call POST /session first.")
    return session


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/session", response_model=SessionResponse)
def create_session():
    session_id = str(uuid.uuid4())
    SESSIONS[session_id] = ChatSession()
    return SessionResponse(session_id=session_id)


@app.post("/chat", response_model=ChatReply)
def chat(req: ChatRequest):
    session = _get_session(req.session_id)
    if not req.message.strip():
        raise HTTPException(status_code=400, detail="message must not be empty")
    result = session.send(req.message)
    return ChatReply(**result)


@app.get("/mood/{session_id}", response_model=list[MoodEntryOut])
def mood_history(session_id: str):
    session = _get_session(session_id)
    return [
        MoodEntryOut(turn=i + 1, score=entry.score, text=entry.text)
        for i, entry in enumerate(session.mood.history)
    ]
