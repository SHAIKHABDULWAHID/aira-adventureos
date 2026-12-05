from intent_engine import extract_intent
from decision_engine import make_decision

from memory_engine import (
    save_conversation,
    get_conversation_history
)


def generate_reply(message, history=None, session_id=None):

    if session_id:
        history = get_conversation_history(session_id, include_details=True)

    intent_data = extract_intent(
        message,
        history
    )

    decision = make_decision(intent_data)

    if session_id:

        return save_conversation(
            session_id=session_id,
            customer_message=message,
            assistant_reply=decision["reply"],
            decision_status=decision["status"],
            details=intent_data
        )

    return decision["reply"]