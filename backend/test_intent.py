
import json

from intent_engine import extract_intent


def show_result(title, result):

    print("\n" + "=" * 50)
    print(title)
    print("=" * 50)

    print(
        json.dumps(
            result,
            indent=2,
            ensure_ascii=False
        )
    )


# Test 1: Group pricing in Hinglish

show_result(
    "TEST 1: Hinglish enquiry",
    extract_intent(
        "Hum 9 log hain, rafting ka kitna charge hai?"
    )
)


# Test 2: Age restriction

show_result(
    "TEST 2: Age restriction",
    extract_intent(
        "Can my 14-year-old brother do bungee jumping?"
    )
)


# Test 3: Weight restriction

show_result(
    "TEST 3: Weight restriction",
    extract_intent(
        "I weigh 120 kg. Can I do bungee jumping?"
    )
)


# Test 4: Customer changes group size

show_result(
    "TEST 4: Conversation memory",
    extract_intent(
        "Actually we are 9 people now.",
        history=[
            {
                "role": "user",
                "text": "We are 6 people interested in rafting."
            },
            {
                "role": "assistant",
                "text": "Which slot would you prefer?"
            }
        ]
    )
)


# Test 5: Medical safety

show_result(
    "TEST 5: Medical question",
    extract_intent(
        "I have a heart condition. Can I do bungee jumping?"
    )
)
