from uuid import uuid4

from memory_engine import (
    initialize_database,
    save_conversation,
    get_conversation_history
)

initialize_database()

session_id = str(uuid4())

save_conversation(
    session_id=session_id,
    customer_message="We are 6 people interested in rafting.",
    assistant_reply="The total demo price is ₹4,800.",
    decision_status="quoted"
)

history = get_conversation_history(session_id)

print("\nCustomer conversation history:\n")

for message in history:

    print(
        message["role"],
        ":",
        message["text"]
    )

assert len(history) == 2

assert history[0]["role"] == "user"

assert history[1]["role"] == "assistant"

assert get_conversation_history(str(uuid4())) == []

print("\nAll memory tests passed!")