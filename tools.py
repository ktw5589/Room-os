from datetime import datetime, date, timedelta
from database import get_conn

# ── 냉장고 부피(L) 추정 ───────────────────────────────────────
ITEM_VOLUMES = {
    "라면": 0.5, "짜파게티": 0.5, "비빔면": 0.5, "칼국수": 0.5,
    "계란": 0.35, "우유": 1.0, "닭가슴살": 0.4, "양파": 0.3,
    "당근": 0.2, "두부": 0.4, "요거트": 0.2, "치즈": 0.15,
    "버터": 0.1, "소시지": 0.3, "햄": 0.25, "참치": 0.2,
    "김치": 0.8, "된장": 0.3, "고추장": 0.3, "간장": 0.5,
    "참기름": 0.1, "식용유": 0.5, "사과": 0.4, "바나나": 0.3,
    "밥": 0.3, "빵": 0.4, "베이컨": 0.3, "새우": 0.4,
    "오이": 0.2, "파프리카": 0.3, "브로콜리": 0.5, "시금치": 0.3,
    "토마토": 0.3, "감자": 0.4, "고구마": 0.4, "파": 0.2,
}
FRIDGE_CAPACITY_L = 15.0
DEFAULT_VOLUME = 0.3

# ── 칼로리 (1회 제공량) ───────────────────────────────────────
ITEM_CALORIES = {
    "계란": 70, "라면": 500, "우유": 130, "닭가슴살": 165,
    "밥": 300, "양파": 40, "당근": 35, "두부": 80,
    "요거트": 100, "치즈": 100, "소시지": 120, "햄": 80,
    "바나나": 90, "사과": 80, "빵": 150, "참치": 130,
    "베이컨": 180, "새우": 100, "오이": 15, "파프리카": 30,
    "브로콜리": 55, "시금치": 23, "토마토": 35, "감자": 130,
    "고구마": 130, "버터": 100,
}

# ── 유통기한 기본값 (일) ──────────────────────────────────────
EXPIRY_MAP = {
    "우유": 7, "계란": 21, "두부": 5, "닭가슴살": 3,
    "라면": 365, "짜파게티": 365, "비빔면": 365, "칼국수": 180,
    "요거트": 14, "치즈": 30, "버터": 60, "양파": 30,
    "당근": 14, "소시지": 7, "김치": 90, "밥": 2,
    "베이컨": 7, "새우": 3, "오이": 7, "파프리카": 7,
    "브로콜리": 5, "시금치": 4, "토마토": 5, "감자": 30,
    "고구마": 30, "빵": 5, "참치": 1095, "햄": 14,
}

# ── 레시피 (재료: 사용량) ─────────────────────────────────────
RECIPES = {
    # 볶음밥류
    "계란 볶음밥": {"계란": 2, "밥": 1, "양파": 0.5},
    "김치 볶음밥": {"김치": 1, "밥": 1, "계란": 1},
    "참치 볶음밥": {"참치": 1, "밥": 1, "계란": 1},
    "햄 볶음밥": {"햄": 1, "밥": 1, "계란": 1},
    "야채 볶음밥": {"당근": 0.5, "양파": 0.5, "밥": 1, "계란": 1},
    "새우 볶음밥": {"새우": 5, "밥": 1, "계란": 1, "양파": 0.5},
    "베이컨 볶음밥": {"베이컨": 3, "밥": 1, "계란": 1},
    # 면류
    "라면": {"라면": 1, "계란": 1},
    "짜파게티": {"짜파게티": 1},
    "비빔면": {"비빔면": 1, "계란": 1},
    "칼국수": {"칼국수": 1},
    "라면 + 계란 2개": {"라면": 1, "계란": 2},
    # 계란 요리
    "계란 후라이": {"계란": 2},
    "스크램블 에그": {"계란": 3, "우유": 0.1, "버터": 0.1},
    "계란찜": {"계란": 3},
    "토스트": {"빵": 2, "계란": 1, "버터": 0.1},
    "계란 샌드위치": {"빵": 2, "계란": 2, "버터": 0.1},
    "프렌치 토스트": {"빵": 2, "계란": 2, "우유": 0.1, "버터": 0.1},
    # 닭가슴살
    "닭가슴살 구이": {"닭가슴살": 1},
    "닭가슴살 샐러드": {"닭가슴살": 1, "양파": 0.5, "오이": 0.5},
    "닭가슴살 볶음": {"닭가슴살": 1, "양파": 0.5, "당근": 0.5},
    "닭가슴살 덮밥": {"닭가슴살": 1, "밥": 1, "양파": 0.5},
    # 찌개/국
    "된장찌개": {"두부": 1, "된장": 0.5, "양파": 0.5},
    "두부 김치찌개": {"두부": 1, "김치": 1},
    "계란국": {"계란": 2},
    "감자국": {"감자": 1, "양파": 0.5},
    # 두부/채소
    "두부 계란 볶음": {"두부": 1, "계란": 1},
    "시금치 나물": {"시금치": 1},
    "브로콜리 볶음": {"브로콜리": 1, "마늘": 0.5},
    "파프리카 볶음": {"파프리카": 1, "양파": 0.5},
    # 소시지/햄/베이컨
    "소시지 볶음": {"소시지": 3, "양파": 0.5},
    "햄 계란 볶음": {"햄": 1, "계란": 2},
    "베이컨 계란 구이": {"베이컨": 3, "계란": 2},
    "소시지 야채 볶음": {"소시지": 2, "파프리카": 0.5, "양파": 0.5},
    # 간식/음료
    "우유 시리얼": {"우유": 0.5},
    "바나나 우유 쉐이크": {"바나나": 1, "우유": 0.5},
    "고구마 구이": {"고구마": 1},
    "감자 볶음": {"감자": 1, "양파": 0.5, "버터": 0.1},
    # 파스타
    "알리오 올리오": {"파스타면": 1, "마늘": 3},
    "토마토 파스타": {"파스타면": 1, "양파": 0.5},
    "크림 파스타": {"파스타면": 1, "우유": 0.3, "버터": 0.1},
    "베이컨 파스타": {"파스타면": 1, "베이컨": 3, "양파": 0.5},
    "파스타": {"파스타면": 1, "양파": 0.5},
    # 활용
    "냉장고 털기 볶음밥": {"밥": 1, "계란": 1},
}

