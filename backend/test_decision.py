
from decision_engine import make_decision


tests = [
    (
        "Age restriction",
        {
            "intent": "safety",
            "activity_id": "bungee",
            "age": 14
        },
        "rejected"
    ),
    (
        "Weight restriction",
        {
            "intent": "safety",
            "activity_id": "bungee",
            "weight": 120
        },
        "rejected"
    ),
    (
        "Group pricing",
        {
            "intent": "price",
            "activity_id": "rafting",
            "group_size": 9
        },
        "quoted"
    ),
    (
        "Group availability",
        {
            "intent": "availability",
            "activity_id": "rafting",
            "group_size": 9
        },
        "sample_available"
    ),
    (
        "Excess capacity",
        {
            "intent": "booking",
            "activity_id": "rafting",
            "group_size": 15
        },
        "unavailable"
    ),
    (
        "Medical question",
        {
            "intent": "safety",
            "activity_id": "bungee",
            "medical_question": True
        },
        "human_review"
    ),
    (
        "Gemini failure",
        {
            "intent": "unknown",
            "requires_human": True
        },
        "human_review"
    )
]

passed = 0

for name, data, expected in tests:

    decision = make_decision(data)

    print("\n" + "=" * 50)
    print("TEST:", name)
    print("EXPECTED:", expected)
    print("ACTUAL:", decision["status"])
    print("REPLY:", decision["reply"])

    if decision["status"] == expected:
        print("RESULT: PASS")
        passed += 1
    else:
        print("RESULT: FAIL")

print("\n" + "=" * 50)
print(f"TOTAL: {passed}/{len(tests)} TESTS PASSED")
