import unittest
import sqlite3
from unittest.mock import patch
from datetime import date, timedelta, datetime

# Adjust sys.path for module imports
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Import database and tools module here so they are loaded once
import database
import tools # Import tools directly now to access RECIPES etc.

# Do NOT import agent here, import it inside setUp

class TestNLUHarness(unittest.TestCase):

    def setUp(self):
        # Create an in-memory SQLite database connection for each test
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        
        # Patch tools.get_conn directly as this is what agent functions will call
        self.get_conn_patch = patch('tools.get_conn', return_value=self.conn)
        self.mock_get_conn_tools = self.get_conn_patch.start()

        # Use a context manager to patch database.get_conn specifically for init_db()
        # This ensures database.init_db() uses the in-memory connection
        with patch('database.get_conn', return_value=self.conn):
            # Aggressive cleanup: drop all tables before init_db() to ensure a clean state
            cursor = self.conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
            tables = cursor.fetchall()
            for table in tables:
                if table[0] != 'sqlite_sequence': # Skip sqlite_sequence table
                    self.conn.execute(f"DROP TABLE IF EXISTS {table[0]}")
            self.conn.commit()

            database.init_db() # This will use the in-memory connection via the patched database.get_conn
        
        # Import RuleBasedAgent after tools.get_conn is patched
        # This ensures agent.py and its imported tools use the mocked connection
        from agent import RuleBasedAgent
        self.agent = RuleBasedAgent()

    def tearDown(self):
        # Stop the patch for tools.get_conn
        self.get_conn_patch.stop()
        self.conn.close()

    def _add_fridge_item(self, item, quantity, unit="개", expiry_days=7):
        expiry = (date.today() + timedelta(days=expiry_days)).isoformat()
        self.conn.execute("INSERT INTO fridge (item, quantity, unit, expiry_date) VALUES (?, ?, ?, ?)",
                          (item, quantity, unit, expiry))
        self.conn.commit()

    def _get_fridge_quantity(self, item):
        row = self.conn.execute("SELECT quantity FROM fridge WHERE item = ?", (item,)).fetchone()
        return row["quantity"] if row else 0

    def _add_cleaning_log(self, room, cleaned_date=""):
        dt = f"{cleaned_date} 12:00:00" if cleaned_date else datetime.now().isoformat(timespec="seconds")
        self.conn.execute("INSERT INTO cleaning_log (room, cleaned_at) VALUES (?, ?)", (room, dt))
        self.conn.commit()
    
    def _add_todo(self, task, due_date="", done=0):
        self.conn.execute("INSERT INTO todos (task, due_date, done) VALUES (?, ?, ?)", (task, due_date, done))
        self.conn.commit()

    def _add_expense_log(self, description, amount, category="기타"):
        self.conn.execute("INSERT INTO expenses (description, amount, category) VALUES (?, ?, ?)", (description, amount, category))
        self.conn.commit()

    def _add_sleep_log(self, hours, quality="보통"):
        self.conn.execute("INSERT INTO sleep_log (hours, quality) VALUES (?, ?)", (hours, quality))
        self.conn.commit()

    def _add_meal_log(self, meal, calories):
        self.conn.execute("INSERT INTO meal_log (meal, calories) VALUES (?, ?)", (meal, calories))
        self.conn.commit()

    def _get_meal_log_count(self, meal_name):
        row = self.conn.execute("SELECT COUNT(*) as count FROM meal_log WHERE meal = ?", (meal_name,)).fetchone()
        return row["count"] if row else 0

    def _get_todo_count(self, done=0):
        row = self.conn.execute("SELECT COUNT(*) as count FROM todos WHERE done = ?", (done,)).fetchone()
        return row["count"] if row else 0
    
    def _get_expense_summary_total(self, period="monthly"):
        today = date.today()
        if period == "weekly":
            start = (today - timedelta(days=7)).isoformat()
        else:
            start = today.replace(day=1).isoformat()
        row = self.conn.execute("SELECT SUM(amount) as total FROM expenses WHERE date(logged_at) >= ?", (start,)).fetchone()
        return row["total"] if row and row["total"] else 0
    
    def _get_sleep_log_count(self):
        row = self.conn.execute("SELECT COUNT(*) as count FROM sleep_log").fetchone()
        return row["count"] if row else 0

    def _get_exercise_log_count(self):
        row = self.conn.execute("SELECT COUNT(*) as count FROM exercises").fetchone()
        return row["count"] if row else 0

    def _get_cleaning_log_count(self, room):
        row = self.conn.execute("SELECT COUNT(*) as count FROM cleaning_log WHERE room = ?", (room,)).fetchone()
        return row["count"] if row else 0

    # Helper to check for LLM fallback message
    def _assert_no_llm_fallback(self, response):
        self.assertNotIn("LLM fallback으로 넘길 수 있는 문장이지만", response)

    # 1. 라면 10개 먹었어 → 라면 10개 차감
    def test_consume_ramen_existing(self):
        self._add_fridge_item("라면", 20)
        initial_ramen_qty = self._get_fridge_quantity("라면")
        
        response = self.agent.send("라면 10개 먹었어")
        
        self._assert_no_llm_fallback(response)
        self.assertIn("라면 10.0개 소비", response)
        self.assertEqual(self._get_fridge_quantity("라면"), initial_ramen_qty - 10)
        self.assertGreater(self._get_meal_log_count("라면"), 0)

    def test_reject_unrealistic_recipe_quantity(self):
        self._add_fridge_item("계란", 10)
        initial_egg_qty = self._get_fridge_quantity("계란")

        response = self.agent.send("계란 후라이 250000102개 먹었어")

        self._assert_no_llm_fallback(response)
        self.assertIn("Guardrail로 차단됨", response)
        self.assertIn("수량이 너무 커서 자동 처리하지 않았어요", response)
        self.assertEqual(self._get_fridge_quantity("계란"), initial_egg_qty)
        self.assertEqual(self._get_meal_log_count("계란 후라이"), 0)

    def test_clear_fridge_removes_all_inventory(self):
        self._add_fridge_item("계란", 10)
        self._add_fridge_item("라면", 3)

        response = self.agent.send("냉장고 비워줘")

        self._assert_no_llm_fallback(response)
        self.assertIn("intent: fridge_clear", response)
        self.assertIn("냉장고를 비웠습니다", response)
        count = self.conn.execute("SELECT COUNT(*) AS count FROM fridge").fetchone()["count"]
        self.assertEqual(count, 0)

    # 2. 배고픈데 계란 볶음밥 하나 먹을게 → 계란 볶음밥 레시피 실행
    def test_cook_egg_fried_rice_existing(self):
        # Ensure enough ingredients
        self._add_fridge_item("계란", 10)
        self._add_fridge_item("밥", 5)
        self._add_fridge_item("양파", 5)

        initial_egg_qty = self._get_fridge_quantity("계란")
        initial_rice_qty = self._get_fridge_quantity("밥")
        initial_onion_qty = self._get_fridge_quantity("양파")

        response = self.agent.send("배고픈데 계란 볶음밥 하나 먹을게")
        
        expected_egg_usage = tools.RECIPES["계란 볶음밥"]["계란"]
        expected_rice_usage = tools.RECIPES["계란 볶음밥"]["밥"]
        expected_onion_usage = tools.RECIPES["계란 볶음밥"]["양파"]
        expected_calories = tools.RECIPE_CALORIES["계란 볶음밥"]

        self._assert_no_llm_fallback(response)
        self.assertIn("계란 볶음밥 완성!", response)
        self.assertIn(f"칼로리: {expected_calories}kcal 기록됨", response)
        
        self.assertEqual(self._get_fridge_quantity("계란"), initial_egg_qty - expected_egg_usage)
        self.assertEqual(self._get_fridge_quantity("밥"), initial_rice_qty - expected_rice_usage)
        self.assertEqual(self._get_fridge_quantity("양파"), initial_onion_qty - expected_onion_usage)
        self.assertGreater(self._get_meal_log_count("계란 볶음밥"), 0)

    # 3. 오늘 청소 추천해줘 → 청소 추천 순위 출력
    def test_suggest_cleaning_existing(self):
        # Log some cleaning activities to get a meaningful suggestion
        self._add_cleaning_log("방", (date.today() - timedelta(days=10)).isoformat()) # overdue by 3 days (interval 7)
        self._add_cleaning_log("화장실", (date.today() - timedelta(days=2)).isoformat()) # not overdue (interval 5)
        self._add_cleaning_log("거실", (date.today() - timedelta(days=15)).isoformat()) # overdue by 5 days (interval 10)

        response = self.agent.send("오늘 청소 추천해줘")
        
        self._assert_no_llm_fallback(response)
        self.assertIn("청소 추천 순위", response)
        
        self.assertIn("🔴 거실", response) # 15 days ago, interval 10 -> overdue by 5
        self.assertIn("🔴 방", response) # 10 days ago, interval 7 -> overdue by 3
        self.assertIn("🟢 화장실", response) # 2 days ago, interval 5 -> not overdue, but green based on current logic

    # 4. 계란을 열 개 샀어 → 계란 10개 추가
    def test_purchase_eggs_kor_num_and_verb(self):
        initial_egg_qty = self._get_fridge_quantity("계란")
        
        response = self.agent.send("계란을 열 개 샀어")
        
        self._assert_no_llm_fallback(response)
        self.assertIn("계란 10.0개 냉장고 입고", response)
        self.assertEqual(self._get_fridge_quantity("계란"), initial_egg_qty + 10)

    # 5. 할 일 뭐 있어? → 할 일 목록 출력
    def test_todo_list_existing(self):
        # Add some todos
        self._add_todo("빨래하기", (date.today() + timedelta(days=1)).isoformat())
        self._add_todo("장보기", (date.today() - timedelta(days=1)).isoformat()) # overdue
        self._add_todo("운동하기", done=1) # completed
        self._add_todo("코드리뷰 하기", done=0)

        response = self.agent.send("할 일 뭐 있어?")
        
        self._assert_no_llm_fallback(response)
        self.assertIn("📝 할 일 목록", response)
        self.assertIn("☐ 빨래하기", response)
        self.assertIn("☐ 장보기", response)
        self.assertIn("⚠️ 기한 초과!", response) # for 장보기
        self.assertIn("☐ 코드리뷰 하기", response)
        self.assertIn("✅ 완료: 운동하기", response)
        self.assertEqual(self._get_todo_count(done=0), 3) # 빨래하기, 장보기, 코드리뷰 하기
        self.assertEqual(self._get_todo_count(done=1), 1) # 운동하기


    # --- New Test Cases (from previous turn) ---

    # 1. 계란 열개 샀어 → 계란 10개 추가 (Variations on 4)
    def test_purchase_eggs_kor_num_no_spacing(self):
        initial_egg_qty = self._get_fridge_quantity("계란")
        response = self.agent.send("계란 열개 샀어")
        self._assert_no_llm_fallback(response)
        self.assertIn("계란 10.0개 냉장고 입고", response)
        self.assertEqual(self._get_fridge_quantity("계란"), initial_egg_qty + 10)

    # 2. 계란 열 개 사왔어 → 계란 10개 추가
    def test_purchase_eggs_kor_num_different_verb(self):
        initial_egg_qty = self._get_fridge_quantity("계란")
        response = self.agent.send("계란 열 개 사왔어")
        self._assert_no_llm_fallback(response)
        self.assertIn("계란 10.0개 냉장고 입고", response)
        self.assertEqual(self._get_fridge_quantity("계란"), initial_egg_qty + 10)

    # 3. 라면을 3개 먹었어 → 라면 3개 차감
    def test_consume_ramen_num_particle(self):
        self._add_fridge_item("라면", 10)
        initial_ramen_qty = self._get_fridge_quantity("라면")
        response = self.agent.send("라면을 3개 먹었어")
        self._assert_no_llm_fallback(response)
        self.assertIn("라면 3.0개 소비", response)
        self.assertEqual(self._get_fridge_quantity("라면"), initial_ramen_qty - 3)
        self.assertGreater(self._get_meal_log_count("라면"), 0)

    # 4. 라면 세 개 먹었어 → 라면 3개 차감
    def test_consume_ramen_kor_num(self):
        self._add_fridge_item("라면", 10)
        initial_ramen_qty = self._get_fridge_quantity("라면")
        response = self.agent.send("라면 세 개 먹었어")
        self._assert_no_llm_fallback(response)
        self.assertIn("라면 3.0개 소비", response)
        self.assertEqual(self._get_fridge_quantity("라면"), initial_ramen_qty - 3)
        self.assertGreater(self._get_meal_log_count("라면"), 0)

    # 5. 김치 볶음밥 먹을게 → 김치 볶음밥 레시피 실행
    def test_cook_kimchi_fried_rice_will_eat(self):
        self._add_fridge_item("김치", 5)
        self._add_fridge_item("밥", 5)
        self._add_fridge_item("계란", 5)
        initial_kimchi_qty = self._get_fridge_quantity("김치")
        
        response = self.agent.send("김치 볶음밥 먹을게")
        
        expected_kimchi_usage = tools.RECIPES["김치 볶음밥"]["김치"]
        expected_calories = tools.RECIPE_CALORIES["김치 볶음밥"]
        
        self._assert_no_llm_fallback(response)
        self.assertIn("김치 볶음밥 완성!", response)
        self.assertIn(f"칼로리: {expected_calories}kcal 기록됨", response)
        self.assertEqual(self._get_fridge_quantity("김치"), initial_kimchi_qty - expected_kimchi_usage)
        self.assertGreater(self._get_meal_log_count("김치 볶음밥"), 0)

    # 6. 화장실 청소했어 → 화장실 청소 기록
    def test_log_cleaning_bathroom(self):
        initial_cleaning_count = self._get_cleaning_log_count("화장실")
        response = self.agent.send("화장실 청소했어")
        self._assert_no_llm_fallback(response)
        self.assertIn("✅ 화장실 청소 기록 (오늘)", response)
        self.assertEqual(self._get_cleaning_log_count("화장실"), initial_cleaning_count + 1)

    # 7. 어제 방 청소했어 → 어제 날짜로 방 청소 기록
    def test_log_cleaning_room_yesterday(self):
        initial_cleaning_count = self._get_cleaning_log_count("방")
        yesterday_iso = (date.today() - timedelta(days=1)).isoformat()
        response = self.agent.send("어제 방 청소했어")
        self._assert_no_llm_fallback(response)
        self.assertIn(f"✅ 방 청소 기록 ({yesterday_iso})", response)
        self.assertEqual(self._get_cleaning_log_count("방"), initial_cleaning_count + 1)
        # Verify the date in DB
        last_cleaning_date = self.conn.execute("SELECT date(cleaned_at) FROM cleaning_log WHERE room = '방' ORDER BY cleaned_at DESC LIMIT 1").fetchone()[0]
        self.assertEqual(last_cleaning_date, yesterday_iso)

    # 8. 오늘 12000원 식비로 썼어 → 식비 지출 12000원 기록
    def test_add_expense_food(self):
        initial_expense_total = self._get_expense_summary_total()
        response = self.agent.send("오늘 12000원 식비로 썼어")
        self._assert_no_llm_fallback(response)
        # The description parsing in agent.py#L592 is general. We just need to ensure category is correct.
        self.assertIn("12,000원 [식비] 기록", response)
        self.assertEqual(self._get_expense_summary_total(), initial_expense_total + 12000)
        self.assertEqual(self.conn.execute("SELECT category FROM expenses WHERE amount = 12000").fetchone()["category"], "식비")

    # 9. 오늘 7시간 잤어 → 수면 7시간 기록
    def test_log_sleep_hours(self):
        initial_sleep_count = self._get_sleep_log_count()
        response = self.agent.send("오늘 7시간 잤어")
        self._assert_no_llm_fallback(response)
        self.assertIn("수면 7.0시간 [보통] 기록", response)
        self.assertEqual(self._get_sleep_log_count(), initial_sleep_count + 1)
        self.assertEqual(self.conn.execute("SELECT hours FROM sleep_log ORDER BY logged_at DESC LIMIT 1").fetchone()["hours"], 7.0)

    # 10. 내 수면이랑 식비를 같이 보고 조언해줘 → 앱이 죽지 않고 fallback 또는 추천 응답
    @patch('agent.RuleBasedAgent._llm_fallback_placeholder') # Patch the method directly
    def test_ambiguous_request_llm_fallback(self, mock_llm_fallback_placeholder):
        # Configure the mock to return a simulated LLM response
        mock_llm_fallback_placeholder.return_value = "LLM이 수면과 식비에 대한 조언을 생성했습니다."

        response = self.agent.send("내 수면이랑 식비를 같이 보고 조언해줘")
        
        # This should trigger the LLM fallback path due to ambiguity and low confidence
        self.assertIn("LLM이 수면과 식비에 대한 조언을 생성했습니다.", response)
        mock_llm_fallback_placeholder.assert_called_once()

    # --- New Compound Test Cases ---

    # 1. 계란 10개 사고 라면 2개 먹었어 → 계란 +10, 라면 -2
    def test_compound_purchase_and_consume(self):
        self._add_fridge_item("라면", 5)
        initial_egg_qty = self._get_fridge_quantity("계란")
        initial_ramen_qty = self._get_fridge_quantity("라면")

        response = self.agent.send("계란 10개 사고 라면 2개 먹었어")

        self._assert_no_llm_fallback(response)
        self.assertIn("계란 10.0개", response)
        self.assertIn("라면 2.0개 소비", response)
        self.assertEqual(self._get_fridge_quantity("계란"), initial_egg_qty + 10)
        self.assertEqual(self._get_fridge_quantity("라면"), initial_ramen_qty - 2)

    # 2. 라면 2개랑 계란 3개 먹었어 → 라면 -2, 계란 -3
    def test_compound_consume_multiple_items(self):
        self._add_fridge_item("라면", 5)
        self._add_fridge_item("계란", 5)
        initial_ramen_qty = self._get_fridge_quantity("라면")
        initial_egg_qty = self._get_fridge_quantity("계란")

        response = self.agent.send("라면 2개랑 계란 3개 먹었어")

        self._assert_no_llm_fallback(response)
        self.assertIn("라면 2.0개 소비", response)
        self.assertIn("계란 3.0개 소비", response)
        self.assertNotIn("랑 계란", response)
        self.assertEqual(self._get_fridge_quantity("라면"), initial_ramen_qty - 2)
        self.assertEqual(self._get_fridge_quantity("계란"), initial_egg_qty - 3)

    # 3. 오늘 방 청소했고 12000원 식비로 썼어 → 방 청소 기록 + 식비 지출 12000원
    def test_compound_cleaning_and_expense(self):
        initial_cleaning_count = self._get_cleaning_log_count("방")
        initial_expense_total = self._get_expense_summary_total()

        response = self.agent.send("오늘 방 청소했고 12000원 식비로 썼어")
        
        self._assert_no_llm_fallback(response)
        self.assertIn("방 청소 기록", response)
        self.assertIn("12,000원", response)
        self.assertEqual(self._get_cleaning_log_count("방"), initial_cleaning_count + 1)
        self.assertEqual(self._get_expense_summary_total(), initial_expense_total + 12000)

    # 4. 계란이랑 우유 샀어 → 수량이 없으면 각각 1개 추가 또는 명확한 안내
    def test_purchase_multiple_items_without_quantity(self):
        initial_egg_qty = self._get_fridge_quantity("계란")
        initial_milk_qty = self._get_fridge_quantity("우유")

        response = self.agent.send("계란이랑 우유 샀어")

        # Expect default quantity of 1 for each item if parsed successfully
        self._assert_no_llm_fallback(response)
        self.assertIn("계란 1.0개 냉장고 입고", response)
        self.assertIn("우유 1.0개 냉장고 입고", response)
        self.assertEqual(self._get_fridge_quantity("계란"), initial_egg_qty + 1)
        self.assertEqual(self._get_fridge_quantity("우유"), initial_milk_qty + 1)

    # 5. 내일 도서관 가야 해 → 할 일 추가, due_date 내일
    def test_todo_due_tomorrow(self):
        initial_todo_count = self._get_todo_count(done=0)
        tomorrow_iso = (date.today() + timedelta(days=1)).isoformat()
        response = self.agent.send("내일 도서관 가야 해")

        self._assert_no_llm_fallback(response)
        self.assertIn("'도서관' (기한: ", response)
        self.assertIn(tomorrow_iso, response) # Verify tomorrow's date
        self.assertEqual(self._get_todo_count(done=0), initial_todo_count + 1)
        last_todo_date = self.conn.execute("SELECT due_date FROM todos WHERE task = '도서관' ORDER BY created_at DESC LIMIT 1").fetchone()[0]
        self.assertEqual(last_todo_date, tomorrow_iso)

    # 6. 모레까지 과제 해야 해 → 할 일 추가, due_date 모레
    def test_todo_due_day_after_tomorrow(self):
        initial_todo_count = self._get_todo_count(done=0)
        day_after_tomorrow_iso = (date.today() + timedelta(days=2)).isoformat()
        response = self.agent.send("모레까지 과제 해야 해")

        self._assert_no_llm_fallback(response)
        self.assertIn("'과제' (기한: ", response)
        self.assertIn(day_after_tomorrow_iso, response) # Verify day after tomorrow's date
        self.assertEqual(self._get_todo_count(done=0), initial_todo_count + 1)
        last_todo_date = self.conn.execute("SELECT due_date FROM todos WHERE task = '과제' ORDER BY created_at DESC LIMIT 1").fetchone()[0]
        self.assertEqual(last_todo_date, day_after_tomorrow_iso)

    def test_calorie_aware_dinner_recommendation(self):
        self._add_fridge_item("계란", 10)
        self._add_fridge_item("밥", 5)
        self._add_fridge_item("양파", 5)
        self._add_fridge_item("김치", 5)
        self._add_fridge_item("라면", 5)
        self._add_meal_log("라면", 3000)

        response = self.agent.send("칼로리를 고려해서 저녁메뉴를 추천해봐")

        self._assert_no_llm_fallback(response)
        self.assertIn("칼로리 고려 저녁 추천", response)
        self.assertIn("가벼운", response)
        self.assertNotEqual(response.splitlines()[0], "🔥 오늘 칼로리")

    def test_greeting_is_handled_without_llm_fallback(self):
        for message in ["안녕", "좋은 아침이야", "굿모닝"]:
            with self.subTest(message=message):
                response = self.agent.send(message)

                self._assert_no_llm_fallback(response)
                self.assertIn("confidence: 0.85", response)
                self.assertIn("Rule-Based 기능으로 처리됨", response)
                self.assertIn("기능으로 처리됨", response)
                self.assertIn("안녕하세요", response)
                self.assertIn("무엇을 도와드릴까요", response)

    def test_buy_ramen_then_eat_with_price_in_one_sentence(self):
        initial_ramen_qty = self._get_fridge_quantity("라면")
        initial_expense_total = self._get_expense_summary_total()

        response = self.agent.send("500원 주고 라면 한개 사서 지금 끓여먹었어")

        self._assert_no_llm_fallback(response)
        self.assertIn("intent: compound", response)
        self.assertIn("기능으로 처리됨", response)
        self.assertIn("500원", response)
        self.assertIn("라면 1.0개 냉장고 입고", response)
        self.assertIn("라면 1.0개 소비", response)
        self.assertEqual(self._get_fridge_quantity("라면"), initial_ramen_qty)
        self.assertEqual(self._get_expense_summary_total(), initial_expense_total + 500)
        self.assertGreater(self._get_meal_log_count("라면"), 0)

    def test_buy_two_ramen_then_eat_one_with_unit_price(self):
        initial_ramen_qty = self._get_fridge_quantity("라면")
        initial_expense_total = self._get_expense_summary_total()

        response = self.agent.send("오늘 500원짜리 라면을 두개 사서 한개 끓여먹었어")

        self._assert_no_llm_fallback(response)
        self.assertIn("intent: compound", response)
        self.assertIn("나눈 문장: 1000원 식비로 썼어 / 라면 2개 샀어 / 라면 1개 먹었어", response)
        self.assertIn("1,000원", response)
        self.assertIn("라면 2.0개 냉장고 입고", response)
        self.assertIn("라면 1.0개 소비", response)
        self.assertEqual(self._get_fridge_quantity("라면"), initial_ramen_qty + 1)
        self.assertEqual(self._get_expense_summary_total(), initial_expense_total + 1000)
        self.assertGreater(self._get_meal_log_count("라면"), 0)

    def test_exercise_log_and_tomorrow_exercise_todo_in_one_sentence(self):
        initial_exercise_count = self._get_exercise_log_count()
        initial_todo_count = self._get_todo_count(done=0)
        tomorrow_iso = (date.today() + timedelta(days=1)).isoformat()

        response = self.agent.send("늘 14시에 운동하고 왔고 내일은 오후 3시에 운동갈거야")

        self._assert_no_llm_fallback(response)
        self.assertIn("intent: compound", response)
        self.assertIn("운동했어", response)
        self.assertIn("내일 오후 3시에 운동 가야 해", response)
        self.assertIn("💪 운동 30분 기록", response)
        self.assertIn("오후 3시에 운동", response)
        self.assertIn(tomorrow_iso, response)
        self.assertEqual(self._get_exercise_log_count(), initial_exercise_count + 1)
        self.assertEqual(self._get_todo_count(done=0), initial_todo_count + 1)
        todo = self.conn.execute(
            "SELECT task, due_date FROM todos ORDER BY created_at DESC LIMIT 1"
        ).fetchone()
        self.assertEqual(todo["task"], "오후 3시에 운동")
        self.assertEqual(todo["due_date"], tomorrow_iso)

    def test_recipe_list_shows_all_available_recipes(self):
        response = self.agent.send("전체 레시피 보여줘")

        self._assert_no_llm_fallback(response)
        self.assertIn("intent: recipe_list", response)
        self.assertIn("전체 레시피 목록", response)
        self.assertIn("계란 볶음밥", response)
        self.assertIn("라면", response)
        self.assertIn("토마토 파스타", response)
        self.assertIn("재료:", response)

    def test_recipe_search_by_egg_ingredient(self):
        self._add_fridge_item("계란", 10)

        response = self.agent.send("계란으로 만들 수 있는 레시피 알려줘")

        self._assert_no_llm_fallback(response)
        self.assertIn("intent: ingredient_recipes", response)
        self.assertIn("계란으로 만들 수 있는 레시피", response)
        self.assertIn("계란 볶음밥", response)
        self.assertIn("계란 후라이", response)
        self.assertIn("현재 상태:", response)
        self.assertNotIn("우유 시리얼", response)

    def test_purchase_rice_variants(self):
        cases = [
            ("밥 2개 샀어", 2),
            ("쌀을 2개 샀어", 2),
            ("밥 1공기 샀어", 1),
        ]
        for message, qty in cases:
            with self.subTest(message=message):
                initial_rice_qty = self._get_fridge_quantity("밥")

                response = self.agent.send(message)

                self._assert_no_llm_fallback(response)
                self.assertIn("intent: purchase", response)
                self.assertIn(f"밥 {float(qty)}", response)
                self.assertEqual(self._get_fridge_quantity("밥"), initial_rice_qty + qty)

    def test_purchase_vegetable_fried_rice_ingredients_then_cook(self):
        self._add_fridge_item("계란", 10)
        initial_carrot_qty = self._get_fridge_quantity("당근")
        initial_onion_qty = self._get_fridge_quantity("양파")
        initial_rice_qty = self._get_fridge_quantity("밥")
        initial_egg_qty = self._get_fridge_quantity("계란")
        initial_meal_count = self._get_meal_log_count("야채 볶음밥")

        response = self.agent.send("당근 1개 양파 1개 밥 1개 구매했고, 지금 야채 볶음밥 하나 해 먹었어")

        self._assert_no_llm_fallback(response)
        self.assertIn("intent: compound", response)
        self.assertIn("당근 1.0개 냉장고 입고", response)
        self.assertIn("양파 1.0개 냉장고 입고", response)
        self.assertIn("밥 1.0개 냉장고 입고", response)
        self.assertIn("야채 볶음밥 완성!", response)
        self.assertEqual(self._get_fridge_quantity("당근"), initial_carrot_qty + 0.5)
        self.assertEqual(self._get_fridge_quantity("양파"), initial_onion_qty + 0.5)
        self.assertEqual(self._get_fridge_quantity("밥"), initial_rice_qty)
        self.assertEqual(self._get_fridge_quantity("계란"), initial_egg_qty - 1)
        self.assertEqual(self._get_meal_log_count("야채 볶음밥"), initial_meal_count + 1)