RECIPE_CALORIES = {
    "계란 볶음밥": 450, "김치 볶음밥": 480, "참치 볶음밥": 500,
    "햄 볶음밥": 520, "야채 볶음밥": 420, "새우 볶음밥": 510,
    "베이컨 볶음밥": 560,
    "라면": 550, "짜파게티": 620, "비빔면": 480, "칼국수": 450,
    "라면 + 계란 2개": 680,
    "계란 후라이": 140, "스크램블 에그": 220, "계란찜": 160,
    "토스트": 350, "계란 샌드위치": 400, "프렌치 토스트": 380,
    "닭가슴살 구이": 165, "닭가슴살 샐러드": 200, "닭가슴살 볶음": 280,
    "닭가슴살 덮밥": 450,
    "된장찌개": 120, "두부 김치찌개": 180, "계란국": 100, "감자국": 150,
    "두부 계란 볶음": 200, "시금치 나물": 60, "브로콜리 볶음": 80,
    "파프리카 볶음": 90,
    "소시지 볶음": 350, "햄 계란 볶음": 300, "베이컨 계란 구이": 380,
    "소시지 야채 볶음": 280,
    "알리오 올리오": 480, "토마토 파스타": 500, "크림 파스타": 600,
    "베이컨 파스타": 580, "파스타": 490,
    "우유 시리얼": 250, "바나나 우유 쉐이크": 200,
    "고구마 구이": 130, "감자 볶음": 200,
    "냉장고 털기 볶음밥": 400,
}

# ── 운동 칼로리 소모 (분당 kcal) ─────────────────────────────
EXERCISE_CALORIES_PER_MIN = {
    "달리기": 10, "조깅": 8, "걷기": 4, "자전거": 7,
    "수영": 9, "헬스": 6, "근력운동": 6, "유산소": 7,
    "줄넘기": 10, "등산": 8, "요가": 3, "스트레칭": 2,
    "홈트": 6, "플랭크": 4, "푸쉬업": 5, "스쿼트": 6,
}

# ── 지출 카테고리 키워드 ──────────────────────────────────────
EXPENSE_CATEGORIES = {
    "식비": ["식비", "치킨", "피자", "배달", "편의점", "마트", "카페", "밥", "음식", "식당", "점심", "저녁", "아침", "버거", "분식", "떡볶이"],
    "교통": ["지하철", "버스", "택시", "KTX", "기차", "교통", "주유"],
    "생필품": ["샴푸", "세제", "휴지", "치약", "칫솔", "생활", "용품", "비누", "수세미"],
    "오락": ["영화", "게임", "노래방", "PC방", "오락", "넷플릭스", "유튜브"],
    "의류": ["옷", "신발", "의류", "쇼핑", "패딩", "티셔츠"],
    "의료": ["병원", "약", "약국", "의료", "치료"],
    "통신": ["핸드폰", "인터넷", "통신", "요금"],
    "기타": [],
}


# ══════════════════════════════════════════════════════════════
#  냉장고 관리
# ══════════════════════════════════════════════════════════════

def add_to_fridge(item: str, quantity: float, unit: str = "개", expiry_days: int = 7) -> str:
    """냉장고에 식재료를 추가합니다."""
    expiry = (date.today() + timedelta(days=expiry_days)).isoformat()
    with get_conn() as conn:
        existing = conn.execute("SELECT id, quantity FROM fridge WHERE item = ?", (item,)).fetchone()
        if existing:
            new_qty = existing["quantity"] + quantity
            conn.execute("UPDATE fridge SET quantity = ?, expiry_date = ? WHERE id = ?",
                         (new_qty, expiry, existing["id"]))
            return f"✅ {item} {quantity}{unit} 추가 (총 {new_qty}{unit}) | 유통기한 {expiry}"
        else:
            conn.execute("INSERT INTO fridge (item, quantity, unit, expiry_date) VALUES (?, ?, ?, ?)",
                         (item, quantity, unit, expiry))
            return f"✅ {item} {quantity}{unit} 냉장고 입고 | 유통기한 {expiry}"


def remove_from_fridge(item: str, quantity: float) -> str:
    """냉장고에서 식재료를 꺼냅니다."""
    with get_conn() as conn:
        row = conn.execute("SELECT id, quantity, unit FROM fridge WHERE item = ?", (item,)).fetchone()
        if not row:
            return f"❌ 냉장고에 {item} 없음"
        remaining = row["quantity"] - quantity
        if remaining <= 0:
            conn.execute("DELETE FROM fridge WHERE id = ?", (row["id"],))
            return f"🗑️ {item} {quantity}{row['unit']} 소비 → 재고 소진"
        conn.execute("UPDATE fridge SET quantity = ? WHERE id = ?", (remaining, row["id"]))
        return f"✅ {item} {quantity}{row['unit']} 소비 → 잔여 {remaining}{row['unit']}"


def clear_fridge() -> str:
    """냉장고 재고를 전부 비웁니다."""
    with get_conn() as conn:
        count = conn.execute("SELECT COUNT(*) AS count FROM fridge").fetchone()["count"]
        conn.execute("DELETE FROM fridge")
    if count == 0:
        return "냉장고가 이미 비어있습니다."
    return f"🧹 냉장고를 비웠습니다. 삭제된 재고: {count}종"


