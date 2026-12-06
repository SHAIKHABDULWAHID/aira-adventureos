
from datetime import time

from date_preferences import time_matches
from operator_data import OPERATOR_DATA, demo_operator_calendar, get_activity_calendar


# Find an activity using its ID

def get_activity(activity_id):

    for activity in OPERATOR_DATA["activities"]:

        if activity["id"] == activity_id:
            return activity

    return None


# Check the customer's age

def validate_age(activity_id, age):

    activity = get_activity(activity_id)

    if not activity:
        return {
            "allowed": False,
            "reason": "Activity not found."
        }

    minimum_age = activity.get("minimum_age")

    if age is None or type(age) is not int or age < 0:
        return {
            "allowed": False,
            "reason": "Valid customer age required."
        }

    if minimum_age is None:
        return {
            "allowed": False,
            "reason": "Operator confirmation required."
        }

    if age < minimum_age:
        return {
            "allowed": False,
            "reason": f"Minimum age is {minimum_age} years."
        }

    return {
        "allowed": True,
        "reason": "Age requirement satisfied."
    }


# Check the customer's weight

def validate_weight(activity_id, weight):

    activity = get_activity(activity_id)

    if not activity:
        return {
            "allowed": False,
            "reason": "Activity not found."
        }

    minimum = activity.get("minimum_weight")
    maximum = activity.get("maximum_weight")

    if minimum is None and maximum is None:
        return {
            "allowed": None,
            "reason": "No weight rule supplied. Operator review required."
        }

    if weight is None or type(weight) not in (int, float):
        return {
            "allowed": False,
            "reason": "Valid customer weight required."
        }

    if not 0 < weight < float("inf"):
        return {
            "allowed": False,
            "reason": "Invalid weight."
        }

    if minimum is not None and weight < minimum:
        return {
            "allowed": False,
            "reason": f"Minimum weight is {minimum} kg."
        }

    if maximum is not None and weight > maximum:
        return {
            "allowed": False,
            "reason": f"Maximum weight is {maximum} kg."
        }

    return {
        "allowed": True,
        "reason": "Weight requirement satisfied."
    }


# Calculate the total price

def calculate_price(activity_id, group_size):

    activity = get_activity(activity_id)

    if not activity:
        return {
            "success": False,
            "reason": "Activity not found."
        }

    if type(group_size) is not int or group_size <= 0:
        return {
            "success": False,
            "reason": "Invalid group size."
        }

    price = activity["price"]

    return {
        "success": True,
        "activity": activity["name"],
        "price_per_person": price,
        "group_size": group_size,
        "total_price": price * group_size,
        "currency": "INR"
    }


# Check available sample slots

def check_availability(activity_id, group_size):

    activity = get_activity(activity_id)

    if not activity:
        return {
            "success": False,
            "reason": "Activity not found."
        }

    if type(group_size) is not int or group_size <= 0:
        return {
            "success": False,
            "reason": "Invalid group size."
        }

    available_slots = []

    for slot in activity["slots"]:

        if (
            slot["status"] == "available"
            and slot["available_seats"] >= group_size
        ):

            available_slots.append({
                "time": slot["time"],
                "available_seats": slot["available_seats"]
            })

    return {
        "success": True,
        "activity": activity["name"],
        "group_size": group_size,
        "available_slots": available_slots,
        "sample_data": True,
        "confirmation_required": True
    }


def busier_period(day, activity_id):
    """Estimate typical demand from weekends and the Rishikesh year-end holiday period."""
    year_end = (day.month == 12 and day.day >= 25) or (day.month, day.day) == (1, 1)
    return day.weekday() >= 5 or (activity_id == "rafting" and year_end)


def check_dated_availability(activity_id, start, end, group_size, preferred_time, now,
                             *, avoid_crowds=False, excluded_weekdays=(), earliest=False, demo_operator=None):
    """Filter dated inventory and rank the eligible sessions using customer preferences."""
    activity = get_activity(activity_id)
    if not activity:
        return set(), []
    if demo_operator is not None:
        if demo_operator["activity_id"] != activity_id:
            return set(), []
        calendar = demo_operator_calendar(demo_operator, now.date())
    else:
        calendar = get_activity_calendar(activity, now.date())
    sources = set()
    candidates = []
    for day, record in calendar.items():
        source = record.get("source")
        if day < now.date() or not start <= day <= end or source not in ("operator_verified", "fictional"):
            continue
        sources.add(source)
        if day.weekday() in excluded_weekdays or not record.get("operating") or record.get("requires_operator_review"):
            continue
        slots = []
        for slot in record["slots"]:
            if slot["status"] != "available" or slot.get("requires_operator_review"):
                continue
            starts = time.fromisoformat(slot["time"])
            if day == now.date() and starts <= now.time():
                continue
            capacity = slot["available_seats"]
            limit = slot.get("max_group_size")
            if limit is not None:
                capacity = min(capacity, limit)
            if capacity >= group_size and time_matches(preferred_time, starts):
                slots.append({"time": starts, "capacity": capacity})
        if slots:
            candidates.append({
                "date": day, "source": source, "slots": sorted(slots, key=lambda slot: slot["time"]),
            })
    # Keep verified and fictional inventory separate in every response.
    candidates.sort(key=lambda item: (
        item["source"] != "operator_verified",
        bool(avoid_crowds and busier_period(item["date"], activity_id)),
        bool(avoid_crowds and not earliest and item["slots"][0]["time"].hour >= 12),
        item["date"] if earliest else start,
        -len(item["slots"]),
        -max(slot["capacity"] for slot in item["slots"]),
        item["date"],
    ))
    if candidates:
        candidates = [item for item in candidates if item["source"] == candidates[0]["source"]]
    return sources, candidates
