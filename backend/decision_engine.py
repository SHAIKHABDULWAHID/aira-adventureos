from datetime import timedelta

from date_preferences import HINDI_DAYS, HINDI_MONTHS, date_window, local_now
from operator_data import DEMO_OPERATORS, OPERATOR_DATA
from validation_engine import (
    busier_period,
    calculate_price,
    check_availability,
    check_dated_availability,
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


def dated_decision(data, say):
    intent = data["intent"]
    now = local_now()
    today = now.date()
    preferred_date = data.get("preferred_date")
    window = date_window(preferred_date, today) if preferred_date else (today, today + timedelta(days=30))
    if window is None:
        return {"status": "clarification", "reply": say(
            "Which calendar date or period should I check? Please include the month.",
            "मैं कौन सी तारीख या अवधि देखूँ? कृपया महीना भी बताएँ।",
            "Kaunsi date ya period check karoon? Mahina bhi batayein.",
        )}
    start, end = window
    if end < today:
        return {"status": "unavailable", "reply": say(
            "That date has passed. Which upcoming date should I check?",
            "वह तारीख बीत चुकी है। आगे की कौन सी तारीख देखूँ?",
            "Woh tareekh beet chuki hai. Aage ki kaunsi date check karoon?",
        )}

    group_size = data.get("group_size")
    if group_size is not None and (type(group_size) is not int or group_size < 1):
        return {"status": "clarification", "reply": say(
            "How many people are in your group?",
            "आपके समूह में कितने लोग हैं?",
            "Aapke group mein kitne log hain?",
        )}
    avoid_crowds = data.get("avoid_crowds")
    excluded_weekdays = data.get("excluded_weekdays", [])
    earliest = data.get("earliest", False)
    sources, candidates = check_dated_availability(
        data["activity_id"], start, end, group_size or 1, data.get("preferred_time"), now,
        avoid_crowds=avoid_crowds, excluded_weekdays=excluded_weekdays, earliest=earliest,
    )
    if not candidates:
        if not sources:
            opening = say(
                "I don’t have dated availability for that period.",
                "मेरे पास उस अवधि के स्लॉट की जानकारी नहीं है।",
                "Us period ke slots ki information mere paas nahi hai.",
            )
        elif sources == {"fictional"}:
            opening = say(
                "The fictional demo calendar has no matching session for that period.",
                "उस अवधि के काल्पनिक डेमो कैलेंडर में कोई उपयुक्त स्लॉट नहीं मिला।",
                "Fictional demo calendar mein us period ke liye koi suitable session nahi mila.",
            )
        else:
            opening = say(
                "The operator calendar has no matching session for that period.",
                "उस अवधि के कैलेंडर में कोई उपयुक्त स्लॉट नहीं मिला।",
                "Us period ke calendar mein koi suitable session nahi mila.",
            )
        if excluded_weekdays or preferred_date or data.get("preferred_time") or group_size:
            opening += " " + say(
                "Would you like me to check another date or a wider range?",
                "क्या मैं कोई और तारीख या लंबी अवधि देखूँ?",
                "Kya main doosri date ya lamba period check karoon?",
            )
        return {"status": "human_review", "reply": opening + " " + say(
            "An operator can confirm availability.",
            "ऑपरेटर उपलब्धता की पुष्टि कर सकते हैं।",
            "Operator availability confirm kar sakte hain.",
        )}

    def date_label(day):
        english = f"{day:%A}, {day.day} {day:%B %Y}"
        hindi = f"{HINDI_DAYS[day.weekday()]}, {day.day} {HINDI_MONTHS[day.month - 1]} {day.year}"
        return say(english, hindi, english)

    def times(candidate):
        return ", ".join(slot["time"].strftime("%I:%M %p").lstrip("0") for slot in candidate["slots"])

    best = candidates[0]
    day, slots = date_label(best["date"]), times(best)
    demo = best["source"] == "fictional"
    if intent == "date_recommendation":
        opening = say(f"My recommended date is **{day}**.", f"मेरी सुझाई तारीख **{day}** है।",
                      f"Meri recommended date **{day}** hai.")
    elif intent == "time_recommendation":
        slot = best["slots"][0] if avoid_crowds or earliest else max(best["slots"], key=lambda item: item["capacity"])
        time = slot["time"].strftime("%I:%M %p").lstrip("0")
        opening = say(f"My recommended time is **{time} IST on {day}**.",
                      f"मेरा सुझाया समय **{day} को {time} IST** है।",
                      f"Mera recommended time **{day} ko {time} IST** hai.")
    else:
        opening = say(f"Matching slots on **{day}**.", f"**{day}** के लिए उपयुक्त स्लॉट।",
                      f"**{day}** ke liye suitable slots.")
    source = say("Fictional demo calendar", "काल्पनिक डेमो कैलेंडर", "Fictional demo calendar") if demo else say(
        "Operator-verified calendar", "ऑपरेटर से सत्यापित कैलेंडर", "Operator-verified calendar",
    )
    lines = [opening + f" ({source})", say(f"Suitable slots (IST): {slots}",
             f"उपयुक्त स्लॉट (IST): {slots}", f"Suitable slots (IST): {slots}")]
    if intent in ("date_recommendation", "time_recommendation"):
        if group_size:
            lines.append(say(
                f"The calendar has {len(best['slots'])} suitable "
                f"{'slot' if len(best['slots']) == 1 else 'slots'} on this date for your group of {group_size}.",
                f"इस तारीख को आपके {group_size} लोगों के लिए {len(best['slots'])} उपयुक्त स्लॉट हैं।",
                f"Is date par aapke {group_size} logon ke liye {len(best['slots'])} suitable slot hain.",
            ))
        else:
            lines.append(say(
                "The calendar shows open seats in these slots. Share your group size to check capacity.",
                "इन स्लॉट में सीटें हैं। जगह जाँचने के लिए अपने समूह का आकार बताएँ।",
                "In slots mein jagah hai. Capacity check karne ke liye group size batayein.",
            ))
    if earliest:
        if avoid_crowds and not busier_period(best["date"], data["activity_id"]):
            lines.append(say(
                "This is the earliest match among the dates expected to be quieter.",
                "कम भीड़ की संभावना वाली तारीखों में यह पहला उपयुक्त विकल्प है।",
                "Kam rush ki ummeed wali dates mein ye sabse pehla suitable option hai.",
            ))
        else:
            lines.append(say(
                "This is the earliest matching option in the calendar.",
                "यह आपकी शर्तों के अनुसार कैलेंडर का पहला विकल्प है।",
                "Ye aapki sharton ke hisaab se calendar ka sabse pehla option hai.",
            ))
    if data.get("include_price"):
        price = calculate_price(data["activity_id"], group_size or 1)
        unit, total = price["price_per_person"], price["total_price"]
        if group_size:
            lines.append(say(f"Demo price: ₹{total:,} for {group_size} people (₹{unit:,} each).",
                             f"डेमो कीमत: {group_size} लोगों के लिए ₹{total:,} (₹{unit:,} प्रति व्यक्ति)।",
                             f"Demo daam: {group_size} logon ke liye ₹{total:,} (₹{unit:,} har person)."))
        else:
            lines.append(say(f"Demo price: ₹{unit:,} per person.",
                             f"डेमो कीमत: ₹{unit:,} प्रति व्यक्ति।",
                             f"Demo daam: ₹{unit:,} har person."))
    if avoid_crowds:
        if busier_period(best["date"], data["activity_id"]):
            lines.append(say(
                "This falls in a typically busier period. If your dates are flexible, try a weekday outside the holiday period.",
                "इस दौरान आम तौर पर ज़्यादा भीड़ होती है। तारीख बदल सकते हैं तो छुट्टियों से अलग कोई कामकाजी दिन चुनें।",
                "Is period mein aam taur par zyada rush hota hai. Date flexible hai toh holidays se alag koi weekday dekhein.",
            ))
        else:
            lines.append(say(
                "Weekdays outside holidays tend to be quieter. Morning departures may help you avoid the rush.",
                "छुट्टियों से अलग कामकाजी दिनों में आम तौर पर कम भीड़ होती है। सुबह का स्लॉट भी मदद कर सकता है।",
                "Holidays ke bahar weekdays par aam taur par kam bheed hoti hai. Morning departure se rush kam mil sakta hai.",
            ))
        lines.append(say(
            "I don’t have live crowd counts. Ask the operator which departure has the fewest groups booked.",
            "मेरे पास भीड़ की लाइव जानकारी नहीं है। ऑपरेटर से पूछें कि किस समय सबसे कम समूह बुक हैं।",
            "Mere paas live crowd count nahi hai. Operator se poochhein kis departure mein sabse kam groups booked hain.",
        ))
    alternatives = candidates[1:3]
    if alternatives:
        lines.append(say("Other suitable dates", "दूसरी उपयुक्त तारीखें", "Doosri suitable dates") + "\n" +
                     "\n".join(f"- {date_label(item['date'])} ({times(item)} IST)" for item in alternatives))
    elif intent == "date_recommendation":
        lines.append(say("I found no other suitable dates in this period.",
                         "इस अवधि में कोई दूसरी उपयुक्त तारीख नहीं मिली।",
                         "Is period mein koi aur suitable date nahi mili."))
    lines.append(say(
        "Please ask the operator to confirm availability and participant eligibility before booking.",
        "बुकिंग से पहले उपलब्धता और प्रतिभागियों की पात्रता की पुष्टि ऑपरेटर से करें।",
        "Booking se pehle availability aur participant eligibility operator se confirm karein.",
    ))
    return {"status": "sample_available" if demo else "information", "reply": "\n\n".join(lines)}


def operator_directory_reply(data, say):
    now = local_now()
    today = now.date()
    phrase = data.get("preferred_date")
    window = date_window(phrase, today) if phrase else (today, today + timedelta(days=14))
    if not window:
        return {"status": "clarification", "reply": say(
            "Which date or period should I check for the listed operators?",
            "मैं इन ऑपरेटरों के लिए कौन सी तारीख या अवधि देखूँ?",
            "In operators ke liye kaunsi date ya period check karoon?",
        )}
    if window[1] < today:
        return {"status": "unavailable", "reply": say(
            "That date has passed. Which upcoming date should I check?",
            "वह तारीख बीत चुकी है। आगे की कौन सी तारीख देखूँ?",
            "Woh tareekh beet chuki hai. Aage ki kaunsi date check karoon?",
        )}

    selected = data.get("directory_activities") or ([data["activity_id"]] if data.get("activity_id") else [])
    operator_id = data.get("operator_id")
    operators = [operator for operator in DEMO_OPERATORS if
                 (not selected or operator["activity_id"] in selected)
                 and (not operator_id or operator["id"] == operator_id)]
    if not operators:
        return {"status": "clarification", "reply": say(
            "I couldn’t find that operator in the demo directory. Which activity should I look up?",
            "वह ऑपरेटर डेमो सूची में नहीं मिला। मैं कौन सी गतिविधि देखूँ?",
            "Woh operator demo directory mein nahi mila. Kaunsi activity dekhni hai?",
        )}

    lines = [say(
        "**Fictional demo operator directory**. The names, addresses and slots below are sample data.",
        "**काल्पनिक डेमो ऑपरेटर सूची**। नीचे दिए नाम, पते और स्लॉट उदाहरण हैं।",
        "**Fictional demo operator directory**. Neeche diye naam, pate aur slots sample hain.",
    )]
    group_size = data.get("group_size")
    if group_size:
        lines.append(say(f"Showing sample slots with room for {group_size}.",
                         f"{group_size} लोगों के लिए जगह वाले डेमो स्लॉट दिखाए जा रहे हैं।",
                         f"{group_size} logon ke liye jagah wale demo slots dikha rahi hoon."))
    for activity in OPERATOR_DATA["activities"]:
        activity_id = activity["id"]
        entries = [operator for operator in operators if operator["activity_id"] == activity_id]
        if not entries:
            continue
        lines.append(f"### {say(activity['name'], HINDI_ACTIVITIES[activity_id], activity['name'])}")
        for operator in entries:
            _, days = check_dated_availability(
                activity_id, *window, group_size or 1, data.get("preferred_time"), now,
                demo_operator=operator, earliest=True, excluded_weekdays=data.get("excluded_weekdays", ()),
                avoid_crowds=bool(data.get("avoid_crowds")),
            )
            address_label = say("Demo address", "डेमो पता", "Demo pata")
            details = [f"**{operator['name']}**", f"{address_label}: {operator['address']}"]
            for day in days[:1 if len(operators) > 2 else 2]:
                date = day["date"]
                date_label = say(f"{date:%a}, {date.day} {date:%b %Y}",
                                 f"{HINDI_DAYS[date.weekday()]}, {date.day} {HINDI_MONTHS[date.month - 1]} {date.year}",
                                 f"{date:%a}, {date.day} {date:%b %Y}")
                seats_label = say("seats", "सीटें", "seats")
                slots = ", ".join(f"{slot['time']:%I:%M %p} ({slot['capacity']} {seats_label})"
                                  for slot in day["slots"])
                details.append(f"- {date_label}: {slots} IST")
            if not days:
                details.append(say("No matching demo slots for the requested period or group size.",
                                   "उस अवधि या समूह के लिए कोई उपयुक्त डेमो स्लॉट नहीं है।",
                                   "Us period ya group ke liye koi matching demo slot nahi hai."))
            lines.append("  \n".join(details[:2]) + "\n\n" + "\n".join(details[2:]))

    lines.append(say(
        "For a real trip, confirm the operator, meeting point, and availability before travelling.",
        "वास्तविक यात्रा से पहले ऑपरेटर, मिलने की जगह और उपलब्धता की पुष्टि करें।",
        "Real trip se pehle operator, meeting point aur availability confirm karein.",
    ))
    return {"status": "information", "reply": "\n\n".join(lines)}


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

    if intent == "operator_directory":
        return operator_directory_reply(data, say)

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

    if intent in ("date_recommendation", "time_recommendation") or (
        intent in ("availability", "booking") and (data.get("preferred_date") or data.get("preferred_time"))
    ):
        return dated_decision(data, say)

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

    if intent in ("price", "availability", "booking"):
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
        booking_price = f"\n\n**{total_line}**" if intent == "booking" else ""
        return result("sample_available",
                      f"{heading}{group}\n\n**{slot_label}**\n\n{slot_text}{booking_price}\n\n" + say(
                          "These are undated demo slots. The operator must confirm the date, time and participant eligibility.",
                          "ये डेमो स्लॉट हैं। तारीख, समय और सभी प्रतिभागियों की पात्रता ऑपरेटर से तय होगी।",
                          "Ye demo slots hain. Date, time aur participants ki eligibility operator confirm karenge.",
                      ))

    return result("information", f"{heading}- {unit_price}\n- {age_line}\n\n" + say(
        "Would you like to check pricing or sample availability?",
        "क्या आप कीमत या डेमो स्लॉट देखना चाहते हैं?",
        "Aap daam ya demo slots dekhna chahenge?",
    ))