def get_fridge_status() -> str:
    """냉장고 재고 + 공간 사용률 반환."""
    with get_conn() as conn:
        items = conn.execute(
            "SELECT item, quantity, unit, expiry_date FROM fridge ORDER BY expiry_date"
        ).fetchall()
    if not items:
        return "냉장고가 비어있습니다."

    today = date.today()
    total_vol = 0.0
    lines = ["📦 냉장고 재고\n"]
    warnings = []

    for r in items:
        vol = ITEM_VOLUMES.get(r["item"], DEFAULT_VOLUME) * r["quantity"]
        total_vol += vol
        tag = ""
        if r["expiry_date"]:
            d = date.fromisoformat(r["expiry_date"])
            left = (d - today).days
            if left <= 2:
                warnings.append(f"⚠️ {r['item']} {left}일 후 만료!")
                tag = f" (⚠️D-{left})"
            elif left <= 5:
                tag = f" (D-{left})"
        lines.append(f"  • {r['item']}: {r['quantity']}{r['unit']}{tag}")

    pct = (total_vol / FRIDGE_CAPACITY_L) * 100
    free = FRIDGE_CAPACITY_L - total_vol
    lines.append(f"\n🧊 공간: {pct:.0f}% 사용 ({free:.1f}L 여유)")
    if warnings:
        lines.append("\n" + "\n".join(warnings))
    return "\n".join(lines)


def cook_meal(meal_name: str) -> str:
    """레시피대로 요리해서 재료를 자동 차감하고 칼로리를 기록합니다."""
    recipe = RECIPES.get(meal_name)
    if not recipe:
        return f"'{meal_name}' 레시피가 없습니다."

    with get_conn() as conn:
        inventory = {r["item"]: r["quantity"]
                     for r in conn.execute("SELECT item, quantity FROM fridge").fetchall()}

    missing = [f"{ing} ({need}개 필요, {inventory.get(ing, 0)}개 있음)"
               for ing, need in recipe.items() if inventory.get(ing, 0) < need]
    if missing:
        return "⚠️ 재료 부족:\n" + "\n".join(f"  • {m}" for m in missing)

    deducted = []
    for ing, need in recipe.items():
        remove_from_fridge(ing, need)
        deducted.append(f"  • {ing} {need}개 차감")

    cal = RECIPE_CALORIES.get(meal_name, 400)
    log_meal_calories(meal_name, cal)
    return f"🍳 {meal_name} 완성!\n" + "\n".join(deducted) + f"\n칼로리: {cal}kcal 기록됨"


def suggest_meals() -> str:
    """냉장고 재료로 만들 수 있는 메뉴 추천."""
    with get_conn() as conn:
        inv = {r["item"]: r["quantity"]
               for r in conn.execute("SELECT item, quantity FROM fridge").fetchall()}

    available = [(meal, RECIPE_CALORIES.get(meal, 0))
                 for meal, ingredients in RECIPES.items()
                 if all(inv.get(ing, 0) >= qty for ing, qty in ingredients.items())]

    if not available:
        return "현재 재료로 만들 수 있는 메뉴가 없어요. 장을 보러 가세요! 🛒"
    lines = ["🍽️ 추천 메뉴 (현재 재료 기준)\n"]
    for meal, cal in available:
        lines.append(f"  • {meal} (~{cal}kcal)")
    return "\n".join(lines)


def list_all_recipes() -> str:
    """등록된 모든 레시피와 필요 재료를 보여줍니다."""
    lines = [f"📖 전체 레시피 목록 ({len(RECIPES)}개)\n"]
    for idx, (meal, ingredients) in enumerate(RECIPES.items(), start=1):
        cal = RECIPE_CALORIES.get(meal, 0)
        ingredient_text = ", ".join(
            f"{item} {qty:g}개" for item, qty in ingredients.items()
        )
        calorie_text = f" / 약 {cal}kcal" if cal else ""
        lines.append(f"{idx}. {meal}{calorie_text}")
        lines.append(f"   재료: {ingredient_text}")
    lines.append("\n원하는 메뉴가 있으면 '계란 볶음밥 재료 있어?'처럼 물어보세요.")
    return "\n".join(lines)


def list_recipes_by_ingredient(ingredient: str) -> str:
    """특정 재료가 들어가는 레시피를 현재 냉장고 상태와 함께 보여줍니다."""
    matches = [
        (meal, ingredients)
        for meal, ingredients in RECIPES.items()
        if ingredient in ingredients
    ]
    if not matches:
        return f"'{ingredient}'이 들어가는 등록 레시피가 아직 없어요."

    with get_conn() as conn:
        inv = {
            r["item"]: r["quantity"]
            for r in conn.execute("SELECT item, quantity FROM fridge").fetchall()
        }

    lines = [f"📖 {ingredient}으로 만들 수 있는 레시피 ({len(matches)}개)\n"]
    for idx, (meal, ingredients) in enumerate(matches, start=1):
        cal = RECIPE_CALORIES.get(meal, 0)
        missing = [
            f"{item} {need:g}개"
            for item, need in ingredients.items()
            if inv.get(item, 0) < need
        ]
        ingredient_text = ", ".join(
            f"{item} {need:g}개" for item, need in ingredients.items()
        )
        status = "지금 가능" if not missing else "부족: " + ", ".join(missing)
        calorie_text = f" / 약 {cal}kcal" if cal else ""
        lines.append(f"{idx}. {meal}{calorie_text}")
        lines.append(f"   재료: {ingredient_text}")
        lines.append(f"   현재 상태: {status}")
    return "\n".join(lines)


