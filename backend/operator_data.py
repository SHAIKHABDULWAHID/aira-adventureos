OPERATOR_DATA = {
    "name": "RapidQuest Adventures",
    "location": "Rishikesh, India",
    "fictional": True,
    "opening_hours": "7 AM to 8 PM",
    "currency": "INR",

    "activities": [
        {
            "id": "rafting",
            "name": "River Rafting",
            "price": 800,
            "duration": "90 minutes",
            "minimum_age": 14,
            "slots": [
                {
                    "time": "09:00 AM",
                    "available_seats": 8,
                    "status": "available"
                },
                {
                    "time": "11:00 AM",
                    "available_seats": 12,
                    "status": "available"
                },
                {
                    "time": "03:00 PM",
                    "available_seats": 0,
                    "status": "cancelled"
                }
            ]
        },

        {
            "id": "bungee",
            "name": "Bungee Jumping",
            "price": 3500,
            "minimum_age": 18,
            "minimum_weight": 40,
            "maximum_weight": 110,
            "slots": [
                {
                    "time": "10:00 AM",
                    "available_seats": 5,
                    "status": "available"
                },
                {
                    "time": "02:00 PM",
                    "available_seats": 3,
                    "status": "available"
                }
            ]
        },

        {
            "id": "paragliding",
            "name": "Paragliding",
            "price": 2500,
            "minimum_age": 16,
            "minimum_weight": 45,
            "maximum_weight": 90,
            "slots": [
                {
                    "time": "10:00 AM",
                    "available_seats": 4,
                    "status": "available"
                },
                {
                    "time": "04:00 PM",
                    "available_seats": 6,
                    "status": "available"
                }
            ]
        }
    ],

    "policies": {
        "weather": "Activities may be cancelled by the operator due to unsafe conditions.",
        "booking": "All booking requests require confirmation.",
        "medical": "Medical concerns must be referred to qualified human staff.",
        "safety": "The assistant cannot override operator safety restrictions."
    }
}

def demo_rafting_calendar(today):
    """Generate fictional, dated records for the current and following month."""
    from datetime import timedelta

    # Deliberately include closures, cancellations, sold-out and restricted sessions.
    schedules = {
        2: (("09:00", 6, "available", None), ("11:00", 4, "available", None)),
        5: (("09:00", 8, "available", None), ("11:00", 12, "available", None),
            ("15:00", 0, "cancelled", None)),
        6: (("09:00", 14, "available", 10), ("11:00", 10, "available", None),
            ("14:00", 0, "sold_out", None)),
    }
    first = today.replace(day=1)
    next_month = (first + timedelta(days=32)).replace(day=1)
    end = (next_month + timedelta(days=32)).replace(day=1)
    return {
        day: {
            "operating": day.weekday() in schedules,
            "source": "fictional",
            "slots": [
                {"time": time, "available_seats": seats, "status": status, "max_group_size": limit}
                for time, seats, status, limit in schedules.get(day.weekday(), ())
            ],
        }
        for offset in range((end - first).days)
        for day in (first + timedelta(days=offset),)
    }


def get_activity_calendar(activity, today):
    """Return dated records keyed by date, labelled fictional or operator_verified."""
    if "calendar" in activity:
        return activity["calendar"]
    if OPERATOR_DATA["fictional"] and activity["id"] == "rafting":
        return demo_rafting_calendar(today)
    return {}
