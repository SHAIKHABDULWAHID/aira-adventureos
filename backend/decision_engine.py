from operator_data import OPERATOR_DATA
from validation_engine import (
    calculate_price,
    check_availability,
    get_activity,
    validate_age,
    validate_weight,
)

HINDI_ACTIVITIES = {
    "rafting": "रिवर राफ्टिंग",
    "bungee": "बंजी जंपिंग",
    "paragliding": "पैराग्लाइडिंग",
}


def localized(language, english, hindi, hinglish):
    return {"hindi": hindi, "hinglish": hinglish}.get(language, english)


def case_reply(case, language):
    def say(english, hindi, hinglish):
        return localized(language, english, hindi, hinglish)

    if case["intent"] == "cancellation":
        opening = say("I’ve sent your cancellation request for operator review.",
                      "आपका रद्द करने का अनुरोध ऑपरेटर की समीक्षा के लिए भेज दिया है।",
                      "Cancellation request operator ki review ke liye bhej di hai.")
    else:
        opening = say("I’ve sent your rescheduling request for operator review.",
                      "आपका समय बदलने का अनुरोध ऑपरेटर की समीक्षा के लिए भेज दिया है।",
                      "Rescheduling request operator ki review ke liye bhej di hai.")

    reference = case["reference"]
    lines = [
        opening,
        say(f"**Case reference:** {reference}",
            f"**अनुरोध संख्या:** {reference}",
            f"**Request ka reference:** {reference}"),
    ]
    if case["booking_reference"]:
        booking = case["booking_reference"]
        lines.append(say(f"Booking reference: {booking}", f"बुकिंग नंबर: {booking}",
                         f"Booking reference: {booking}"))
    else:
        lines.append(say("Please share the booking reference when you have it.",
                         "बुकिंग नंबर मिलने पर कृपया साझा करें।",
                         "Booking reference mil jaaye to share karein."))

    if case["intent"] == "rescheduling":
        preferred_date, preferred_time = case["preferred_date"], case["preferred_time"]
        if preferred_date and preferred_time:
            lines.append(say(f"Requested slot: {preferred_date}, {preferred_time}",
                             f"माँगा गया स्लॉट: {preferred_date}, {preferred_time}",
                             f"Requested slot: {preferred_date}, {preferred_time}"))
        elif preferred_date:
            lines.append(say(f"What time on {preferred_date} would you prefer?",
                             f"{preferred_date} को आप कौन सा समय चाहेंगे?",
                             f"{preferred_date} ko kaunsa time chahiye?"))
        elif preferred_time:
            lines.append(say(f"Which date would you prefer for {preferred_time}?",
                             f"{preferred_time} के लिए आप कौन सी तारीख चाहेंगे?",
                             f"{preferred_time} ke liye kaunsi date chahiye?"))
        else:
            lines.append(say("Please share the preferred date and time.",
                             "कृपया अपनी पसंद की तारीख और समय बताएँ।",
                             "Preferred date aur time share karein."))
    return "\n\n".join(lines)