def suggest_meals_with_calorie_context() -> str:
    """오늘 섭취 칼로리를 고려해 냉장고 재료 기반 메뉴를 추천."""
    today = date.today().isoformat()
    with get_conn() as conn:
        inv = {r["item"]: r["quantity"]
               for r in conn.execute("SELECT item, quantity FROM fridge").fetchall()}
        rows = conn.execute(
            "SELECT calories FROM meal_log WHERE date(logged_at) = ?", (today,)
        ).fetchall()

    total = sum(r["calories"] for r in rows if r["calories"])
    available = [(meal, RECIPE_CALORIES.get(meal, 0))
                 for meal, ingredients in RECIPES.items()
                 if all(inv.get(ing, 0) >= qty for ing, qty in ingredients.items())]

    if not available:
        return "🍽️ 칼로리 고려 저녁 추천\n현재 재료로 만들 수 있는 메뉴가 없어요. 장보기 리스트를 먼저 확인해보세요."

    if total >= 2500:
        candidates = sorted(available, key=lambda item: item[1])
        note = f"오늘 이미 {total}kcal를 기록해서, 가능한 메뉴 중 가벼운 순서로 추천할게요."
    elif total < 1500:
        candidates = sorted(available, key=lambda item: item[1], reverse=True)
        note = f"오늘 {total}kcal로 아직 부족한 편이라, 든든한 메뉴를 우선 추천할게요."
    else:
        candidates = sorted(available, key=lambda item: abs(item[1] - 500))
        note = f"오늘 {total}kcal로 무난한 편이라, 500kcal 안팎 메뉴를 추천할게요."

    lines = ["🍽️ 칼로리 고려 저녁 추천", note]
    for meal, cal in candidates[:3]:
        lines.append(f"  • {meal} (~{cal}kcal)")
    return "\n".join(lines)


def get_shopping_list() -> str:
    """기본 재료 기준 부족한 항목 장보기 리스트."""
    ESSENTIALS = {
        "계란": (3, "개"), "우유": (0.5, "L"), "밥": (1, "공기"),
        "양파": (1, "개"), "라면": (1, "개"), "두부": (1, "모"),
    }
    with get_conn() as conn:
        inv = {r["item"]: r["quantity"]
               for r in conn.execute("SELECT item, quantity FROM fridge").fetchall()}

    needed = [f"  • {item} (현재 {inv.get(item,0)}{unit}, 권장 {min_qty}{unit})"
              for item, (min_qty, unit) in ESSENTIALS.items() if inv.get(item, 0) < min_qty]
    if not needed:
        return "✅ 기본 재료는 충분합니다!"
    return "🛒 장보기 리스트\n" + "\n".join(needed)


# ══════════════════════════════════════════════════════════════
#  식사/칼로리
# ══════════════════════════════════════════════════════════════

def log_meal_calories(meal: str, calories: int) -> str:
    """식사와 칼로리를 기록합니다."""
    with get_conn() as conn:
        conn.execute("INSERT INTO meal_log (meal, calories) VALUES (?, ?)", (meal, calories))
    return f"✅ {meal} {calories}kcal 기록"


def get_today_calories() -> str:
    """오늘 칼로리 합계."""
    today = date.today().isoformat()
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT meal, calories FROM meal_log WHERE date(logged_at) = ?", (today,)
        ).fetchall()
    if not rows:
        return "오늘 기록된 식사가 없습니다."
    total = sum(r["calories"] for r in rows if r["calories"])
    lines = ["🔥 오늘 칼로리\n"] + [f"  • {r['meal']}: {r['calories']}kcal" for r in rows]
    status = "⚠️ 부족" if total < 1500 else ("⚠️ 과다" if total > 2500 else "✅ 적당")
    lines.append(f"\n  합계: {total}kcal  {status}")
    return "\n".join(lines)


# ══════════════════════════════════════════════════════════════
#  청소
# ══════════════════════════════════════════════════════════════

CLEAN_ROOMS = ["방", "화장실", "부엌", "거실", "베란다", "전체"]
CLEAN_INTERVAL = {"방": 7, "화장실": 5, "부엌": 5, "거실": 10, "베란다": 14, "전체": 14}


def log_cleaning(room: str, cleaned_date: str = "") -> str:
    """청소 기록. cleaned_date는 'YYYY-MM-DD' 또는 빈 문자열(오늘)."""
    dt = f"{cleaned_date} 12:00:00" if cleaned_date else datetime.now().isoformat(timespec="seconds")
    with get_conn() as conn:
        conn.execute("INSERT INTO cleaning_log (room, cleaned_at) VALUES (?, ?)", (room, dt))
    date_label = cleaned_date if cleaned_date else "오늘"
    return f"✅ {room} 청소 기록 ({date_label})"


def get_cleaning_status() -> str:
    """청소 현황 + 권장 주기 대비 경과일."""
    today = datetime.now()
    lines = ["🧹 청소 현황\n"]
    with get_conn() as conn:
        for room in CLEAN_ROOMS:
            row = conn.execute(
                "SELECT cleaned_at FROM cleaning_log WHERE room = ? ORDER BY cleaned_at DESC LIMIT 1",
                (room,)
            ).fetchone()
            interval = CLEAN_INTERVAL.get(room, 7)
            if row:
                last = datetime.fromisoformat(row["cleaned_at"])
                days = (today - last).days
                warn = f" ⚠️ {days - interval}일 초과!" if days >= interval else f" (D-{interval - days})"
                lines.append(f"  • {room}: {days}일 전{warn}")
            else:
                lines.append(f"  • {room}: 기록 없음 ⚠️")
    return "\n".join(lines)


