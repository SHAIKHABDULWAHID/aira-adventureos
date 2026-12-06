import os
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

import memory_engine
import session_access
from date_preferences import KOLKATA, date_window
from decision_engine import make_decision
from intent_engine import CustomerIntent, extract_intent
from validation_engine import check_dated_availability

NOW = datetime(2026, 12, 6, 10, tzinfo=KOLKATA)


class DateRecommendationTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("decision_engine.local_now", return_value=NOW))

    def test_relative_dates_across_sunday_and_year_end(self):
        for phrase, start, end in (
            ("आज", "2026-12-06", "2026-12-06"),
            ("kal", "2026-12-07", "2026-12-07"),
            ("this weekend", "2026-12-05", "2026-12-06"),
            ("अगले सप्ताहांत", "2026-12-12", "2026-12-13"),
            ("is mahine", "2026-12-01", "2026-12-31"),
            ("next month", "2027-01-01", "2027-01-31"),
            ("12 दिसंबर 2026", "2026-12-12", "2026-12-12"),
            ("12/12/2026", "2026-12-12", "2026-12-12"),
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(date_window(phrase, NOW.date()),
                                 (date.fromisoformat(start), date.fromisoformat(end)))

    def test_explicit_date_intent_wins_over_model_and_quote_history(self):
        prior = {"role": "user", "text": "What is the price of rafting for 9 people?"}
        with patch("intent_engine.get_client") as client:
            client.return_value.models.generate_content.return_value = SimpleNamespace(
                text=CustomerIntent(intent="price", activity_id="rafting", group_size=9,
                                    preferred_time="morning").model_dump_json(),
            )
            data = extract_intent("Get me the best day for river rafting this month?", [prior])
        self.assertEqual(data["intent"], "date_recommendation")
        self.assertEqual(data["preferred_date"], "this month")
        self.assertIsNone(data["preferred_time"])
        reply = make_decision(data)["reply"]
        for expected in ("Sunday, 13 December 2026", "11:00 AM", "Other suitable dates",
                         "Fictional demo calendar", "group of 9"):
            self.assertIn(expected, reply)
        self.assertNotIn("₹", reply)
        self.assertNotIn("3:00 PM", reply)

    def test_multilingual_requests_and_current_intent_without_model(self):
        with patch("intent_engine.get_client", side_effect=RuntimeError("Offline")):
            for message, intent, language, date_phrase in (
                ("इस महीने राफ्टिंग के लिए सबसे अच्छा दिन कौन सा है?", "date_recommendation", "hindi", "इस महीने"),
                ("Rafting ke liye agle weekend kaunsa din best hai?", "date_recommendation", "hinglish", "agle weekend"),
                ("Best time for rafting next weekend?", "time_recommendation", "english", "next weekend"),
                ("Rafting slots on 12 December 2026?", "availability", "english", "12 december 2026"),
                ("Rafting available hai kal?", "availability", "hinglish", "kal"),
                ("Rafting ka kitna charge hai?", "price", "hinglish", None),
            ):
                with self.subTest(message=message), self.assertLogs(level="ERROR"):
                    data = extract_intent(message)
                    self.assertEqual((data["intent"], data["language"], data["preferred_date"]),
                                     (intent, language, date_phrase))

    def test_today_exact_dates_and_missing_calendar(self):
        enquiry = {"intent": "availability", "activity_id": "rafting"}
        today = make_decision({**enquiry, "preferred_date": "today"})
        self.assertIn("Sunday, 6 December 2026", today["reply"])
        self.assertIn("11:00 AM", today["reply"])
        self.assertNotIn("9:00 AM", today["reply"])
        self.assertEqual(make_decision({**enquiry, "preferred_date": "2026-12-05"})["status"], "unavailable")
        self.assertEqual(make_decision({**enquiry, "preferred_date": "2026-02-31"})["status"], "clarification")
        self.assertEqual(make_decision({**enquiry, "preferred_date": "tomorrow"})["status"], "human_review")
        missing = make_decision({**enquiry, "activity_id": "bungee", "preferred_date": "next month"})
        self.assertIn("don’t have dated availability", missing["reply"])
        self.assertIn("operator can confirm", missing["reply"])

    def test_reasoning_effort_higher_for_tradeoffs_than_simple_quotes(self):
        with patch("intent_engine.MODEL", "gemini-3.5-flash-lite"), patch("intent_engine.get_client") as client:
            generate = client.return_value.models.generate_content
            generate.return_value = SimpleNamespace(
                text=CustomerIntent(intent="price", activity_id="rafting", group_size=6).model_dump_json(),
            )
            extract_intent("How much is rafting for six people?")
            self.assertEqual(generate.call_args.kwargs["config"].thinking_config.thinking_level.value, "LOW")
            extract_intent("What if we prefer a weekday instead, but need space for nine?")
            self.assertEqual(generate.call_args.kwargs["config"].thinking_config.thinking_level.value, "MEDIUM")

    def test_earliest_group_date_followup_and_explicit_quote(self):
        with patch("intent_engine.get_client", side_effect=RuntimeError("Offline")), self.assertLogs(level="ERROR"):
            enquiry = extract_intent("What's the earliest day this month for rafting for 5 people, and how much will it cost?")
            self.assertEqual(enquiry["intent"], "date_recommendation")
            reply = make_decision(enquiry)["reply"]
            self.assertIn("Sunday, 6 December 2026", reply)
            self.assertIn("earliest matching option", reply)
            self.assertIn("₹4,000 for 5 people", reply)

            history = [{"role": "user", "text": "Earliest day this month", "details": enquiry}]
            why = extract_intent("Why that day?", history)
            self.assertTrue(why["earliest"])
            self.assertEqual(why["preferred_date"], "this month")
            self.assertIn("earliest matching option", make_decision(why)["reply"])
            self.assertNotIn("₹", make_decision(why)["reply"])

    def test_earliest_quiet_day_respects_group_capacity(self):
        with patch("intent_engine.get_client", side_effect=RuntimeError("Offline")), self.assertLogs(level="ERROR"):
            enquiry = extract_intent("Earliest quiet day for rafting this month, except Sundays, for 5 people?")
        reply = make_decision(enquiry)["reply"]
        self.assertIn("Wednesday, 9 December 2026", reply)
        self.assertIn("earliest match among the dates expected to be quieter", reply)
        self.assertNotIn("₹", reply)
        bigger = make_decision({**enquiry, "group_size": 9})["reply"]
        self.assertIn("Saturday, 12 December 2026", bigger)
        self.assertIn("typically busier period", bigger)

    def test_time_preference_and_capacity_change_the_recommendation(self):
        enquiry = {"intent": "time_recommendation", "activity_id": "rafting", "preferred_date": "next weekend",
                   "preferred_time": "सुबह", "group_size": 11}
        result = make_decision(enquiry)
        self.assertIn("recommended time is **11:00 AM IST on Saturday, 12 December 2026", result["reply"])
        self.assertNotIn("9:00 AM", result["reply"])
        self.assertNotIn("₹", result["reply"])
        unavailable = make_decision({**enquiry, "preferred_time": "afternoon"})
        self.assertEqual(unavailable["status"], "human_review")
        self.assertIn("fictional demo calendar", unavailable["reply"])

    def test_operator_verified_inventory_outweighs_demo_and_enforces_limits(self):
        fixture_slot = {"time": "09:00", "available_seats": 12, "status": "available"}
        with patch("validation_engine.get_activity_calendar", return_value={
            date(2026, 12, 7): {"source": "fictional", "operating": True, "slots": [fixture_slot]},
            date(2026, 12, 8): {"source": "operator_verified", "operating": False, "slots": [fixture_slot]},
            date(2026, 12, 9): {"source": "operator_verified", "operating": True, "slots": [
                {**fixture_slot, "max_group_size": 9},
                {**fixture_slot, "status": "cancelled"},
                {**fixture_slot, "requires_operator_review": True},
                {**fixture_slot, "time": "11:00"},
            ]},
            date(2026, 12, 10): {"source": "unverified", "operating": True, "slots": [fixture_slot]},
        }):
            covered, days = check_dated_availability("rafting", NOW.date(), date(2026, 12, 13),
                                                     10, "morning", NOW)
        self.assertTrue(covered)
        self.assertEqual([item["date"].day for item in days], [9])
        self.assertEqual([slot["time"].hour for slot in days[0]["slots"]], [11])

    def test_trust_engine_checks_precede_calendar(self):
        enquiry = {"intent": "date_recommendation", "activity_id": "rafting", "preferred_date": "this month"}
        for extra, status in (({"age": 12}, "rejected"), ({"medical_question": True}, "human_review"),
                              ({"requires_human": True}, "human_review"),
                              ({"age": 20, "multiple_participants": True}, "human_review")):
            with self.subTest(extra=extra):
                result = make_decision({**enquiry, **extra})
                self.assertEqual(result["status"], status)
                self.assertNotIn("Suitable slots", result["reply"])

    def test_sunday_rush_is_an_exclusion_even_when_model_defers(self):
        prior = {"role": "user", "text": "Best day for rafting this month?", "details": {
            "activity_id": "rafting", "intent": "date_recommendation", "preferred_date": "this month",
        }}
        with patch("intent_engine.get_client") as client:
            client.return_value.models.generate_content.return_value = SimpleNamespace(
                text=CustomerIntent(intent="unknown", requires_human=True, preferred_date="Sunday").model_dump_json(),
            )
            for message in ("Sunday is a holiday so there will be rush isnt it",
                            "It is common sense that on Sundays there would be a rush so ..",
                            "रविवार को भीड़ होगी", "Sunday ko bheed hoti hai"):
                with self.subTest(message=message):
                    data = extract_intent(message, [prior])
                    self.assertEqual(data["intent"], "date_recommendation")
                    self.assertEqual(data["preferred_date"], "this month")
                    self.assertEqual(data["excluded_weekdays"], [6])
                    result = make_decision(data)
                    self.assertEqual(result["status"], "sample_available")
                    self.assertIn("9 ", result["reply"])
                    self.assertNotIn("Sunday", result["reply"])

    def test_quiet_preference_respects_exact_dates_and_group_capacity(self):
        enquiry = {"intent": "date_recommendation", "activity_id": "rafting",
                   "preferred_date": "this month", "avoid_crowds": True, "excluded_weekdays": [6]}
        reply = make_decision(enquiry)["reply"]
        self.assertIn("Wednesday, 9 December 2026", reply)
        self.assertIn("Wednesday, 16 December 2026", reply)
        self.assertIn("Wednesday, 23 December 2026", reply)
        self.assertIn("don’t have live crowd counts", reply)
        self.assertNotIn("30 December", reply)
        larger_group = make_decision({**enquiry, "group_size": 9})["reply"]
        self.assertIn("Saturday, 12 December 2026", larger_group)
        self.assertIn("typically busier period", larger_group)
        with patch("intent_engine.get_client", side_effect=RuntimeError("Offline")), self.assertLogs(level="ERROR"):
            time_request = extract_intent("What is the quietest time for rafting next Saturday?")
        self.assertEqual(time_request["intent"], "time_recommendation")
        self.assertEqual(time_request["preferred_date"], "next saturday")
        self.assertEqual(time_request["excluded_weekdays"], [])

    def test_shared_chat_route_memory_follow_ups_and_dashboard(self):
        from main import app

        scratch = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(memory_engine, "DB_PATH", Path(scratch) / "test.db"))
        self.enterContext(patch.dict(os.environ, {"DATABASE_URL": "", "AIRA_DEMO_ACCESS_KEY": "",
                                                 "OPERATOR_DEMO_KEY": "test-operator"}))
        memory_engine.initialize_database()
        session_access._counts.clear()
        client = self.enterContext(TestClient(app, base_url="http://localhost"))
        session = client.post("/session", json={}).json()
        headers = {"X-AIRA-Session": session["token"]}

        def ask(message):
            response = client.post("/chat", headers=headers, json={"message": message})
            self.assertEqual(response.status_code, 200, response.text)
            return response.json()["reply"]

        with patch("intent_engine.get_client", side_effect=RuntimeError("Offline")), self.assertLogs(level="ERROR"):
            self.assertIn("₹7,200", ask("What is the price of rafting for 9 people?"))
            self.assertIn("group of 9", ask("Get me the best day for river rafting this month?"))
            self.assertIn("Sunday, 13 December 2026", ask("What about next weekend?"))
            self.assertIn("recommended time", ask("What time is best?"))
            self.assertIn("group of 11", ask("Actually 11"))
            self.assertIn("Matching slots", ask("12 December 2026"))
            self.assertIn("₹8,800", ask("How much does it cost?"))

        queue = client.get("/operator/enquiries", headers={"X-Operator-Key": "test-operator"}).json()["enquiries"]
        self.assertEqual([row["intent"] for row in queue],
                         ["price", "availability", "time_recommendation", "time_recommendation",
                          "date_recommendation", "date_recommendation", "price"])
        self.assertEqual(queue[3]["preferred_date"], "next weekend")
        self.assertEqual(queue[5]["group_size"], 9)


    def test_quiet_preference_persists_in_shared_chat_and_can_be_cleared(self):
        from main import app

        scratch = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(memory_engine, "DB_PATH", Path(scratch) / "test.db"))
        self.enterContext(patch.dict(os.environ, {"DATABASE_URL": "", "AIRA_DEMO_ACCESS_KEY": ""}))
        memory_engine.initialize_database()
        session_access._counts.clear()
        client = self.enterContext(TestClient(app, base_url="http://localhost"))
        session = client.post("/session", json={}).json()
        headers = {"X-AIRA-Session": session["token"]}

        def ask(message):
            response = client.post("/chat", headers=headers, json={"message": message})
            self.assertEqual(response.status_code, 200, response.text)
            return response.json()["reply"]

        with patch("intent_engine.get_client", side_effect=RuntimeError("Offline")), self.assertLogs(level="ERROR"):
            ask("Best day for rafting this month?")
            self.assertIn("Wednesday, 9 December 2026", ask("Sundays are crowded"))
            self.assertIn("Wednesday, 6 January 2027", ask("What about next month?"))
            self.assertIn("Saturday, 2 January 2027", ask("What about next month for 12 people?"))
            self.assertIn("Sunday, 3 January 2027", ask("Crowds are fine, 3 January 2027 for 8 people"))
        turns = [turn["details"] for turn in memory_engine.get_conversation_history(session["id"], include_details=True)
                 if turn.get("details")]
        self.assertEqual(turns[-2]["excluded_weekdays"], [6])
        self.assertEqual(turns[-1]["excluded_weekdays"], [])
        self.assertIs(turns[-1]["avoid_crowds"], False)


if __name__ == "__main__":
    unittest.main()
