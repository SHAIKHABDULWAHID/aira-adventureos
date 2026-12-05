
from operator_data import OPERATOR_DATA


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