def suggest_cleaning() -> str:
    """청소가 필요한 공간을 우선순위로 추천."""
    today = datetime.now()
    results = []
    with get_conn() as conn:
        for room in CLEAN_ROOMS:
            row = conn.execute(
                "SELECT cleaned_at FROM cleaning_log WHERE room = ? ORDER BY cleaned_at DESC LIMIT 1",
                (room,)
            ).fetchone()
            interval = CLEAN_INTERVAL.get(room, 7)
            if row:
                days = (today - datetime.fromisoformat(row["cleaned_at"])).days
                overdue = days - interval
            else:
                days, overdue = 999, 999
            results.append((overdue, days, room))

    results.sort(reverse=True)
    lines = ["🧹 청소 추천 순위\n"]
    for overdue, days, room in results:
        interval = CLEAN_INTERVAL.get(room, 7)
        if overdue >= 0:
            lines.append(f"  🔴 {room} — {days}일 경과 ({overdue}일 초과!)")
        elif days >= interval * 0.7:
            lines.append(f"  🟡 {room} — {days}일 경과 (곧 청소 필요)")
        else:
            lines.append(f"  🟢 {room} — {days}일 경과 (양호)")
    lines.append("\n오늘 할 수 있는 것부터 하나씩 해보세요! 💪")
    return "\n".join(lines)


# ══════════════════════════════════════════════════════════════
#  세탁
# ══════════════════════════════════════════════════════════════

def log_laundry(laundry_type: str = "세탁") -> str:
    """세탁/건조/정리 기록."""
    with get_conn() as conn:
        conn.execute("INSERT INTO laundry_log (laundry_type) VALUES (?)", (laundry_type,))
    return f"✅ {laundry_type} 완료 기록!"


def get_laundry_status() -> str:
    """마지막 세탁 현황."""
    today = datetime.now()
    with get_conn() as conn:
        row = conn.execute(
            "SELECT laundry_type, logged_at FROM laundry_log ORDER BY logged_at DESC LIMIT 1"
        ).fetchone()
    if not row:
        return "세탁 기록이 없습니다. ⚠️"
    last = datetime.fromisoformat(row["logged_at"])
    days = (today - last).days
    warn = " ⚠️ 빨래할 때가 됐어요!" if days >= 5 else ""
    return f"👕 마지막 {row['laundry_type']}: {days}일 전{warn}"


# ══════════════════════════════════════════════════════════════
#  택배
# ══════════════════════════════════════════════════════════════

def add_package(name: str, expected_days: int = 3) -> str:
    """택배 주문 등록."""
    expected = (date.today() + timedelta(days=expected_days)).isoformat()
    with get_conn() as conn:
        conn.execute("INSERT INTO packages (name, expected_date) VALUES (?, ?)", (name, expected))
    return f"📦 '{name}' 배송 등록. 예상 도착: {expected}"


def mark_package_arrived(name: str = "") -> str:
    """택배 도착 처리."""
    now = datetime.now().isoformat()
    with get_conn() as conn:
        if name:
            row = conn.execute(
                "SELECT id FROM packages WHERE name LIKE ? AND status = '배송중'", (f"%{name}%",)
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT id, name FROM packages WHERE status = '배송중' ORDER BY created_at LIMIT 1"
            ).fetchone()
        if not row:
            return "배송중인 택배가 없습니다."
        conn.execute("UPDATE packages SET status = '도착', arrived_at = ? WHERE id = ?",
                     (now, row["id"]))
    pkg_name = name or row.get("name", "택배")
    return f"✅ '{pkg_name}' 도착 처리 완료!"