def make_decision(data):
    intent = data.get("intent", "unknown")
    activity_id = data.get("activity_id")
    group_size = data.get("group_size")
    age = data.get("age")
    weight = data.get("weight")
    language = data.get("language", "english")
    activity = get_activity(activity_id)

    def say(english, hindi, hinglish):
        return localized(language, english, hindi, hinglish)

    def result(status, reply):
        return {"status": status, "reply": reply}

    if data.get("medical_question"):
        return result("human_review", say(
            "I cannot provide medical clearance. Please consult qualified medical and operator staff.",
            "मैं चिकित्सा संबंधी अनुमति नहीं दे सकती। कृपया योग्य चिकित्सक और ऑपरेटर से संपर्क करें।",
            "Main medical clearance nahi de sakti. Qualified doctor aur operator se confirm karein.",
        ))

    if intent in ("cancellation", "rescheduling"):
        return result("human_review", say(
            "An operator needs to review this booking change.",
            "इस बुकिंग बदलाव की समीक्षा ऑपरेटर करेंगे।",
            "Is booking change ko operator review karenge.",
        ))

    if data.get("multiple_participants") and (intent == "safety" or age is not None or weight is not None):
        return result("human_review", say(
            "The operator needs to check each participant’s age and weight separately.",
            "ऑपरेटर को हर प्रतिभागी की आयु और वजन अलग-अलग जाँचना होगा।",
            "Operator ko har participant ki age aur weight alag se check karna hoga.",
        ))

    if activity and age is not None and not validate_age(activity_id, age)["allowed"]:
        minimum = activity["minimum_age"]
        return result("rejected", say(
            f"The demo minimum age for {activity['name']} is {minimum} years.",
            f"इस डेमो गतिविधि की न्यूनतम आयु {minimum} वर्ष है।",
            f"{activity['name']} ke liye demo minimum age {minimum} saal hai.",
        ))

    if activity and weight is not None:
        allowed = validate_weight(activity_id, weight)["allowed"]
        if allowed is False:
            minimum, maximum = activity.get("minimum_weight"), activity.get("maximum_weight")
            if type(weight) not in (int, float) or not 0 < weight < float("inf"):
                return result("clarification", say(
                    "Please enter a valid weight in kilograms.",
                    "कृपया किलोग्राम में सही वजन बताएँ।",
                    "Kilogram mein sahi weight batayein.",
                ))
            if minimum is not None and weight < minimum:
                return result("rejected", say(
                    f"The demo minimum weight is {minimum} kg.",
                    f"डेमो के लिए न्यूनतम वजन {minimum} किग्रा है।",
                    f"Demo ke liye minimum weight {minimum} kg hai.",
                ))
            return result("rejected", say(
                f"The demo maximum weight is {maximum} kg.",
                f"डेमो के लिए अधिकतम वजन {maximum} किग्रा है।",
                f"Demo ke liye maximum weight {maximum} kg hai.",
            ))
        if allowed is None:
            return result("human_review", say(
                "The operator needs to confirm the weight requirements.",
                "वजन की शर्तों की पुष्टि ऑपरेटर करेंगे।",
                "Weight requirements operator se confirm karni hongi.",
            ))

    if data.get("requires_human") or intent in ("unknown", "human_support"):
        return result("human_review", say(
            "This enquiry requires operator confirmation. Please contact the adventure operator.",
            "इस जानकारी की पुष्टि ऑपरेटर से करनी होगी।",
            "Is enquiry ke liye operator confirmation zaroori hai.",
        ))

    if not activity:
        if intent == "greeting":
            return result("information", say(
                "Hi, I’m AIRA. How can I help?",
                "नमस्ते, मैं AIRA हूँ। कैसे मदद करूँ?",
                "Hi, main AIRA hoon. Kaise madad karoon?",
            ))
        if intent == "general":
            names = []
            for item in OPERATOR_DATA["activities"]:
                name, price = item["name"], item["price"]
                hindi_name = HINDI_ACTIVITIES[item["id"]]
                names.append(say(f"- {name}: ₹{price}/person",
                                 f"- {hindi_name}: ₹{price} प्रति व्यक्ति",
                                 f"- {name}: ₹{price} har person"))
            return result("information", say(
                "Our fictional demo activities are:",
                "हमारी डेमो गतिविधियाँ हैं:",
                "Hamari demo adventure activities hain:",
            ) + "\n\n" + "\n".join(names))
        return result("clarification", say(
            "Which activity interests you: rafting, bungee jumping or paragliding?",
            "आप कौन सी गतिविधि करना चाहते हैं: राफ्टिंग, बंजी जंपिंग या पैराग्लाइडिंग?",
            "Aap rafting, bungee jumping ya paragliding mein interested hain?",
        ))

    name = HINDI_ACTIVITIES[activity_id] if language == "hindi" else activity["name"]
    heading = f"**{name}**\n\n"
    minimum_age = activity["minimum_age"]
    age_line = say(f"Minimum age: {minimum_age} years",
                   f"न्यूनतम आयु: {minimum_age} वर्ष",
                   f"Kam-se-kam umar: {minimum_age} saal")
    price_per_person = activity["price"]
    unit_price = say(f"Demo price: ₹{price_per_person:,} per person",
                     f"डेमो कीमत: ₹{price_per_person:,} प्रति व्यक्ति",
                     f"Demo daam: ₹{price_per_person:,} har person")
    ask_group = say("How many people are in your group?",
                    "आपके समूह में कितने लोग हैं?",
                    "Aapke group mein kitne log hain?")
    invalid_group = say("Please provide a valid group size.",
                        "कृपया समूह में लोगों की सही संख्या बताएँ।",
                        "Group mein logon ki sahi sankhya batayein.")

    if intent == "safety":
        rules = [age_line]
        if "minimum_weight" in activity:
            minimum, maximum = activity["minimum_weight"], activity["maximum_weight"]
            rules.append(say(f"Weight range: {minimum}–{maximum} kg",
                             f"वजन की सीमा: {minimum}–{maximum} किग्रा",
                             f"Weight ki range: {minimum}–{maximum} kg"))
        return result("human_review", heading + "\n".join(f"- {rule}" for rule in rules) + "\n\n" + say(
            "The operator needs to confirm safety for each participant.",
            "ऑपरेटर को हर प्रतिभागी की सुरक्षा की पुष्टि करनी होगी।",
            "Har participant ki safety operator se confirm karni hogi.",
        ))

    if intent == "price" and group_size is None:
        return result("information", f"{heading}{unit_price}\n\n{ask_group}")

    if intent in ("price", "availability", "booking") or group_size is not None:
        if group_size is None:
            return result("clarification", ask_group)
        price = calculate_price(activity_id, group_size)
        if not price["success"]:
            return result("clarification", invalid_group)
        total = price["total_price"]
        group = say(f"Group size: {group_size}", f"समूह में लोग: {group_size}",
                    f"Group mein log: {group_size}")
        total_line = say(f"Total demo price: ₹{total:,}", f"कुल डेमो कीमत: ₹{total:,}",
                         f"Kul demo daam: ₹{total:,}")
        if intent == "price":
            return result("quoted", f"{heading}- {group}\n- {unit_price}\n- {total_line}\n\n" + say(
                "Would you like to check sample slots?",
                "क्या आप डेमो स्लॉट देखना चाहते हैं?",
                "Kya aap demo slots dekhna chahenge?",
            ))

        slots = check_availability(activity_id, group_size)["available_slots"]
        if not slots:
            return result("unavailable", say(
                f"No sample slot can accommodate your group of {group_size} people.",
                f"{group_size} लोगों के लिए कोई उपयुक्त डेमो स्लॉट नहीं है।",
                f"{group_size} logon ke liye koi suitable demo slot available nahi hai.",
            ))
        lines = []
        for slot in slots:
            seats, time = slot["available_seats"], slot["time"]
            lines.append(say(f"- {time}: {seats} seats", f"- {time}: {seats} सीटें",
                             f"- {time}: {seats} jagah"))
        slot_label = say("Suitable sample slots", "उपयुक्त डेमो स्लॉट", "Group ke liye demo slots")
        slot_text = "\n".join(lines)
        return result("sample_available",
                      f"{heading}{group}\n\n**{slot_label}**\n\n{slot_text}\n\n**{total_line}**\n\n" + say(
                          "These are undated demo slots. The operator must confirm the date, time and participant eligibility.",
                          "ये डेमो स्लॉट हैं। तारीख, समय और सभी प्रतिभागियों की पात्रता ऑपरेटर से तय होगी।",
                          "Ye demo slots hain. Date, time aur participants ki eligibility operator confirm karenge.",
                      ))

    return result("information", f"{heading}- {unit_price}\n- {age_line}\n\n" + say(
        "Would you like to check pricing or sample availability?",
        "क्या आप कीमत या डेमो स्लॉट देखना चाहते हैं?",
        "Aap daam ya demo slots dekhna chahenge?",
    ))
