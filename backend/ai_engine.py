from intent_engine import extract_intent
from decision_engine import make_decision


def generate_reply(message, history=None):

    # Step 1: Understand the customer's request

    intent_data = extract_intent(
        message,
        history
    )

    # Step 2: Enforce operator business rules

    decision = make_decision(intent_data)

    # Step 3: Return the validated response

    return decision["reply"]