def get_packages() -> str:
    """택배 목록."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT name, status, expected_date, arrived_at FROM packages ORDER BY created_at DESC LIMIT 10"
        ).fetchall()
    if not rows:
        return "등록된 택배가 없습니다."
    lines = ["📦 택배 현황\n"]
    for r in rows:
        icon = "✅" if r["status"] == "도착" else "🚚"
        detail = f"도착 {r['arrived_at'][:10]}" if r["arrived_at"] else f"예정 {r['expected_date']}"
        lines.append(f"  {icon} {r['name']} ({detail})")
    return "\n".join(lines)


# ══════════════════════════════════════════════════════════════
#  공과금
# ══════════════════════════════════════════════════════════════

def add_bill(bill_type: str, amount: int, due_days: int = 30) -> str:
    """공과금 등록."""
    due = (date.today() + timedelta(days=due_days)).isoformat()
    with get_conn() as conn:
        conn.execute("INSERT INTO bills (bill_type, amount, due_date) VALUES (?, ?, ?)",
                     (bill_type, amount, due))
    return f"📋 {bill_type} {amount:,}원 등록. 납부기한: {due}"


def pay_bill(bill_type: str) -> str:
    """공과금 납부 처리."""
    now = datetime.now().isoformat()
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id, amount FROM bills WHERE bill_type LIKE ? AND paid = 0 ORDER BY logged_at DESC LIMIT 1",
            (f"%{bill_type}%",)
        ).fetchone()
        if not row:
            return f"미납된 {bill_type} 공과금이 없습니다."
        conn.execute("UPDATE bills SET paid = 1, paid_at = ? WHERE id = ?", (now, row["id"]))
    return f"✅ {bill_type} {row['amount']:,}원 납부 완료!"


def get_bills() -> str:
    """공과금 현황."""
    today = date.today().isoformat()
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT bill_type, amount, paid, due_date FROM bills ORDER BY logged_at DESC LIMIT 20"
        ).fetchall()
    if not rows:
        return "등록된 공과금이 없습니다."
    lines = ["💡 공과금 현황\n"]
    for r in rows:
        icon = "✅" if r["paid"] else "❌"
        warn = ""
        if not r["paid"] and r["due_date"] and r["due_date"] <= today:
            warn = " ⚠️ 납부기한 초과!"
        elif not r["paid"] and r["due_date"]:
            d = (date.fromisoformat(r["due_date"]) - date.today()).days
            warn = f" (D-{d})" if d <= 7 else ""
        lines.append(f"  {icon} {r['bill_type']}: {r['amount']:,}원{warn}")
    return "\n".join(lines)


# ══════════════════════════════════════════════════════════════
#  지출
# ══════════════════════════════════════════════════════════════

def add_expense(description: str, amount: int, category: str = "기타") -> str:
    """지출 기록."""
    with get_conn() as conn:
        conn.execute("INSERT INTO expenses (category, description, amount) VALUES (?, ?, ?)",
                     (category, description, amount))
    return f"💸 {description} {amount:,}원 [{category}] 기록"


def get_expense_summary(period: str = "monthly") -> str:
    """지출 요약 (일/월)."""
    today = date.today()
    if period == "weekly":
        start = (today - timedelta(days=7)).isoformat()
        title = "이번 주 지출"
    else:
        start = today.replace(day=1).isoformat()
        title = "이번 달 지출"

    with get_conn() as conn:
        rows = conn.execute(
            "SELECT category, description, amount FROM expenses WHERE date(logged_at) >= ? ORDER BY logged_at",
            (start,)
        ).fetchall()

    if not rows:
        return f"{title}: 기록 없음"

    total = sum(r["amount"] for r in rows if r["amount"])
    by_cat: dict = {}
    for r in rows:
        by_cat[r["category"]] = by_cat.get(r["category"], 0) + (r["amount"] or 0)

    lines = [f"💰 {title}\n"]
    for cat, amt in sorted(by_cat.items(), key=lambda x: -x[1]):
        lines.append(f"  • {cat}: {amt:,}원")
    lines.append(f"\n  합계: {total:,}원")
    return "\n".join(lines)


# ══════════════════════════════════════════════════════════════
#  운동
# ══════════════════════════════════════════════════════════════

def log_exercise(exercise_type: str, duration_min: int) -> str:
    """운동 기록."""
    cal = int(EXERCISE_CALORIES_PER_MIN.get(exercise_type, 6) * duration_min)
    with get_conn() as conn:
        conn.execute("INSERT INTO exercises (exercise_type, duration_min, calories_burned) VALUES (?, ?, ?)",
                     (exercise_type, duration_min, cal))
    return f"💪 {exercise_type} {duration_min}분 기록! 소모 칼로리: {cal}kcal"


def get_exercise_summary() -> str:
    """이번 주 운동 요약."""
    start = (date.today() - timedelta(days=7)).isoformat()
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT exercise_type, duration_min, calories_burned FROM exercises WHERE date(logged_at) >= ?",
            (start,)
        ).fetchall()
    if not rows:
        return "이번 주 운동 기록이 없습니다. 몸 좀 움직여요! 🏃"
    total_min = sum(r["duration_min"] for r in rows)
    total_cal = sum(r["calories_burned"] for r in rows)
    lines = ["💪 이번 주 운동\n"]
    for r in rows:
        lines.append(f"  • {r['exercise_type']} {r['duration_min']}분 ({r['calories_burned']}kcal)")
    lines.append(f"\n  합계: {total_min}분 / {total_cal}kcal 소모")
    return "\n".join(lines)


# ══════════════════════════════════════════════════════════════
#  생활용품 (비식품)
# ══════════════════════════════════════════════════════════════

def add_supply(item: str, quantity: float, unit: str = "개") -> str:
    """생활용품 추가."""
    with get_conn() as conn:
        row = conn.execute("SELECT id, quantity FROM supplies WHERE item = ?", (item,)).fetchone()
        if row:
            conn.execute("UPDATE supplies SET quantity = ? WHERE id = ?",
                         (row["quantity"] + quantity, row["id"]))
            return f"✅ {item} {quantity}{unit} 추가 (총 {row['quantity']+quantity}{unit})"
        conn.execute("INSERT INTO supplies (item, quantity, unit) VALUES (?, ?, ?)", (item, quantity, unit))
    return f"✅ {item} {quantity}{unit} 생활용품 등록"


def use_supply(item: str, quantity: float = 1) -> str:
    """생활용품 사용."""
    with get_conn() as conn:
        row = conn.execute("SELECT id, quantity, unit FROM supplies WHERE item = ?", (item,)).fetchone()
        if not row:
            return f"❌ {item} 재고 없음"
        remaining = row["quantity"] - quantity
        if remaining <= 0:
            conn.execute("DELETE FROM supplies WHERE id = ?", (row["id"],))
            return f"🗑️ {item} 소진! 새로 구매 필요"
        conn.execute("UPDATE supplies SET quantity = ? WHERE id = ?", (remaining, row["id"]))
    return f"✅ {item} 사용 → 잔여 {remaining}{row['unit']}"


def get_supplies() -> str:
    """생활용품 목록."""
    with get_conn() as conn:
        rows = conn.execute("SELECT item, quantity, unit FROM supplies ORDER BY item").fetchall()
    if not rows:
        return "등록된 생활용품이 없습니다."
    lines = ["🧴 생활용품 현황\n"]
    for r in rows:
        warn = " ⚠️ 부족" if r["quantity"] <= 1 else ""
        lines.append(f"  • {r['item']}: {r['quantity']}{r['unit']}{warn}")
    return "\n".join(lines)


# ══════════════════════════════════════════════════════════════
#  할 일
# ══════════════════════════════════════════════════════════════

def add_todo(task: str, due_date: str = "") -> str:
    """할 일 추가."""
    with get_conn() as conn:
        conn.execute("INSERT INTO todos (task, due_date) VALUES (?, ?)",
                     (task, due_date or None))
    due_str = f" (기한: {due_date})" if due_date else ""
    return f"📝 '{task}'{due_str} 할 일 등록!"


def complete_todo(task: str) -> str:
    """할 일 완료 처리."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id FROM todos WHERE task LIKE ? AND done = 0", (f"%{task}%",)
        ).fetchone()
        if not row:
            return f"'{task}' 항목을 찾을 수 없습니다."
        conn.execute("UPDATE todos SET done = 1 WHERE id = ?", (row["id"],))
    return f"✅ '{task}' 완료!"


