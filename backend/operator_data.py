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