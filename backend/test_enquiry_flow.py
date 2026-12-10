import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import memory_engine
import session_access


class EnquiryFlowTest(unittest.TestCase):
    def setUp(self):
        scratch = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(memory_engine, "DB_PATH", Path(scratch) / "test.db"))
        self.enterContext(patch.dict(os.environ, {
            "GEMINI_API_KEY": "fixture-key",
            "AIRA_DEMO_ACCESS_KEY": "",
            "AIRA_PUBLIC_DEMO": "false",
            "OPERATOR_DEMO_KEY": "review-key",
            "ELEVENLABS_API_KEY": "sk_fixture",
            "ELEVENLABS_AGENT_ID": "agent_fixture",
        }))
        from main import app
        memory_engine.initialize_database()
        session_access._counts.clear()
        self.client = self.enterContext(TestClient(app, base_url="http://localhost"))
        self.operator = {"X-Operator-Key": "review-key"}

    def new_session(self, headers=None, json=None):
        response = self.client.post("/session", json=json or {}, headers=headers)
        self.assertEqual(response.status_code, 200, response.text)
        session = response.json()
        return session["id"], {"X-AIRA-Session": session["token"]}

    def test_case_follow_up_and_resolution(self):
        session_id, owner = self.new_session()
        _, another_visitor = self.new_session()
        first = {"intent": "rescheduling", "language": "hindi", "preferred_date": "रविवार"}
        second = {**first, "booking_reference": "AIRA-42", "preferred_time": "सुबह"}
        with patch("ai_engine.extract_intent", side_effect=(first, second)):
            reply = self.client.post("/chat", headers=owner, json={"message": "रविवार को ले जाएँ"}).json()["reply"]
            reference = next(value for value in reply.split() if value.startswith("AR-"))
            follow_up = self.client.post("/chat", headers=owner, json={"message": "AIRA-42 सुबह"}).json()["reply"]
        self.assertIn(reference, follow_up)
        self.assertNotIn("बुकिंग नंबर मिलने पर", follow_up)
        self.assertEqual(self.client.get(f"/history/{session_id}", headers=another_visitor).status_code, 404)
        self.assertEqual(self.client.get(f"/cases/{reference}", headers=another_visitor).status_code, 404)
        self.assertEqual(len(self.client.get(f"/history/{session_id}", headers=owner).json()["messages"]), 4)

        queue = self.client.get("/operator/enquiries", headers=self.operator).json()["enquiries"]
        self.assertEqual(len(queue), 1)
        self.assertEqual(queue[0]["case_reference"], reference)
        self.assertEqual(queue[0]["booking_reference"], "AIRA-42")
        self.assertEqual(self.client.get("/operator/summary", headers=self.operator).json()["review_enquiries"], 1)
        url = f"/operator/enquiries/{queue[0]['id']}/resolve"
        self.assertEqual(self.client.post(url, headers=self.operator, json={"note": "Internal note"}).status_code, 200)
        self.assertEqual(self.client.post(url, headers=self.operator, json={"note": "Duplicate"}).status_code, 409)
        case = self.client.get(f"/cases/{reference}", headers=owner).json()
        self.assertEqual(case["status"], "resolved")
        self.assertNotIn("resolution_note", case)
        self.assertEqual(self.client.get("/operator/summary", headers=self.operator).json()["review_enquiries"], 0)

    def test_reset_starts_fresh_without_deleting_existing_requests(self):
        with patch.dict(os.environ, {"AIRA_DEMO_ACCESS_KEY": "visitor-key"}):
            session_id, owner = self.new_session({"X-Demo-Key": "visitor-key"})
            contact = self.client.put("/session/contact", headers=owner,
                                       json={"customer_name": "Test Visitor", "phone": "+919876543210"})
            self.assertEqual(contact.status_code, 200, contact.text)
            with patch("ai_engine.extract_intent", return_value={
                "intent": "human_support", "language": "english", "requires_human": True,
            }):
                reply = self.client.post("/chat", headers=owner,
                                         json={"message": "Talk to an operator"}).json()["reply"]
            reference = next(part for part in reply.split() if part.startswith("AR-"))

            self.assertEqual(self.client.post("/session/reset").status_code, 401)
            response = self.client.post("/session/reset", headers=owner)
            self.assertEqual(response.status_code, 200, response.text)
            fresh_id = response.json()["id"]
            fresh = {"X-AIRA-Session": response.json()["token"]}
            self.assertNotEqual(fresh_id, session_id)
            history = self.client.get(f"/history/{fresh_id}", headers=fresh)
            self.assertEqual(history.json(), {"messages": [], "has_contact": True})
            self.assertEqual(self.client.get(f"/history/{session_id}", headers=fresh).status_code, 404)
            self.assertEqual(self.client.get(f"/cases/{reference}", headers=owner).status_code, 200)
            queue = self.client.get("/operator/enquiries", headers=self.operator).json()["enquiries"]
            self.assertEqual(queue[0]["case_reference"], reference)

    def test_gate_rejects_old_sessions_and_protects_credits(self):
        _, local_session = self.new_session()
        self.assertEqual(self.client.get("/voice/token").status_code, 401)
        self.assertEqual(self.client.post("/chat", json={"message": "Hello"}).status_code, 401)
        with patch.dict(os.environ, {"AIRA_DEMO_ACCESS_KEY": "visitor-key"}):
            self.assertEqual(self.client.post("/session", json={}).status_code, 401)
            self.assertEqual(self.client.get("/voice/token", headers=local_session).status_code, 401)
            _, visitor = self.new_session({"X-Demo-Key": "visitor-key"})
            with patch("main.httpx.get") as upstream:
                upstream.return_value.json.return_value = {"token": "mock-token"}
                for _ in range(6):
                    self.assertEqual(self.client.get("/voice/token", headers=visitor).status_code, 200)
                self.assertEqual(self.client.get("/voice/token", headers=visitor).status_code, 429)
                self.assertEqual(upstream.call_count, 6)

    def test_signed_voice_url_uses_session_and_stays_out_of_cache(self):
        url = "wss://api.elevenlabs.io/v1/convai/conversation?conversation_signature=fixture"
        path = "/voice/token?transport=websocket"
        self.assertEqual(self.client.get(path).status_code, 401)
        _, visitor = self.new_session()
        with patch("main.httpx.get") as upstream:
            upstream.return_value.json.return_value = {"signed_url": url}
            response = self.client.get(path, headers=visitor)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), {"signed_url": url})
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            self.assertTrue(upstream.call_args.args[0].endswith("/get-signed-url"))
            upstream.return_value.json.return_value = {"signed_url": "https://example.invalid"}
            self.assertEqual(self.client.get(path, headers=visitor).status_code, 502)

    def test_public_demo_sessions(self):
        with patch.dict(os.environ, {"AIRA_DEMO_ACCESS_KEY": "existing-key"}):
            existing_id, existing = self.new_session({"X-Demo-Key": "existing-key"})
            with patch.dict(os.environ, {"AIRA_PUBLIC_DEMO": "true"}):
                fresh_id, fresh = self.new_session(json={"legacy_session_id": existing_id})
                self.assertNotEqual(existing_id, fresh_id)
                self.assertEqual(self.client.get(f"/history/{existing_id}", headers=existing).status_code, 200)
                self.assertEqual(self.client.get(f"/history/{existing_id}", headers=fresh).status_code, 404)
                self.assertNotEqual(self.client.get("/operator/summary").status_code, 200)

    def test_restores_legacy_local_history_once(self):
        from uuid import uuid4

        legacy = str(uuid4())
        memory_engine.save_conversation(legacy, "Can we go rafting?", "Let’s check.", "information")
        session_id, owner = self.new_session(json={"legacy_session_id": legacy})
        self.assertEqual(session_id, legacy)
        history = self.client.get(f"/history/{session_id}", headers=owner)
        self.assertEqual(history.json()["messages"][0]["text"], "Can we go rafting?")
        self.assertEqual(self.client.post("/session", json={"legacy_session_id": legacy}).status_code, 409)

    def test_hindi_quote_keeps_price_and_translates_labels(self):
        from decision_engine import make_decision

        reply = make_decision({"intent": "price", "language": "hindi",
                               "activity_id": "rafting", "group_size": 6,
                               "multiple_participants": True})["reply"]
        self.assertIn("₹4,800", reply)
        self.assertIn("कुल डेमो कीमत", reply)
        self.assertNotIn("Group size", reply)

    def test_operator_directory_across_activities_and_named_followup(self):
        from datetime import datetime
        from date_preferences import KOLKATA

        _, owner = self.new_session()

        def ask(message):
            response = self.client.post("/chat", headers=owner, json={"message": message})
            self.assertEqual(response.status_code, 200, response.text)
            return response.json()["reply"]

        with (patch("intent_engine.get_client", side_effect=RuntimeError("Offline")),
              patch("decision_engine.local_now", return_value=datetime(2026, 12, 7, 10, tzinfo=KOLKATA)),
              self.assertLogs(level="ERROR")):
            full = ask("Show me operators for all activities with their addresses and slots")
            self.assertIn("Fictional demo operator directory", full)
            for name in ("RapidQuest Adventures", "Riverbend Paddlers", "Cliffline Bungee",
                         "Canyon Spring Adventures", "RidgeGlide Tandems", "Skymeadow Paragliding"):
                self.assertIn(name, full)
            self.assertEqual(full.count("Demo address:"), 6)
            self.assertIn("08:30 AM", full)

            selected = ask("Show operators for rafting and paragliding")
            self.assertIn("Riverbend Paddlers", selected)
            self.assertIn("Skymeadow Paragliding", selected)
            self.assertNotIn("Cliffline Bungee", selected)

            named = ask("What slots does Riverbend have tomorrow for 7 people?")
            self.assertIn("Tue, 8 Dec 2026: 08:30 AM (8 seats) IST", named)
            self.assertNotIn("10:30 AM", named)
            self.assertNotIn("RapidQuest", named)

            followup = ask("What about Wednesday?")
            self.assertIn("Riverbend Paddlers", followup)
            self.assertIn("No matching demo slots", followup)
            self.assertIn("₹3,500", ask("How much is bungee jumping?"))

            hindi = ask("पैराग्लाइडिंग ऑपरेटरों के पते और स्लॉट बताएं")
            self.assertIn("काल्पनिक डेमो ऑपरेटर सूची", hindi)
            self.assertIn("RidgeGlide Tandems", hindi)
            self.assertNotIn("Cliffline Bungee", hindi)

        rows = self.client.get("/operator/enquiries", headers=self.operator).json()["enquiries"]
        self.assertEqual(rows[0]["intent"], "operator_directory")
        self.assertEqual(rows[-1]["intent"], "operator_directory")

    def test_chat_greeting_and_catalog_during_model_outage(self):
        _, owner = self.new_session()
        with patch("intent_engine.get_client", side_effect=RuntimeError("Model unavailable")) as model:
            for message, expected in [("Hii!", "How can I help?"), ("नमस्ते।", "कैसे मदद करूँ?")]:
                response = self.client.post("/chat", headers=owner, json={"message": message})
                self.assertEqual(response.status_code, 200)
                self.assertIn(expected, response.json()["reply"])
            model.assert_not_called()

            with self.assertLogs(level="ERROR"):
                catalog = self.client.post("/chat", headers=owner, json={"message": "What adventures do you offer?"})
            self.assertEqual(catalog.status_code, 200)
            self.assertIn("River Rafting", catalog.json()["reply"])


if __name__ == "__main__":
    unittest.main()