def get_todos() -> str:
    """할 일 목록."""
    today = date.today().isoformat()
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT task, due_date, done FROM todos ORDER BY done, due_date, created_at"
        ).fetchall()
    if not rows:
        return "📝 할 일이 없습니다! 여유롭네요 😊"
    pending = [r for r in rows if not r["done"]]
    done = [r for r in rows if r["done"]]
    lines = ["📝 할 일 목록\n"]
    for r in pending:
        warn = ""
        if r["due_date"] and r["due_date"] < today:
            warn = " ⚠️ 기한 초과!"
        elif r["due_date"] and r["due_date"] == today:
            warn = " 🔴 오늘까지!"
        due = f" [{r['due_date']}]" if r["due_date"] else ""
        lines.append(f"  ☐ {r['task']}{due}{warn}")
    if done:
        lines.append(f"\n  ✅ 완료: {', '.join(r['task'] for r in done[-3:])}")
    return "\n".join(lines)


# ══════════════════════════════════════════════════════════════
#  수면
# ══════════════════════════════════════════════════════════════

def log_sleep(hours: float, quality: str = "보통") -> str:
    """수면 기록."""
    with get_conn() as conn:
        conn.execute("INSERT INTO sleep_log (hours, quality) VALUES (?, ?)", (hours, quality))
    if hours < 6:
        comment = "😴 많이 부족해요!"
    elif hours < 7:
        comment = "😐 조금 더 자면 좋겠어요"
    elif hours <= 9:
        comment = "😊 적절해요!"
    else:
        comment = "😴 좀 많이 잤네요"
    return f"🌙 수면 {hours}시간 [{quality}] 기록. {comment}"


def get_sleep_summary() -> str:
    """최근 7일 수면 요약."""
    start = (date.today() - timedelta(days=7)).isoformat()
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT hours, quality, date(logged_at) as day FROM sleep_log WHERE date(logged_at) >= ? ORDER BY logged_at",
            (start,)
        ).fetchall()
    if not rows:
        return "수면 기록이 없습니다."
    avg = sum(r["hours"] for r in rows) / len(rows)
    lines = ["🌙 최근 수면 현황\n"]
    for r in rows:
        lines.append(f"  • {r['day']}: {r['hours']}시간 ({r['quality']})")
    lines.append(f"\n  평균: {avg:.1f}시간")
    return "\n".join(lines)


# ══════════════════════════════════════════════════════════════
#  분리수거
# ══════════════════════════════════════════════════════════════

def log_trash(trash_type: str) -> str:
    """분리수거/쓰레기 배출 기록."""
    with get_conn() as conn:
        conn.execute("INSERT INTO trash_log (trash_type) VALUES (?)", (trash_type,))
    return f"♻️ {trash_type} 분리수거 완료 기록!"


def get_trash_status() -> str:
    """분리수거 현황."""
    TYPES = ["종이", "플라스틱", "유리", "캔", "음식물", "일반쓰레기"]
    today = datetime.now()
    lines = ["♻️ 분리수거 현황\n"]
    with get_conn() as conn:
        for t in TYPES:
            row = conn.execute(
                "SELECT logged_at FROM trash_log WHERE trash_type LIKE ? ORDER BY logged_at DESC LIMIT 1",
                (f"%{t}%",)
            ).fetchone()
            if row:
                last = datetime.fromisoformat(row["logged_at"])
                days = (today - last).days
                warn = " ⚠️ 배출 필요!" if days >= 14 else ""
                lines.append(f"  • {t}: {days}일 전{warn}")
            else:
                lines.append(f"  • {t}: 기록 없음")
    return "\n".join(lines)


# ══════════════════════════════════════════════════════════════
#  수입 관리
# ══════════════════════════════════════════════════════════════

def add_income(source: str, amount: int) -> str:
    """수입을 기록합니다."""
    with get_conn() as conn:
        conn.execute("INSERT INTO income (source, amount) VALUES (?, ?)", (source, amount))
    return f"💰 {source} {amount:,}원 수입 기록 완료!"


def get_balance_summary() -> str:
    """이번 달 수입/지출/잔액 요약."""
    start = date.today().replace(day=1).isoformat()
    with get_conn() as conn:
        inc_rows = conn.execute(
            "SELECT source, amount FROM income WHERE date(logged_at) >= ?", (start,)
        ).fetchall()
        exp_rows = conn.execute(
            "SELECT category, amount FROM expenses WHERE date(logged_at) >= ?", (start,)
        ).fetchall()

    total_in  = sum(r["amount"] for r in inc_rows if r["amount"])
    total_out = sum(r["amount"] for r in exp_rows if r["amount"])
    balance   = total_in - total_out

    lines = ["💳 이번 달 가계부\n"]
    lines.append("  [수입]")
    for r in inc_rows:
        lines.append(f"  + {r['source']}: {r['amount']:,}원")
    lines.append(f"\n  [지출] {total_out:,}원")
    icon = "😊" if balance >= 0 else "😰"
    lines.append(f"\n  잔액: {balance:,}원 {icon}")
    return "\n".join(lines)


def get_expiring_items(days: int = 3) -> str:
    """유통기한이 임박한 재료 목록."""
    today = date.today()
    limit = (today + timedelta(days=days)).isoformat()
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT item, quantity, unit, expiry_date FROM fridge WHERE expiry_date <= ? ORDER BY expiry_date",
            (limit,)
        ).fetchall()
    if not rows:
        return f"✅ {days}일 내 만료 예정 재료가 없어요!"
    lines = [f"⚠️ {days}일 내 만료 예정\n"]
    for r in rows:
        left = (date.fromisoformat(r["expiry_date"]) - today).days
        lines.append(f"  • {r['item']} {r['quantity']}{r['unit']} → D-{left}")
    lines.append("\n→ '오늘 저녁 뭐 먹을까?' 로 소비 메뉴 추천받아보세요!")
    return "\n".join(lines)


