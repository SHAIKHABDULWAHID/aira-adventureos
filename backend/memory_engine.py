import json
import os
import sqlite3

import psycopg
from psycopg.rows import dict_row

import secrets

from pathlib import Path

from decision_engine import case_reply
from datetime import datetime, timezone


# Database location

DB_PATH = Path(__file__).resolve().parent / "adventureos.db"


class PostgresConnection(psycopg.Connection):
    def execute(self, query, params=None):
        # The shared queries use SQLite's positional parameter markers.
        return super().execute(query.replace("?", "%s"), params)


def get_connection():
    database_url = os.getenv("DATABASE_URL")
    if database_url:
        return PostgresConnection.connect(database_url, row_factory=dict_row, connect_timeout=10)

    connection = sqlite3.connect(
        DB_PATH,
        timeout=10
    )

    connection.row_factory = sqlite3.Row

    return connection


# Create the database table

def initialize_database():

    connection = get_connection()

    try:

        id_type = "SERIAL PRIMARY KEY" if isinstance(connection, PostgresConnection) else "INTEGER PRIMARY KEY AUTOINCREMENT"
        connection.execute(f"""
            CREATE TABLE IF NOT EXISTS conversations (
                id {id_type},
                session_id TEXT NOT NULL,
                customer_message TEXT NOT NULL,
                assistant_reply TEXT NOT NULL,
                decision_status TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_session
            ON conversations(session_id, id)
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS enquiry_details (
                conversation_id INTEGER PRIMARY KEY REFERENCES conversations(id),
                intent TEXT NOT NULL,
                language TEXT NOT NULL,
                activity TEXT,
                group_size INTEGER,
                preferred_date TEXT,
                preferred_time TEXT,
                crowd_preferences TEXT
            )
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS enquiry_resolutions (
                conversation_id INTEGER PRIMARY KEY REFERENCES conversations(id),
                note TEXT NOT NULL,
                resolved_at TEXT NOT NULL
            )
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS session_access (
                session_id TEXT PRIMARY KEY,
                token_hash TEXT NOT NULL UNIQUE
            )
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS enquiry_cases (
                reference TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                intent TEXT NOT NULL,
                booking_reference TEXT,
                preferred_date TEXT,
                preferred_time TEXT,
                first_turn_id INTEGER UNIQUE REFERENCES conversations(id),
                latest_turn_id INTEGER UNIQUE REFERENCES conversations(id)
            )
        """)
        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_cases_session ON enquiry_cases(session_id, intent)
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS case_turns (
                conversation_id INTEGER PRIMARY KEY REFERENCES conversations(id),
                case_reference TEXT NOT NULL REFERENCES enquiry_cases(reference)
            )
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS case_callbacks (
                reference TEXT PRIMARY KEY REFERENCES enquiry_cases(reference),
                phone TEXT NOT NULL
            )
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS session_contacts (
                session_id TEXT PRIMARY KEY, customer_name TEXT NOT NULL, phone TEXT NOT NULL
            )
        """)
        if isinstance(connection, PostgresConnection):
            connection.execute("ALTER TABLE case_callbacks ADD COLUMN IF NOT EXISTS customer_name TEXT")
            connection.execute("ALTER TABLE enquiry_details ADD COLUMN IF NOT EXISTS crowd_preferences TEXT")
        else:
            if "customer_name" not in {row["name"] for row in connection.execute("PRAGMA table_info(case_callbacks)")}:
                connection.execute("ALTER TABLE case_callbacks ADD COLUMN customer_name TEXT")
            if "crowd_preferences" not in {row["name"] for row in connection.execute("PRAGMA table_info(enquiry_details)")}:
                connection.execute("ALTER TABLE enquiry_details ADD COLUMN crowd_preferences TEXT")
        connection.commit()

    finally:

        connection.close()


# Save a completed conversation turn

def save_conversation(
    session_id,
    customer_message,
    assistant_reply,
    decision_status,
    details=None
):

    connection = get_connection()

    try:

        case = None
        if decision_status == "human_review" and details and details["intent"] in ("cancellation", "rescheduling"):
            if isinstance(connection, PostgresConnection):
                connection.execute("SELECT pg_advisory_xact_lock(hashtext(?))", (str(session_id),))
            else:
                connection.execute("BEGIN IMMEDIATE")
            case = _open_or_update_case(connection, session_id, details)
            assistant_reply = case_reply(case, details["language"])

        elif decision_status == "human_review" and details:
            reference = "AR-" + secrets.token_hex(6).upper()
            connection.execute("INSERT INTO enquiry_cases(reference, session_id, intent) VALUES (?, ?, ?)",
                               (reference, session_id, details["intent"]))
            case = {"reference": reference}
            assistant_reply += "\n\n" + reference

        turn = connection.execute("""
            INSERT INTO conversations (
                session_id,
                customer_message,
                assistant_reply,
                decision_status,
                created_at
            )
            VALUES (?, ?, ?, ?, ?) RETURNING id
        """, (
            session_id,
            customer_message,
            assistant_reply,
            decision_status,
            datetime.now(timezone.utc).isoformat()
        ))

        turn_id = turn.fetchone()["id"]
        if details:
            connection.execute("""
                INSERT INTO enquiry_details (conversation_id, intent, language, activity, group_size,
                                             preferred_date, preferred_time, crowd_preferences)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                turn_id, details["intent"], details["language"],
                details.get("activity_id"), details.get("group_size"),
                details.get("preferred_date"), details.get("preferred_time"),
                json.dumps({"avoid_crowds": details.get("avoid_crowds"),
                            "excluded_weekdays": details.get("excluded_weekdays", []),
                            "earliest": details.get("earliest", False),
                            "directory_activities": details.get("directory_activities", []),
                            "operator_id": details.get("operator_id")}),
            ))
        if case:
            connection.execute("""
                INSERT INTO case_callbacks(reference, customer_name, phone)
                SELECT ?, customer_name, phone FROM session_contacts WHERE session_id = ?
                ON CONFLICT(reference) DO NOTHING
            """, (case["reference"], session_id))
            connection.execute("INSERT INTO case_turns VALUES (?, ?)", (turn_id, case["reference"]))
            connection.execute("""
                UPDATE enquiry_cases
                SET first_turn_id = COALESCE(first_turn_id, ?), latest_turn_id = ?
                WHERE reference = ?
            """, (turn_id, turn_id, case["reference"]))
        connection.commit()
        return assistant_reply

    finally:

        connection.close()


