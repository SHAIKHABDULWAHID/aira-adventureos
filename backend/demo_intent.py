"""Recognize supported demo enquiries when the language model is unavailable."""

import re

NUMBERS = dict(zip("one two three four five six seven eight nine ten".split(), range(1, 11)))
ACTIVITIES = {"rafting": "rafting", "राफ्टिंग": "rafting", "bungee": "bungee",
              "बंजी": "bungee", "paragliding": "paragliding", "पैराग्लाइडिंग": "paragliding"}
COUNT = r"\d{1,3}|" + "|".join(NUMBERS)
GROUP_QUESTIONS = ("How many people are in your group?", "आपके समूह में कितने लोग हैं?",
                   "Aapke group mein kitne log hain?")
HINGLISH_PRICE = re.compile(rf"(?P<activity>{'|'.join(ACTIVITIES)}) (?:ka (?:rate|price)|kitne ka) (?:kya )?hai")
CASUAL_PRICE = re.compile(rf"(?:how much (?:is|for)|what[’']s the price (?:of|for)) (?P<activity>river rafting|bungee jumping|{'|'.join(ACTIVITIES)})")
DAY = r"monday|tuesday|wednesday|thursday|friday|saturday|sunday"
TIME = r"morning|afternoon|evening"
CHANGE = re.compile(
    rf"(?:can (?:i|we) |please )?(?:move|reschedule|shift) (?:my |our |demo )?booking "
    rf"(?P<booking>[a-z0-9]+-[a-z0-9]+)(?: to (?P<date>{DAY})(?: (?P<time>{TIME}))?)?"
)
HINGLISH_CHANGE = re.compile(
    rf"booking (?P<booking>[a-z0-9]+-[a-z0-9]+) ko (?P<date>{DAY})"
    rf"(?: (?P<time>{TIME}))? (?:par |pe )?shift (?:karna hai|karo)"
)
ACTIVITIES.update({"river rafting": "rafting", "bungee jumping": "bungee"})
ACTIVITY = "|".join(ACTIVITIES)
PARTY = rf"(?P<count>{COUNT})(?: people| persons| rafters| guests| of us)?"
BOOK = re.compile(
    rf"(?:(?:i|we)(?: want to| would like to|[’']d like to) |can (?:i|we) |please )?"
    rf"(?:book|reserve) (?:a |an )?(?P<activity>{ACTIVITY})(?: trip)?(?: for {PARTY})?"
)
QUOTE = re.compile(
    rf"(?:how much (?:is|does)|what is the (?:price|cost) of) (?P<activity>{ACTIVITY})"
    rf"(?: cost)? for (?P<count>{COUNT})(?: people| persons| rafters)?"
)
HINDI_QUOTE = re.compile(
    rf"(?P<count>\d{{1,3}}|छह|छः) (?:लोगों|लोगो) के लिए (?P<activity>{ACTIVITY}) "
    r"की (?:कीमत|क़ीमत) (?:कितनी|क्या) है"
)
SLOTS = re.compile(
    rf"(?:any|check|show) (?P<activity>{ACTIVITY}) slots for (?P<count>{COUNT})(?: people| persons| rafters)?"
)
CATALOG = re.compile(
    r"(?:what (?:adventures|activities) (?:do you offer|are available)|"
    r"what can (?:i|we) do|(?:show|list) (?:me )?(?:your |the )?(?:adventures|activities))"
)


def parse_demo_enquiry(message, history):
    text = " ".join(message.casefold().strip(" .?!।").split())
    if CATALOG.fullmatch(text):
        return dict(intent="general", language="english")
    for pattern, language in ((HINGLISH_PRICE, "hinglish"), (CASUAL_PRICE, "english")):
        match = pattern.fullmatch(text)
        if match:
            return dict(intent="price", language=language, activity_id=ACTIVITIES[match["activity"]])
    booking = BOOK.fullmatch(text)
    party = re.fullmatch(rf"(?:(?:we are|there are|hum) )?{PARTY}(?: log(?: hain)?)?", text)
    if party and history and len(history) >= 2:
        previous, response = history[-2:]
        if (previous["role"] == "user" and response["role"] == "assistant"
                and response["text"].rstrip().endswith(GROUP_QUESTIONS)):
            prior = parse_demo_enquiry(previous["text"], [])
            if prior and prior["intent"] in ("booking", "price", "availability"):
                count = party["count"]
                size = int(count) if count.isdecimal() else NUMBERS[count]
                if size > 0:
                    return {**prior, "group_size": size, "multiple_participants": size > 1}
    if booking:
        count = booking["count"]
        size = int(count) if count and count.isdecimal() else NUMBERS.get(count)
        if size is None or size > 0:
            return dict(intent="booking", language="english", activity_id=ACTIVITIES[booking["activity"]],
                        group_size=size, multiple_participants=bool(size and size > 1))

    for pattern, intent, language in [(QUOTE, "price", "english"), (HINDI_QUOTE, "price", "hindi"),
                                      (SLOTS, "availability", "english")]:
        match = pattern.fullmatch(text)
        if match:
            count = match["count"]
            size = int(count) if count.isdecimal() else NUMBERS.get(count, 6)
            if size > 0:
                return dict(intent=intent, language=language, group_size=size,
                            activity_id=ACTIVITIES[match["activity"]], multiple_participants=size > 1)

    for pattern, language in [(CHANGE, "english"), (HINGLISH_CHANGE, "hinglish")]:
        change = pattern.fullmatch(text)
        if change:
            return dict(intent="rescheduling", language=language, booking_reference=change["booking"].upper(),
                        preferred_date=change["date"], preferred_time=change["time"])

    time = re.fullmatch(rf"({TIME})(?:,? please)?", text)
    if time and history and history[-1].get("role") == "assistant":
        last = history[-1]["text"]
        booking = re.search(r"Booking reference: ([A-Z0-9]+-[A-Z0-9]+)", last)
        if booking and "rescheduling request" in last and "would you prefer?" in last:
            return dict(intent="rescheduling", language="english", booking_reference=booking[1],
                        preferred_time=time[1])
    return None