# ══════════════════════════════════════════════════════════════
#  종합 보고서
# ══════════════════════════════════════════════════════════════

def generate_report(period: str = "daily") -> str:
    """일간/주간 종합 보고서."""
    today = date.today()
    if period == "weekly":
        start = (today - timedelta(days=7)).isoformat()
        title = "📊 주간 생활 보고서"
    else:
        start = today.isoformat()
        title = "📊 오늘의 요약"

    with get_conn() as conn:
        meals     = conn.execute("SELECT calories FROM meal_log WHERE date(logged_at) >= ?", (start,)).fetchall()
        fridge_n  = conn.execute("SELECT COUNT(*) as n FROM fridge").fetchone()["n"]
        cleanings = conn.execute("SELECT COUNT(*) as n FROM cleaning_log WHERE date(cleaned_at) >= ?", (start,)).fetchone()["n"]
        exercises = conn.execute("SELECT SUM(duration_min) as m, SUM(calories_burned) as c FROM exercises WHERE date(logged_at) >= ?", (start,)).fetchone()
        expenses  = conn.execute("SELECT SUM(amount) as s FROM expenses WHERE date(logged_at) >= ?", (start,)).fetchone()
        sleep_avg = conn.execute("SELECT AVG(hours) as a FROM sleep_log WHERE date(logged_at) >= ?", (start,)).fetchone()
        todos_done= conn.execute("SELECT COUNT(*) as n FROM todos WHERE done = 1").fetchone()["n"]
        todos_all = conn.execute("SELECT COUNT(*) as n FROM todos").fetchone()["n"]

    total_cal   = sum(m["calories"] for m in meals if m["calories"])
    total_exp   = expenses["s"] or 0
    total_ex_m  = exercises["m"] or 0
    total_ex_c  = exercises["c"] or 0
    avg_sleep   = round(sleep_avg["a"], 1) if sleep_avg["a"] else 0

    lines = [
        title,
        f"\n🍽️  식사 {len(meals)}회 / {total_cal}kcal",
        f"🧊  냉장고 {fridge_n}종 보유",
        f"🧹  청소 {cleanings}회",
        f"💪  운동 {total_ex_m}분 / {total_ex_c}kcal 소모",
        f"💰  지출 {int(total_exp):,}원",
        f"🌙  평균 수면 {avg_sleep}시간",
        f"📝  할 일 {todos_done}/{todos_all} 완료",
    ]
    return "\n".join(lines)


def get_today_recommendations() -> str:
    """현재 SQLite 상태를 바탕으로 오늘 할 만한 액션 3개 추천."""
    recommendations: list[str] = []
    today = date.today()

    with get_conn() as conn:
        expiring = conn.execute(
            "SELECT item, quantity, unit, expiry_date FROM fridge WHERE expiry_date IS NOT NULL ORDER BY expiry_date LIMIT 3"
        ).fetchall()
        sleep_avg = conn.execute(
            "SELECT AVG(hours) as avg_hours FROM sleep_log WHERE date(logged_at) >= ?",
            ((today - timedelta(days=7)).isoformat(),),
        ).fetchone()["avg_hours"]
        monthly_expense = conn.execute(
            "SELECT SUM(amount) as total FROM expenses WHERE date(logged_at) >= ?",
            (today.replace(day=1).isoformat(),),
        ).fetchone()["total"] or 0
        todo = conn.execute(
            "SELECT task, due_date FROM todos WHERE done = 0 ORDER BY due_date, created_at LIMIT 1"
        ).fetchone()
        last_bathroom = conn.execute(
            "SELECT cleaned_at FROM cleaning_log WHERE room = '화장실' ORDER BY cleaned_at DESC LIMIT 1"
        ).fetchone()

    for row in expiring:
        if not row["expiry_date"]:
            continue
        days_left = (date.fromisoformat(row["expiry_date"]) - today).days
        if days_left <= 3:
            recommendations.append(
                f"{row['item']} 유통기한이 {days_left}일 남았습니다. 오늘 메뉴에 먼저 활용해보세요."
            )
            break

    if last_bathroom:
        cleaned_at = datetime.fromisoformat(last_bathroom["cleaned_at"])
        days = (datetime.now() - cleaned_at).days
        if days >= 5:
            recommendations.append(f"화장실 청소 후 {days}일이 지났습니다. 오늘 10분 청소를 권장합니다.")
    else:
        recommendations.append("화장실 청소 기록이 없습니다. 첫 청소 기록을 남겨보세요.")

    if sleep_avg and sleep_avg < 6.5:
        recommendations.append(f"최근 평균 수면이 {sleep_avg:.1f}시간입니다. 오늘은 가벼운 식사와 빠른 취침을 추천합니다.")

    if monthly_expense >= 300000:
        recommendations.append(f"이번 달 지출이 {int(monthly_expense):,}원입니다. 냉장고 재료를 먼저 확인해 식비를 줄여보세요.")

    if todo:
        due = f" (기한: {todo['due_date']})" if todo["due_date"] else ""
        recommendations.append(f"미완료 할 일이 있습니다: {todo['task']}{due}")

    defaults = [
        "냉장고 상태를 확인하고 유통기한이 가까운 재료부터 사용해보세요.",
        "오늘 한 가지 생활 기록을 남겨보세요. 수면, 지출, 청소 중 하나면 충분합니다.",
        "이번 주 지출과 수면을 함께 확인해 생활 리듬을 점검해보세요.",
    ]
    for item in defaults:
        if len(recommendations) >= 3:
            break
        recommendations.append(item)

    lines = ["오늘의 추천 액션:"]
    for idx, item in enumerate(recommendations[:3], 1):
        lines.append(f"{idx}. {item}")
    return "\n".join(lines)
