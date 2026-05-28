import os
import tempfile
import unittest
from pathlib import Path

os.environ["GEMINI_API_KEY"] = "your_gemini_api_key_here"
os.environ["GOOGLE_API_KEY"] = "your_gemini_api_key_here"

import database
from agent import RuleBasedAgent, _detect_intent_with_confidence
from tools import add_to_fridge


class NluHarnessTest(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        database.DB_PATH = Path(self.tmpdir.name) / "room.db"
        database.init_db()
        self.agent = RuleBasedAgent()

    def tearDown(self):
        self.tmpdir.cleanup()

    def quantity(self, item):
        with database.get_conn() as conn:
            row = conn.execute("SELECT quantity FROM fridge WHERE item = ?", (item,)).fetchone()
        return None if row is None else row["quantity"]

    def test_ramen_ten_consumed_subtracts_ten(self):
        add_to_fridge("라면", 20, "개", 365)

        reply = self.agent.send("라면 10개 먹었어")

        self.assertIn("라면 10.0개 소비", reply)
        self.assertAlmostEqual(self.quantity("라면"), 10.0)

    def test_recipe_phrase_runs_recipe_instead_of_item_consume(self):
        add_to_fridge("계란", 5, "개", 365)
        add_to_fridge("밥", 3, "개", 365)
        add_to_fridge("양파", 2, "개", 365)

        reply = self.agent.send("배고픈데 계란 볶음밥 하나 먹을게")

        self.assertIn("계란 볶음밥 완성", reply)
        self.assertAlmostEqual(self.quantity("계란"), 3.0)
        self.assertAlmostEqual(self.quantity("밥"), 2.0)
        self.assertAlmostEqual(self.quantity("양파"), 1.5)

    def test_cleaning_recommendation_uses_cleaning_path(self):
        intent, confidence = _detect_intent_with_confidence("오늘 청소 추천해줘")
        reply = self.agent.send("오늘 청소 추천해줘")

        self.assertEqual(intent, "cleaning_suggest")
        self.assertGreaterEqual(confidence, 0.85)
        self.assertIn("청소 추천 순위", reply)
        self.assertNotIn("오늘의 추천 액션", reply)

    def test_korean_number_purchase_with_particle_adds_quantity(self):
        reply = self.agent.send("계란을 열 개 샀어")

        self.assertIn("계란", reply)
        self.assertAlmostEqual(self.quantity("계란"), 10.0)

    def test_todo_list_stays_on_rule_path(self):
        intent, confidence = _detect_intent_with_confidence("할 일 뭐 있어?")
        reply = self.agent.send("할 일 뭐 있어?")

        self.assertEqual(intent, "todo_list")
        self.assertGreaterEqual(confidence, 0.85)
        self.assertIn("할 일", reply)


if __name__ == "__main__":
    unittest.main()
