
import logging
import os
import secrets

import httpx

from urllib.parse import urlsplit
from uuid import UUID

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Literal

from ai_engine import generate_reply
from operator_data import OPERATOR_DATA
from session_access import public_demo, client_address, issue_session, limit_requests, require_session

from memory_engine import (
    get_all_enquiries,
    get_dashboard_summary,
    resolve_enquiry,
    initialize_database,
    get_conversation_history,
    get_case_status,
    request_callback,
    has_session_contact,
    save_session_contact,
)

initialize_database()

app = FastAPI(
    title="AdventureOS API",
    version="2.0.0"
)

local_origins = ["http://localhost:5173", "http://127.0.0.1:5173"]
demo_origins = [
    origin.strip()
    for origin in os.getenv("AIRA_ALLOWED_ORIGINS", "").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=local_origins + demo_origins,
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

    session_id: UUID | None = None

    history: list[ChatMessage] = Field(
        default_factory=list,
        max_length=12
    )


@app.get("/")
def home():

    return {
        "project": "AdventureOS",
        "assistant": "AIRA",
        "version": "2.0",
        "status": "running"
    }


@app.get("/health")
def health():

    return {"status": "healthy"}


@app.get("/activities")
def activities():

    return OPERATOR_DATA


class SessionRequest(BaseModel):
    legacy_session_id: UUID | None = None


@app.post("/session")
def open_session(
    payload: SessionRequest, request: Request, response: Response,
    x_demo_key: str | None = Header(default=None),
):
    response.headers["Cache-Control"] = "no-store"
    return issue_session(request, x_demo_key, payload.legacy_session_id)


@app.post("/session/reset")
def reset_session(request: Request, response: Response, owner: UUID = Depends(require_session)):
    response.headers["Cache-Control"] = "no-store"
    return issue_session(request, None, None, previous_session=owner)


@app.get("/history/{session_id}")
def history(session_id: UUID, response: Response, owner: UUID = Depends(require_session)):
    if owner != session_id:
        raise HTTPException(404, "Session not found.")
    limit_requests("history", str(owner), 30)
    response.headers["Cache-Control"] = "no-store"
    return {"messages": get_conversation_history(str(owner)), "has_contact": has_session_contact(str(owner))}


@app.get("/cases/{reference}")
def case_status(reference: str, response: Response, owner: UUID = Depends(require_session)):
    limit_requests("case-status", str(owner), 30)
    case = get_case_status(str(owner), reference.strip().upper())
    if case is None:
        raise HTTPException(404, "No case with that reference in this session.")
    response.headers["Cache-Control"] = "no-store"
    return case


@app.post("/chat")
def chat(payload: ChatRequest, request: Request, owner: UUID = Depends(require_session)):
    if payload.session_id and payload.session_id != owner:
        raise HTTPException(404, "Session not found.")
    limit_requests("chat", str(owner), 20)
    limit_requests("chat-ip", client_address(request), 50)

    if not payload.message.strip():

        raise HTTPException(
            status_code=400,
            detail="Empty message"
        )

    try:

        reply = generate_reply(
            message=payload.message,
            history=[
                item.model_dump()
                for item in payload.history
            ],
            session_id=str(owner)
        )

        return {
            "reply": reply,
            "status": "success"
        }

    except Exception:

        logging.exception("Chat failed")

        raise HTTPException(
            status_code=502,
            detail="AIRA is temporarily unavailable."
        )


class CallbackRequest(BaseModel):
    customer_name: str | None = Field(default=None, min_length=1, max_length=80)
    phone: str = Field(pattern=r"^\+[1-9][0-9]{7,14}$", max_length=16)


class SessionContact(CallbackRequest):
    customer_name: str = Field(min_length=1, max_length=80)


@app.put("/session/contact")
def set_session_contact(payload: SessionContact, owner: UUID = Depends(require_session)):
    limit_requests("contact", str(owner), 12)
    name = payload.customer_name.strip()
    if not name:
        raise HTTPException(422, "Enter your name.")
    save_session_contact(str(owner), name, payload.phone)
    return {"saved": True}


@app.post("/cases/{reference}/callback")
def case_callback(reference: str, payload: CallbackRequest, owner: UUID = Depends(require_session)):
    limit_requests("callback", str(owner), 12)
    if not request_callback(reference.upper(), str(owner), payload.phone, (payload.customer_name or "").strip() or None):
        raise HTTPException(404, "Open case not found in this session.")
    return {"status": "requested"}


def verify_operator(key):

    expected = os.getenv("OPERATOR_DEMO_KEY")

    if not expected or not secrets.compare_digest(
        (key or "").encode(),
        expected.encode()
    ):

        raise HTTPException(
            status_code=401,
            detail="Operator access required"
        )


def dashboard_scope(request: Request, x_operator_key: str | None = Header(default=None),
                    x_aira_session: str | None = Header(default=None)):
    if x_operator_key or not public_demo():
        verify_operator(x_operator_key)
        return None
    return str(require_session(request, x_aira_session))


@app.get("/operator/enquiries")
def operator_enquiries(
    request: Request, response: Response,
    scope: str | None = Depends(dashboard_scope)
):

    limit_requests("operator", client_address(request), 80)
    response.headers["Cache-Control"] = "no-store"

    return {
        "enquiries": get_all_enquiries(scope)
    }


@app.get("/operator/summary")
def operator_summary(
    request: Request, response: Response,
    scope: str | None = Depends(dashboard_scope)
):

    limit_requests("operator", client_address(request), 80)
    response.headers["Cache-Control"] = "no-store"

    return get_dashboard_summary(scope)



class EnquiryResolution(BaseModel):
    note: str = Field(min_length=1, max_length=1000)


@app.post("/operator/enquiries/{enquiry_id}/resolve")
def operator_resolve_enquiry(
    enquiry_id: int,
    resolution: EnquiryResolution,
    request: Request,
    scope: str | None = Depends(dashboard_scope),
):
    limit_requests("operator", client_address(request), 80)
    note = resolution.note.strip()
    if not note:
        raise HTTPException(400, "Enter a resolution note.")
    if not resolve_enquiry(enquiry_id, note, scope):
        raise HTTPException(409, "This enquiry is no longer open for review.")
    return {"status": "resolved"}


@app.get("/voice/token")
def voice_token(
    request: Request,
    client_response: Response,
    transport: Literal["webrtc", "websocket"] = "webrtc",
    owner: UUID = Depends(require_session),
):
    limit_requests("voice", str(owner), 6)
    limit_requests("voice-ip", client_address(request), 30)
    api_key = os.getenv("ELEVENLABS_API_KEY", "").strip()
    agent_id = os.getenv("ELEVENLABS_AGENT_ID", "").strip()
    if not api_key or not agent_id:
        raise HTTPException(503, "ElevenLabs is not configured.")
    if not api_key.startswith("sk_"):
        logging.error("ELEVENLABS_API_KEY must contain the ElevenLabs secret, not its key ID")
        raise HTTPException(503, "AIRA voice credentials need to be updated.")

    endpoint = "get-signed-url" if transport == "websocket" else "token"
    field = "signed_url" if transport == "websocket" else "token"
    try:
        upstream = httpx.get(
            f"https://api.elevenlabs.io/v1/convai/conversation/{endpoint}",
            params={"agent_id": agent_id},
            headers={"xi-api-key": api_key},
            timeout=15,
        )
        upstream.raise_for_status()
        credential = upstream.json()[field]
        if not isinstance(credential, str) or not credential:
            raise ValueError("Missing voice credential")
        if transport == "websocket":
            url = urlsplit(credential)
            if url.scheme != "wss" or url.netloc != "api.elevenlabs.io" or not url.query:
                raise ValueError("Invalid signed connection URL")
    except httpx.HTTPStatusError as error:
        status = error.response.status_code
        missing_scope = status in (401, 403) and "convai_write" in error.response.text
        logging.warning("ElevenLabs token rejected: status=%d missing_convai_write=%s", status, missing_scope)
        raise HTTPException(502, "Unable to connect to AIRA voice.") from None
    except (httpx.RequestError, ValueError, TypeError, KeyError) as error:
        logging.warning("ElevenLabs token request failed: %s", type(error).__name__)
        raise HTTPException(502, "Unable to connect to AIRA voice.") from None

    client_response.headers["Cache-Control"] = "no-store"
    return {field: credential}
