
from validation_engine import (
    get_activity,
    validate_age,
    validate_weight,
    calculate_price,
    check_availability
)

from operator_data import OPERATOR_DATA


def make_decision(data):

    intent = data.get("intent", "unknown")
    activity_id = data.get("activity_id")
    group_size = data.get("group_size")
    age = data.get("age")
    weight = data.get("weight")
    language = data.get("language", "english")

    activity = get_activity(activity_id)

    # Select the customer's language

    def say(english, hindi, hinglish):
        if language == "hindi":
            return hindi
        if language == "hinglish":
            return hinglish
        return english

    def result(status, reply):
        return {
            "status": status,
            "reply": reply
        }

    # 1. Medical questions

    if data.get("medical_question"):

        return result(
            "human_review",
            say(
                "I cannot provide medical clearance. "
                "Please consult qualified medical and operator staff.",

                "मैं चिकित्सा संबंधी अनुमति नहीं दे सकती। "
                "कृपया योग्य चिकित्सक और ऑपरेटर से संपर्क करें।",

                "Main medical clearance nahi de sakti. "
                "Please qualified doctor aur operator se confirm karein."
            )
        )

    # 2. Age validation

    if activity and age is not None:

        check = validate_age(activity_id, age)

        if not check["allowed"]:

            minimum = activity["minimum_age"]

            return result(
                "rejected",
                say(
                    f"Sorry! The demo minimum age for "
                    f"{activity['name']} is {minimum} years.",

                    f"माफ कीजिए! इस डेमो गतिविधि की "
                    f"न्यूनतम आयु {minimum} वर्ष है।",

                    f"Sorry! {activity['name']} ke liye "
                    f"demo minimum age {minimum} years hai."
                )
            )

    # 3. Weight validation

    if activity and weight is not None:

        check = validate_weight(
            activity_id,
            weight
        )

        if check["allowed"] is False:

            return result(
                "rejected",
                say(
                    f"Sorry! Your weight does not meet "
                    f"the demo operator's requirements. "
                    f"{check['reason']}",

                    "माफ कीजिए! आपका वजन डेमो ऑपरेटर "
                    "की निर्धारित सीमा के अनुसार नहीं है। "
                    f"{check['reason']}",

                    "Sorry! Aapka weight demo operator "
                    "ki allowed range mein nahi hai. "
                    f"{check['reason']}"
                )
            )

        if check["allowed"] is None:

            return result(
                "human_review",
                "Weight requirements must be verified "
                "by the operator."
            )

    # 4. Cancellation enquiries

    if intent == "cancellation":

        return result(
            "human_review",
            say(
                "Please contact the operator to review "
                "your cancellation request. "
                "No booking has been cancelled.",

                "रद्द करने के अनुरोध के लिए ऑपरेटर से संपर्क करें। "
                "अभी कोई बुकिंग रद्द नहीं हुई है।",

                "Cancellation ke liye operator se confirm "
                "karein. Abhi booking cancel nahi hui hai."
            )
        )

    # 5. Unknown or uncertain requests

    if (
        data.get("requires_human")
        or intent in ("unknown", "human_support")
    ):

        return result(
            "human_review",
            say(
                "This enquiry requires operator confirmation. "
                "Please contact the adventure operator.",

                "इस जानकारी की पुष्टि ऑपरेटर से करनी होगी।",

                "Is enquiry ke liye operator confirmation "
                "zaroori hai."
            )
        )

    # 6. General activity enquiries

    if not activity:

        if intent == "general":

            names = "\n".join(
                f"- {item['name']}: ₹{item['price']}/person"
                for item in OPERATOR_DATA["activities"]
            )

            return result(
                "information",
                say(
                    "Welcome! Our fictional demo activities are:",
                    "हमारी डेमो गतिविधियाँ हैं:",
                    "Hamari demo adventure activities hain:"
                ) + "\n\n" + names
            )

        return result(
            "clarification",
            say(
                "Which activity interests you: rafting, "
                "bungee jumping or paragliding?",

                "आप कौन सी गतिविधि करना चाहते हैं?",

                "Aap rafting, bungee jumping ya "
                "paragliding mein interested hain?"
            )
        )

    # 7. Safety enquiries

    if intent == "safety":

        rules = (
            f"**{activity['name']} — Demo rules**\n\n"
            f"- Minimum age: {activity['minimum_age']} years"
        )

        if "minimum_weight" in activity:

            rules += (
                f"\n- Weight range: "
                f"{activity['minimum_weight']}–"
                f"{activity['maximum_weight']} kg"
            )

        return result(
            "human_review",
            rules + "\n\n" + say(
                "Meeting these limits does not guarantee "
                "eligibility. Every participant requires "
                "operator safety confirmation.",

                "हर प्रतिभागी की सुरक्षा पुष्टि "
                "ऑपरेटर द्वारा आवश्यक है।",

                "Har participant ki safety confirmation "
                "operator se zaroori hai."
            )
        )

    # 8. Pricing enquiries

    if intent == "price":

        if group_size is None:

            return result(
                "information",
                f"**{activity['name']}**\n\n"
                f"Demo price: ₹{activity['price']} per person.\n\n"
                + say(
                    "How many people are in your group?",
                    "आपके समूह में कितने लोग हैं?",
                    "Aapke group mein kitne log hain?"
                )
            )

        price = calculate_price(
            activity_id,
            group_size
        )

        if not price["success"]:
            return result(
                "clarification",
                "Please provide a valid group size."
            )

        return result(
            "quoted",
            f"**{activity['name']}**\n\n"
            f"- Group size: {group_size}\n"
            f"- Price per person: ₹{price['price_per_person']:,}\n"
            f"- Total demo price: ₹{price['total_price']:,}\n\n"
            + say(
                "Would you like to check sample slots?",
                "क्या आप डेमो स्लॉट देखना चाहते हैं?",
                "Kya aap demo slots check karna chahenge?"
            )
        )

    # 9. Availability and group booking enquiries

    if (
        intent in ("availability", "booking")
        or group_size is not None
    ):

        if group_size is None:

            return result(
                "clarification",
                say(
                    "How many people are in your group?",
                    "आपके समूह में कितने लोग हैं?",
                    "Aapke group mein kitne log hain?"
                )
            )

        availability = check_availability(
            activity_id,
            group_size
        )

        if not availability["success"]:

            return result(
                "clarification",
                "Please provide a valid group size."
            )

        slots = availability["available_slots"]

        if not slots:

            return result(
                "unavailable",
                say(
                    f"No sample slot can accommodate "
                    f"your group of {group_size} people.",

                    f"{group_size} लोगों के लिए कोई "
                    "उपयुक्त डेमो स्लॉट नहीं है।",

                    f"{group_size} logon ke liye koi "
                    "suitable demo slot available nahi hai."
                )
            )

        price = calculate_price(
            activity_id,
            group_size
        )

        slot_text = "\n".join(
            f"- {slot['time']}: "
            f"{slot['available_seats']} seats"
            for slot in slots
        )

        return result(
            "sample_available",
            f"**{activity['name']}**\n\n"
            f"Group size: {group_size}\n\n"
            f"**Suitable sample slots:**\n\n"
            f"{slot_text}\n\n"
            f"**Total demo price: "
            f"₹{price['total_price']:,}**\n\n"
            + say(
                "These are undated fictional slots. "
                "Your requested date, time and participant "
                "eligibility require operator confirmation. "
                "No booking has been confirmed.",

                "ये काल्पनिक डेमो स्लॉट हैं। वास्तविक तारीख, "
                "समय और सुरक्षा की पुष्टि आवश्यक है। "
                "बुकिंग अभी कन्फर्म नहीं है।",

                "Ye fictional demo slots hain. Actual date, "
                "time aur safety operator se confirm karni hogi. "
                "Booking abhi confirmed nahi hai."
            )
        )

    # 10. Default activity information

    return result(
        "information",
        f"**{activity['name']}**\n\n"
        f"- Demo price: ₹{activity['price']} per person\n"
        f"- Minimum age: {activity['minimum_age']} years\n\n"
        + say(
            "Would you like to check pricing or sample availability?",
            "क्या आप कीमत या डेमो स्लॉट देखना चाहते हैं?",
            "Aap price ya demo availability check karna chahenge?"
        )
    )