def _open_or_update_case(connection, session_id, details):
    booking = (details.get("booking_reference") or "").strip().upper() or None
    preferred_date = details.get("preferred_date")
    preferred_time = details.get("preferred_time")
    intent = details["intent"]
    candidates = connection.execute("""
        SELECT e.* FROM enquiry_cases e
        LEFT JOIN enquiry_resolutions r ON r.conversation_id = e.first_turn_id
        WHERE e.session_id = ? AND e.intent = ? AND r.conversation_id IS NULL
        ORDER BY e.latest_turn_id DESC
    """, (session_id, intent)).fetchall()
    exact = next((row for row in candidates if booking and row["booking_reference"] == booking), None)
    incomplete = [row for row in candidates if not row["booking_reference"]]
    case = exact or (candidates[0] if not booking and len(candidates) == 1 else None)
    if not case and booking and len(incomplete) == 1:
        case = incomplete[0]

    if case:
        reference = case["reference"]
        connection.execute("""
            UPDATE enquiry_cases
            SET booking_reference = COALESCE(?, booking_reference),
                preferred_date = COALESCE(?, preferred_date),
                preferred_time = COALESCE(?, preferred_time)
            WHERE reference = ?
        """, (booking, preferred_date, preferred_time, reference))
    else:
        reference = "AR-" + secrets.token_hex(6).upper()
        connection.execute("""
            INSERT INTO enquiry_cases (reference, session_id, intent, booking_reference,
                                       preferred_date, preferred_time)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (reference, session_id, intent, booking, preferred_date, preferred_time))

    return dict(connection.execute(
        "SELECT * FROM enquiry_cases WHERE reference = ?", (reference,),
    ).fetchone())


def get_case_status(session_id, reference):
    connection = get_connection()
    try:
        row = connection.execute("""
            SELECT e.reference, e.intent, e.booking_reference, e.preferred_date, e.preferred_time,
                CASE WHEN r.resolved_at IS NULL THEN 'pending' ELSE 'resolved' END AS status,
                r.resolved_at
            FROM enquiry_cases e
            LEFT JOIN enquiry_resolutions r ON r.conversation_id = e.first_turn_id
            WHERE e.session_id = ? AND e.reference = ?
        """, (session_id, reference)).fetchone()
        return dict(row) if row else None
    finally:
        connection.close()


# Retrieve previous customer conversations

def get_conversation_history(session_id, limit=6, *, include_details=False):

    connection = get_connection()

    try:

        rows = connection.execute("""
            SELECT c.customer_message, c.assistant_reply, d.intent, d.language,
                   d.activity AS activity_id, d.group_size, d.preferred_date, d.preferred_time,
                   d.crowd_preferences
            FROM conversations c
            LEFT JOIN enquiry_details d ON d.conversation_id = c.id
            WHERE c.session_id = ?
            ORDER BY c.id DESC
            LIMIT ?
        """, (
            session_id,
            limit
        )).fetchall()

        history = []

        for row in reversed(rows):

            history.append({
                "role": "user",
                "text": row["customer_message"]
            })
            if include_details and row["intent"]:
                history[-1]["details"] = {
                    key: row[key] for key in ("intent", "language", "activity_id", "group_size",
                                              "preferred_date", "preferred_time")
                }
                if row["crowd_preferences"]:
                    history[-1]["details"].update(json.loads(row["crowd_preferences"]))

            history.append({
                "role": "assistant",
                "text": row["assistant_reply"]
            })

        return history

    finally:

        connection.close()
def has_session_contact(owner):
    connection = get_connection()
    try:
        return connection.execute("SELECT 1 FROM session_contacts WHERE session_id = ?", (owner,)).fetchone() is not None
    finally:
        connection.close()


def save_session_contact(owner, name, phone):
    connection = get_connection()
    try:
        connection.execute("""
            INSERT INTO session_contacts(session_id, customer_name, phone) VALUES (?, ?, ?)
            ON CONFLICT(session_id) DO UPDATE SET customer_name = excluded.customer_name, phone = excluded.phone
        """, (owner, name, phone))
        connection.commit()
    finally:
        connection.close()


def request_callback(reference, owner, phone, customer_name=None):
    connection = get_connection()
    try:
        result = connection.execute("""
            INSERT INTO case_callbacks(reference, phone, customer_name)
            SELECT reference, ?, ? FROM enquiry_cases e
            WHERE reference = ? AND session_id = ?
              AND NOT EXISTS (SELECT 1 FROM enquiry_resolutions r WHERE r.conversation_id = e.first_turn_id)
            ON CONFLICT(reference) DO UPDATE SET phone = excluded.phone, customer_name = excluded.customer_name
        """, (phone, customer_name, reference, owner))
        connection.commit()
        return result.rowcount == 1
    finally:
        connection.close()


def get_all_enquiries(session_id=None):

    connection = get_connection()

    try:

        rows = connection.execute("""
            SELECT
                COALESCE(e.first_turn_id, c.id) AS id, c.session_id, c.customer_message,
                c.assistant_reply, c.decision_status, c.created_at,
                e.reference AS case_reference, e.booking_reference, cb.phone AS callback_phone, cb.customer_name,
                d.intent, d.language, d.activity, d.group_size,
                COALESCE(e.preferred_date, d.preferred_date) AS preferred_date,
                COALESCE(e.preferred_time, d.preferred_time) AS preferred_time,
                r.note AS resolution_note, r.resolved_at
            FROM conversations AS c
            LEFT JOIN enquiry_details AS d ON d.conversation_id = c.id
            LEFT JOIN case_turns AS t ON t.conversation_id = c.id
            LEFT JOIN enquiry_cases AS e ON e.reference = t.case_reference
            LEFT JOIN case_callbacks AS cb ON cb.reference = e.reference
            LEFT JOIN enquiry_resolutions AS r ON r.conversation_id = COALESCE(e.first_turn_id, c.id)
            WHERE (e.reference IS NULL OR e.latest_turn_id = c.id)
                AND (CAST(? AS TEXT) IS NULL OR c.session_id = ?)
            ORDER BY c.id DESC
            LIMIT 200
        """, (session_id, session_id)).fetchall()

        enquiries = [dict(row) for row in rows]
        if session_id is not None:
            for enquiry in enquiries:
                enquiry.pop("resolution_note", None)
        return enquiries

    finally:

        connection.close()


def get_dashboard_summary(session_id=None):

    connection = get_connection()

    try:

        row = connection.execute("""
            SELECT

                COUNT(*) AS total_enquiries,

                COUNT(DISTINCT c.session_id)
                    AS total_customers,

                COUNT(
                    CASE WHEN decision_status = 'quoted'
                    THEN 1 END
                ) AS quotes,

                COUNT(
                    CASE WHEN decision_status = 'human_review' AND r.conversation_id IS NULL
                    THEN 1 END
                ) AS review_enquiries,

                COUNT(
                    CASE WHEN decision_status = 'rejected'
                    THEN 1 END
                ) AS rejected_requests

            FROM conversations AS c
            LEFT JOIN case_turns AS t ON t.conversation_id = c.id
            LEFT JOIN enquiry_cases AS e ON e.reference = t.case_reference
            LEFT JOIN enquiry_resolutions AS r ON r.conversation_id = COALESCE(e.first_turn_id, c.id)
            WHERE (e.reference IS NULL OR e.latest_turn_id = c.id)
                AND (CAST(? AS TEXT) IS NULL OR c.session_id = ?)
        """, (session_id, session_id)).fetchone()

        return dict(row)

    finally:

        connection.close()


def resolve_enquiry(conversation_id, note, session_id=None):
    connection = get_connection()
    try:
        result = connection.execute("""
            INSERT INTO enquiry_resolutions (conversation_id, note, resolved_at)
            SELECT id, ?, ? FROM conversations
            WHERE id = ? AND decision_status = 'human_review'
                AND (CAST(? AS TEXT) IS NULL OR session_id = ?)
                AND (NOT EXISTS (SELECT 1 FROM case_turns WHERE conversation_id = conversations.id)
                     OR EXISTS (SELECT 1 FROM enquiry_cases WHERE first_turn_id = conversations.id))
            ON CONFLICT(conversation_id) DO NOTHING
        """, (note, datetime.now(timezone.utc).isoformat(), conversation_id, session_id, session_id))
        connection.commit()
        return result.rowcount == 1
    finally:
        connection.close()
