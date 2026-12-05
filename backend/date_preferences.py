"""Resolve customer date and time phrases against the operator's local clock."""

import calendar
import re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

KOLKATA = ZoneInfo("Asia/Kolkata")


def local_now():
    return datetime.now(KOLKATA)


RELATIVE_DATES = {
    "today": ("today", "aaj", "आज"),
    "tomorrow": ("tomorrow", "kal", "कल"),
    "this weekend": ("this weekend", "is weekend", "iss weekend", "इस सप्ताहांत", "इस वीकेंड"),
    "next weekend": ("next weekend", "agle weekend", "agla weekend", "अगले सप्ताहांत", "अगले वीकेंड"),
    "this month": ("this month", "is month", "iss month", "is mahine", "iss mahine", "इस महीने", "इस माह"),
    "next month": ("next month", "agle month", "agle mahine", "agla mahina", "अगले महीने", "अगले माह"),
}
HINDI_DAYS = ("सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार")
HINGLISH_DAYS = ("somvar", "mangalvar", "budhvar", "guruvar", "shukravar", "shanivar", "ravivar")
HINDI_MONTHS = ("जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर",
                "अक्टूबर", "नवंबर", "दिसंबर")
WEEKDAYS = {name.casefold(): day for day in range(7)
            for name in (calendar.day_name[day], HINDI_DAYS[day], HINGLISH_DAYS[day])}
MONTHS = {name.casefold(): month for month in range(1, 13)
          for name in (calendar.month_name[month], calendar.month_abbr[month], HINDI_MONTHS[month - 1])}
MONTHS.update({"फरवरी": 2, "सितम्बर": 9, "नवम्बर": 11, "दिसम्बर": 12})
MONTH_PATTERN = "|".join(MONTHS)
ISO = r"\d{4}-\d{2}-\d{2}"
NUMERIC = r"\d{1,2}/\d{1,2}(?:/\d{4})?"
DAY_NUMBER = r"\d{1,2}(?:st|nd|rd|th)?"
NAMED = rf"(?:{DAY_NUMBER}\s+(?:{MONTH_PATTERN})|(?:{MONTH_PATTERN})\s+{DAY_NUMBER})(?:,?\s+\d{{4}})?"
ALIASES = {alias: name for name, aliases in RELATIVE_DATES.items() for alias in aliases}
DATE_PATTERN = re.compile(rf"(?<!\w)(?:{ISO}|{NUMERIC}|{NAMED}|{'|'.join(ALIASES)}|"
                          rf"(?:(?:next|agle|अगले)\s+)?(?:{'|'.join(WEEKDAYS)}))(?!\w)")
TIME_ALIASES = {
    "morning": ("morning", "subah", "सुबह"),
    "afternoon": ("afternoon", "dopahar", "दोपहर"),
    "evening": ("evening", "shaam", "sham", "शाम"),
}
TIME_PATTERN = re.compile(r"(?<!\w)(?:\d{1,2}(?::\d{2})?\s*(?:am|pm)|"
                          r"\d{1,2}:\d{2}|" +
                          "|".join(alias for names in TIME_ALIASES.values() for alias in names) + r")(?!\w)")


WEEKDAY_PATTERN = re.compile(
    rf"(?<!\w)({'|'.join(WEEKDAYS)})(?:s)?(?!\w)"
)


def date_phrase(text, excluded_weekdays=()):
    # Prefer a specific date or named day when a broad period is also mentioned.
    matches = [phrase for phrase in DATE_PATTERN.findall(text.casefold())
               if WEEKDAYS.get(phrase.rsplit(" ", 1)[-1]) not in excluded_weekdays]
    return next((m for m in matches if ALIASES.get(m) not in
                 ("this month", "next month", "this weekend", "next weekend")), matches[0] if matches else None)


def time_phrase(text):
    match = TIME_PATTERN.search(text.casefold())
    return match[0] if match else None


def date_window(phrase, today):
    """Return inclusive bounds, or None when the supplied phrase cannot be resolved."""
    text = " ".join(phrase.casefold().split())
    relative = ALIASES.get(text, text)
    if relative in ("today", "tomorrow"):
        day = today + timedelta(days=relative == "tomorrow")
        return day, day
    if relative in ("this weekend", "next weekend"):
        saturday = today + timedelta(days=5 - today.weekday() if today.weekday() == 6
                                    else (5 - today.weekday()) % 7)
        if relative == "next weekend":
            saturday += timedelta(days=7)
        return saturday, saturday + timedelta(days=1)
    if relative in ("this month", "next month"):
        first = today.replace(day=1)
        if relative == "next month":
            first = (first + timedelta(days=32)).replace(day=1)
        return first, first.replace(day=calendar.monthrange(first.year, first.month)[1])

    prefix, _, weekday = text.rpartition(" ")
    if weekday in WEEKDAYS:
        offset = (WEEKDAYS[weekday] - today.weekday()) % 7
        day = today + timedelta(days=offset or (7 if prefix else 0))
        return day, day

    try:
        if re.fullmatch(ISO, text):
            day = date.fromisoformat(text)
        elif re.fullmatch(NUMERIC, text):
            number, month, *year = map(int, text.split("/"))
            day = date(year[0] if year else today.year, month, number)
        elif re.fullmatch(NAMED, text):
            parts = re.sub(r"(?<=\d)(st|nd|rd|th)\b", "", text).replace(",", "").split()
            number, month = (parts[0], parts[1]) if parts[0].isdecimal() else (parts[1], parts[0])
            day = date(int(parts[2]) if len(parts) == 3 else today.year, MONTHS[month], int(number))
        else:
            return None
    except ValueError:
        return None
    return day, day


def time_matches(preference, slot_time):
    if not preference:
        return True
    pref = preference.casefold().strip()
    for period, aliases in TIME_ALIASES.items():
        if pref in aliases:
            return period == ("morning" if slot_time.hour < 12 else
                              "afternoon" if slot_time.hour < 17 else "evening")
    match = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", pref)
    if not match:
        return False
    hour, minute, meridiem = match.groups()
    hour = int(hour)
    if meridiem:
        if not 1 <= hour <= 12:
            return False
        hour = hour % 12 + (12 if meridiem == "pm" else 0)
    return (hour, int(minute or 0)) == (slot_time.hour, slot_time.minute)
