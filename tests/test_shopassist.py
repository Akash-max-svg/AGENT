import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import agent
import db
import generate_data
import tools
from groq import APIError


class ShopAssistTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_path = db.DB_PATH
        self.original_generator_db_path = generate_data.DB_PATH
        db.DB_PATH = Path(self.temp_dir.name) / "nested" / "shopassist.db"
        generate_data.DB_PATH = db.DB_PATH
        db.init_db()

    def tearDown(self):
        db.DB_PATH = self.original_db_path
        generate_data.DB_PATH = self.original_generator_db_path
        self.temp_dir.cleanup()

    def test_seed_is_additive_repeatable_and_creates_searchable_tickets(self):
        with db.transaction() as conn:
            conn.execute(
                "INSERT INTO customers (customer_id, name, email) VALUES (?, ?, ?)",
                ("C0001", "Existing Customer", "existing@example.com"),
            )
        with contextlib.redirect_stdout(io.StringIO()):
            generate_data.main()

        existing_customer = db.query_one(
            "SELECT name FROM customers WHERE customer_id = ?", ("C0001",)
        )
        before = {
            table: db.query_one(f"SELECT COUNT(*) AS count FROM {table}")["count"]
            for table in ("customers", "orders", "order_items", "tickets")
        }

        with contextlib.redirect_stdout(io.StringIO()):
            generate_data.main()

        after = {
            table: db.query_one(f"SELECT COUNT(*) AS count FROM {table}")["count"]
            for table in before
        }
        self.assertEqual(after, before)
        self.assertEqual(existing_customer["name"], "Existing Customer")
        self.assertNotIn("error", tools.get_ticket("T00042"))
        self.assertEqual(tools.get_ticket("T99999")["error"], "Ticket T99999 not found.")
        self.assertFalse(generate_data.seed_if_empty())

    def test_first_start_seeds_three_hundred_tickets_once(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(generate_data.seed_if_empty())

        self.assertEqual(db.query_one("SELECT COUNT(*) AS count FROM tickets")["count"], 300)
        for ticket_id in ("T00010", "T00042", "T00300"):
            row = db.query_one(
                "SELECT ticket_id FROM tickets WHERE ticket_id = ?", (ticket_id,)
            )
            self.assertEqual(row["ticket_id"], ticket_id)

        counts_before = {
            table: db.query_one(f"SELECT COUNT(*) AS count FROM {table}")["count"]
            for table in ("customers", "orders", "order_items", "tickets")
        }
        self.assertFalse(generate_data.seed_if_empty())
        counts_after = {
            table: db.query_one(f"SELECT COUNT(*) AS count FROM {table}")["count"]
            for table in counts_before
        }
        self.assertEqual(counts_after, counts_before)

        with patch("agent.run_turn", return_value="Ticket handled."):
            reply = agent.ticket_reply("T00042")
        self.assertIsInstance(reply, str)
        self.assertNotIn("ticket t00042 not found", reply.lower())
        self.assertEqual(agent.ticket_reply("T99999"), "Ticket T99999 not found.")

    def test_feedback_requires_matching_email_and_integer_rating(self):
        with contextlib.redirect_stdout(io.StringIO()):
            generate_data.main()
        order = db.query_one(
            "SELECT o.order_id, c.email FROM orders o "
            "JOIN customers c ON c.customer_id = o.customer_id "
            "WHERE o.status IN ('delivered', 'returned', 'cancelled') LIMIT 1"
        )
        rejected = tools.add_feedback(order["order_id"], "wrong@example.com", 5)
        self.assertIn("does not match", rejected["error"])
        self.assertIn("whole number", tools.add_feedback(order["order_id"], order["email"], 4.5)["error"])
        accepted = tools.add_feedback(order["order_id"], order["email"], 5)
        self.assertTrue(accepted["success"])
        self.assertEqual(
            tools.run_tool("add_feedback", [], ticket_id="T00042"),
            {"error": "Tool arguments must be a JSON object."},
        )

    def test_chat_greeting_creates_ticket_and_missing_key_is_clear(self):
        session = agent.ChatSession()
        with patch("agent.run_turn", side_effect=["Hello!", "Hello there!"]):
            first_reply = session.send("Hi")
            second_reply = session.send("Hello")
        self.assertIn("Hello!", first_reply)
        self.assertIn("Hello there!", second_reply)
        self.assertEqual(tools.get_ticket(session.ticket_id)["status"], "open")
        self.assertEqual(session.send("   "), "Please enter a message before sending.")

        missing_secrets = SimpleNamespace(get=Mock(side_effect=FileNotFoundError))
        with patch.object(agent, "_CLIENT", None), patch("agent.os.getenv", return_value=None), \
                patch.object(agent, "secrets", missing_secrets):
            with self.assertRaises(agent.AgentConfigurationError):
                agent._client()

    def test_api_and_malformed_tool_errors_are_user_safe(self):
        api_error = APIError.__new__(APIError)
        Exception.__init__(api_error, "simulated outage")
        with patch("agent._client", side_effect=api_error):
            self.assertEqual(
                agent.run_turn([]),
                "The AI service is temporarily unavailable. Please try again later.",
            )

        tool_call = SimpleNamespace(
            id="call-1",
            function=SimpleNamespace(name="lookup_order", arguments="[]"),
        )
        tool_response = SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=None, tool_calls=[tool_call]))]
        )
        final_response = SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="Done.", tool_calls=None))]
        )
        create = Mock(side_effect=[tool_response, final_response])
        client = SimpleNamespace(
            chat=SimpleNamespace(completions=SimpleNamespace(create=create))
        )
        messages = []
        with patch("agent._client", return_value=client):
            self.assertEqual(agent.run_turn(messages), "Done.")
        self.assertEqual(messages[-1]["content"], "Done.")
        self.assertIn("Tool arguments must be a JSON object.", messages[-2]["content"])


if __name__ == "__main__":
    unittest.main()
