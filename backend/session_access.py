import hashlib
import hmac
import os
import secrets
import threading
import time
from collections import Counter
from uuid import UUID, uuid4

from fastapi import Header, HTTPException, Request

from memory_engine import get_connection

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
_lock = threading.Lock()
_counts = Counter()
_window = 0


def limit_requests(scope, identity, limit):
    """Apply a per-minute limit for this single-worker demo."""
    global _window
    minute = int(time.monotonic() // 60)
    with _lock:
        if minute != _window:
            _counts.clear()
            _window = minute
        key = (scope, identity)
        if _counts[key] >= limit:
            raise HTTPException(429, "Too many requests. Try again shortly.",
                                headers={"Retry-After": "60"})
        _counts[key] += 1


def client_address(request):
    return request.client.host if request.client else "unknown"


def public_demo():
    return os.getenv("AIRA_PUBLIC_DEMO", "").strip().lower() == "true"


def access_key(request):
    key = os.getenv("AIRA_DEMO_ACCESS_KEY", "").strip()
    if not key and not public_demo() and request.url.hostname not in LOCAL_HOSTS:
        raise HTTPException(503, "This preview requires a configured demo access key.")
    return key


def issue_session(request, demo_key, legacy_session_id, *, previous_session=None):
    key = access_key(request)
    limit_requests("session", client_address(request), 20)
    if (previous_session is None and not public_demo() and key
            and not secrets.compare_digest(key.encode(), (demo_key or "").encode())):
        raise HTTPException(401, "Enter a valid demo access key.")

    # Only the localhost demo can claim its previous browser-generated UUID.
    restore_local = (legacy_session_id and not public_demo() and not key
                     and request.url.hostname in LOCAL_HOSTS)
    session_id = str(legacy_session_id if restore_local else uuid4())
    token = secrets.token_urlsafe(32)
    connection = get_connection()
    try:
        inserted = connection.execute("""
            INSERT INTO session_access (session_id, token_hash)
            VALUES (?, ?)
            ON CONFLICT(session_id) DO NOTHING
        """, (session_id, _hash(token, key)))
        if not inserted.rowcount:
            raise HTTPException(409, "This session already has an access credential.")
        if previous_session is not None:
            connection.execute("""
                INSERT INTO session_contacts (session_id, customer_name, phone)
                SELECT ?, customer_name, phone FROM session_contacts WHERE session_id = ?
            """, (session_id, str(previous_session)))
        connection.commit()
    finally:
        connection.close()
    return {"id": session_id, "token": token}


def require_session(request: Request, x_aira_session: str | None = Header(default=None)):
    key = access_key(request)
    if not x_aira_session or len(x_aira_session) != 43:
        raise HTTPException(401, "AIRA session required.")

    connection = get_connection()
    try:
        row = connection.execute("""
            SELECT session_id FROM session_access WHERE token_hash = ?
        """, (_hash(x_aira_session, key),)).fetchone()
    finally:
        connection.close()
    if not row:
        raise HTTPException(401, "AIRA session required.")
    return UUID(row["session_id"])


def _hash(token, key):
    if key:
        return hmac.new(key.encode(), token.encode(), hashlib.sha256).hexdigest()
    return hashlib.sha256(token.encode()).hexdigest()
