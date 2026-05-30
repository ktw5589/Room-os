import os
import sqlite3
import sys
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import database
import tools


class TestWebApiHarness(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:", check_same_thread=False)
        self.conn.row_factory = sqlite3.Row

        self.db_patch = patch("database.get_conn", return_value=self.conn)
        self.tools_patch = patch("tools.get_conn", return_value=self.conn)
        self.db_patch.start()
        self.tools_patch.start()

        database.init_db()

        import main

        self.main_patch = patch("main.get_conn", return_value=self.conn)
        self.main_patch.start()
        self.client = TestClient(main.app)

    def tearDown(self):
        self.main_patch.stop()
        self.tools_patch.stop()
        self.db_patch.stop()
        self.conn.close()

    def _fridge_quantity(self, item):
        row = self.conn.execute(
            "SELECT quantity FROM fridge WHERE item = ?",
            (item,),
        ).fetchone()
        return row["quantity"] if row else 0

    def test_home_page_contains_chat_and_sidebar_controls(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        html = response.text
        self.assertIn("ROOM-OS", html)
        self.assertIn("자취방 생활 도우미", html)
        self.assertNotIn("자취방 생활 에이전트", html)
        self.assertIn("id=\"fridge-status\"", html)
        self.assertIn("id=\"cleaning-status\"", html)
        self.assertIn("냉장고 비워줘", html)
        self.assertIn("냉장고 비우기", html)
        self.assertIn("전체 레시피 보여줘", html)
        self.assertIn("전체 레시피", html)
        self.assertIn("오늘 청소 추천해줘", html)
        self.assertIn("오늘의 추천", html)
        self.assertIn("sendMessage()", html)
        self.assertIn("refreshStatus()", html)

    def test_chat_api_updates_test_database_and_status_api_reads_it(self):
        chat_response = self.client.post(
            "/api/chat",
            json={"message": "계란 10개 샀어"},
        )

        self.assertEqual(chat_response.status_code, 200)
        self.assertIn("계란 10.0개 냉장고 입고", chat_response.json()["reply"])
        self.assertEqual(self._fridge_quantity("계란"), 10)

        status_response = self.client.get("/api/status")

        self.assertEqual(status_response.status_code, 200)
        self.assertIn("계란", status_response.json()["fridge"])

    def test_chat_api_handles_recipe_phrase_through_web_route(self):
        self.conn.execute(
            "INSERT INTO fridge (item, quantity, unit, expiry_date) VALUES (?, ?, ?, ?)",
            ("계란", 10, "개", "2099-01-01"),
        )
        self.conn.execute(
            "INSERT INTO fridge (item, quantity, unit, expiry_date) VALUES (?, ?, ?, ?)",
            ("밥", 5, "개", "2099-01-01"),
        )
        self.conn.execute(
            "INSERT INTO fridge (item, quantity, unit, expiry_date) VALUES (?, ?, ?, ?)",
            ("양파", 5, "개", "2099-01-01"),
        )
        self.conn.commit()

        response = self.client.post(
            "/api/chat",
            json={"message": "배고픈데 계란 볶음밥 하나 먹을게"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("계란 볶음밥 완성!", response.json()["reply"])
        self.assertLess(self._fridge_quantity("계란"), 10)

        row = self.conn.execute(
            "SELECT COUNT(*) AS count FROM meal_log WHERE meal = ?",
            ("계란 볶음밥",),
        ).fetchone()
        self.assertEqual(row["count"], 1)

    def test_notifications_api_uses_test_database(self):
        self.conn.execute(
            "INSERT INTO notifications (message) VALUES (?)",
            ("테스트 알림",),
        )
        self.conn.commit()

        response = self.client.get("/api/notifications")

        self.assertEqual(response.status_code, 200)
        notifications = response.json()["notifications"]
        self.assertEqual(len(notifications), 1)
        self.assertEqual(notifications[0]["message"], "테스트 알림")

        unread = self.conn.execute(
            "SELECT COUNT(*) AS count FROM notifications WHERE is_read = 0"
        ).fetchone()
        self.assertEqual(unread["count"], 0)

    def test_recipe_list_through_chat_api(self):
        response = self.client.post(
            "/api/chat",
            json={"message": "전체 레시피 보여줘"},
        )

        self.assertEqual(response.status_code, 200)
        reply = response.json()["reply"]
        self.assertIn("intent: recipe_list", reply)
        self.assertIn("전체 레시피 목록", reply)
        self.assertIn("계란 볶음밥", reply)
        self.assertIn("라면", reply)


if __name__ == "__main__":
    unittest.main()
