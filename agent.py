import re
from datetime import date, timedelta
from tools import (
    add_to_fridge, remove_from_fridge, clear_fridge, get_fridge_status, cook_meal,
    suggest_meals, list_all_recipes, list_recipes_by_ingredient, suggest_meals_with_calorie_context, log_meal_calories, get_today_calories, get_shopping_list,
    log_cleaning, get_cleaning_status, suggest_cleaning,
    log_laundry, get_laundry_status,
    add_package, mark_package_arrived, get_packages,
    add_bill, pay_bill, get_bills,
    add_expense, get_expense_summary,
    add_income, get_balance_summary, get_expiring_items,
    log_exercise, get_exercise_summary,
    add_supply, use_supply, get_supplies,
    add_todo, complete_todo, get_todos,
    log_sleep, get_sleep_summary,
    log_trash, get_trash_status,
    generate_report, get_today_recommendations,
    RECIPES, ITEM_CALORIES, RECIPE_CALORIES,
    EXPIRY_MAP, EXERCISE_CALORIES_PER_MIN, EXPENSE_CATEGORIES,
)

# ── 한국어 수사 ────────────────────────────────────────────────
KOR_NUMS = {
    "하나": 1, "한": 1, "둘": 2, "두": 2, "셋": 3, "세": 3,
    "넷": 4, "네": 4, "다섯": 5, "여섯": 6, "일곱": 7,
    "여덟": 8, "아홉": 9, "열": 10, "스물": 20, "서른": 30,
}
UNITS = ["개", "L", "l", "kg", "g", "봉지", "팩", "캔", "병", "묶음", "판", "근", "모", "공기", "봉", "통"]
ROOMS = ["방", "화장실", "부엌", "주방", "거실", "베란다", "전체", "집 전체", "온집"]
TRASH_TYPES = ["종이", "플라스틱", "유리", "캔", "음식물", "일반쓰레기", "일반 쓰레기", "쓰레기", "재활용"]
EXERCISE_TYPES = list(EXERCISE_CALORIES_PER_MIN.keys())
SUPPLY_KEYWORDS = [
    "샴푸", "린스", "컨디셔너", "세제", "휴지", "화장지", "치약", "칫솔", "비누",
    "수세미", "세탁세제", "섬유유연제", "주방세제", "손세정제", "마스크", "면봉",
    "생리대", "면도기", "로션", "선크림",
]
INCOME_SOURCES = ["월급", "용돈", "알바비", "장학금", "보너스", "부수입", "수입", "월급날", "아르바이트비"]
BILL_TYPES = ["전기", "가스", "수도", "인터넷", "월세", "관리비", "도시가스"]
PACKAGE_WORDS = ["택배", "배송", "소포", "박스", "쿠팡", "네이버", "11번가", "지마켓", "옥션", "배달"]
MAX_SINGLE_ACTION_QTY = 100


# ══════════════════════════════════════════════════════════════
#  파서 헬퍼
# ══════════════════════════════════════════════════════════════

def _parse_qty(text: str) -> float:
    m = re.search(r'(\d+\.?\d*)', text)
    if m:
        return float(m.group(1))
    for word, val in sorted(KOR_NUMS.items(), key=lambda x: -len(x[0])):
        if word in text:
            return float(val)
    return 1.0


def _explicit_quantities(text: str) -> list[float]:
    clean = _strip_price_context(text)
    unit_pat = "|".join(UNITS)
    pattern = re.compile(
        r'((?:\d+\.?\d*)|(?:' + '|'.join(KOR_NUMS.keys()) + r'))\s*'
        r'(' + unit_pat + r')'
    )
    return [_parse_qty(m.group(1)) for m in pattern.finditer(clean)]


def _quantity_guard_message(text: str) -> str:
    too_large = [qty for qty in _explicit_quantities(text) if qty > MAX_SINGLE_ACTION_QTY]
    if not too_large:
        return ""
    max_qty = _format_qty(max(too_large))
    return (
        f"⚠️ 수량이 너무 커서 자동 처리하지 않았어요. ({max_qty}개)\n"
        f"한 번에 처리할 수 있는 수량은 최대 {MAX_SINGLE_ACTION_QTY}개입니다.\n"
        "정말 필요한 경우 수량을 나눠서 입력해주세요."
    )


def _strip_price_context(text: str) -> str:
    text = re.sub(r'\d+\s*원\s*짜리', ' ', text)
    text = re.sub(r'\d+\s*원\s*주고', ' ', text)
    text = re.sub(r'\b\d+\s*원\b', ' ', text)
    text = text.replace("오늘", " ").replace("지금", " ")
    return re.sub(r'\s+', ' ', text).strip()


def _normalize_item_name(item: str) -> str:
    item = item.strip()
    item = _strip_price_context(item)
    item = re.sub(r'^(랑|와|과|하고)\s*', '', item)
    item = re.sub(r'\s*(을|를|은|는|이|가)$', '', item)
    item = re.sub(r'^(사고|사서|샀고)\s*', '', item)
    if item == "쌀":
        return "밥"
    return item.strip()


def _known_items() -> set[str]:
    return set(EXPIRY_MAP) | set(ITEM_CALORIES) | {ing for recipe in RECIPES.values() for ing in recipe}


def _find_known_item(text: str) -> str:
    clean = _strip_price_context(text)
    for item in sorted(_known_items(), key=len, reverse=True):
        if item in clean:
            return item
    return ""


def _find_recipe_ingredient_query(text: str) -> str:
    if not any(w in text for w in ["레시피", "만들 수", "만들수", "요리"]):
        return ""
    if not any(w in text for w in ["으로", "로", "가지고", "있는"]):
        return ""
    return _find_known_item(text)


def _format_qty(qty: float) -> str:
    return str(int(qty)) if float(qty).is_integer() else str(qty)


def _parse_items(text: str) -> list[tuple[str, float, str, int]]:
    text = _strip_price_context(text)
    results = []
    unit_pat = "|".join(UNITS)
    pattern = re.compile(
        r'([가-힣a-zA-Z]+(?:\s[가-힣]+)?)\s*'
        r'((?:\d+\.?\d*)|(?:' + '|'.join(KOR_NUMS.keys()) + r'))\s*'
        r'(' + unit_pat + r')?'
    )
    SKIP = {"샀어", "샀다", "먹었어", "했어", "원", "시간", "분", "만원"}
    for m in pattern.finditer(text):
        item = _normalize_item_name(m.group(1))
        if item in SKIP or (len(item) <= 1 and item not in _known_items()):
            continue
        qty = _parse_qty(m.group(2))
        unit = m.group(3) or "개"
        expiry = EXPIRY_MAP.get(item, 7)
        results.append((item, qty, unit, expiry))
    return results


def _parse_items_without_qty(text: str) -> list[tuple[str, float, str, int]]:
    text = _strip_price_context(text)
    item_text = re.sub(
        r'(샀어|샀다|사왔어|사 왔어|구매했어|구매|장봐왔어|장 봐왔어|들여왔어)',
        '',
        text,
    )
    chunks = re.split(r'\s*(?:이랑|랑|와|과|하고|,|，|、|/)\s*', item_text)
    results = []
    for chunk in chunks:
        item = _normalize_item_name(chunk)
        item = re.sub(r'\s+', ' ', item).strip()
        if item and item in _known_items():
            results.append((item, 1.0, "개", EXPIRY_MAP.get(item, 7)))
    return results


def _find_recipe(text: str) -> str:
    for meal in sorted(RECIPES, key=len, reverse=True):
        if meal in text:
            return meal
    return ""


def _parse_amount(text: str) -> int:
    m = re.search(r'(\d+)\s*만\s*(\d{1,4})?\s*원?', text)
    if m:
        return int(m.group(1)) * 10000 + (int(m.group(2)) if m.group(2) else 0)
    m = re.search(r'(\d+)\s*만', text)
    if m:
        return int(m.group(1)) * 10000
    m = re.search(r'(\d+)\s*원', text)
    if m:
        return int(m.group(1))
    m = re.search(r'(\d{4,})', text)
    if m:
        return int(m.group(1))
    return 0


def _parse_hours(text: str) -> float:
    # "3시에 자서 7시에 일어났어" 패턴
    m = re.search(r'(\d+)시.*?자.*?(\d+)시.*?일어', text)
    if m:
        s, w = int(m.group(1)), int(m.group(2))
        return float(w - s if w > s else (24 - s) + w)
    # "새벽 X시에 자서" 같은 표현
    m = re.search(r'새벽\s*(\d+)시.*?(\d+)시.*?일어', text)
    if m:
        s, w = int(m.group(1)), int(m.group(2))
        return float((24 - s) + w)
    h = re.search(r'(\d+\.?\d*)\s*시간', text)
    mnt = re.search(r'(\d+)\s*분', text)
    return (float(h.group(1)) if h else 0) + (float(mnt.group(1)) / 60 if mnt else 0) or 7.0


def _parse_duration_min(text: str) -> int:
    h = re.search(r'(\d+)\s*시간', text)
    m = re.search(r'(\d+)\s*분', text)
    return (int(h.group(1)) * 60 if h else 0) + (int(m.group(1)) if m else 0) or 30


def _detect_expense_category(text: str) -> str:
    for cat, kws in EXPENSE_CATEGORIES.items():
        if any(kw in text for kw in kws):
            return cat
    return "기타"


def _detect_exercise_type(text: str) -> str:
    for ex in EXERCISE_TYPES:
        if ex in text:
            return ex
    return "운동"


def _detect_room(text: str) -> str:
    for r in ROOMS:
        if r in text:
            return r
    return "방"


def _parse_past_date(text: str) -> str:
    """'하루전', '2일전', '어제', '그제' 등을 YYYY-MM-DD로 변환."""
    today = date.today()
    if "그저께" in text or "그제" in text:
        return (today - timedelta(days=2)).isoformat()
    if "어제" in text or "하루 전" in text or "하루전" in text:
        return (today - timedelta(days=1)).isoformat()
    m = re.search(r'(\d+)\s*일\s*전', text)
    if m:
        return (today - timedelta(days=int(m.group(1)))).isoformat()
    return ""


def _parse_multi_cleaning(msg: str) -> list[tuple[str, str]]:
    """
    "하루전 방청소, 2일전 부엌 청소, 3일전 베란다 청소"
    → [(room, date), ...] 반환
    """
    results = []
    # 쉼표나 / 또는 "그리고"로 분리
    chunks = re.split(r'[,，、/]|그리고|또|와|랑', msg)
    for chunk in chunks:
        chunk = chunk.strip()
        if not chunk:
            continue
        past_date = _parse_past_date(chunk)
        room = _detect_room(chunk)
        # "청소" 또는 방 이름이 포함된 청크만 처리
        if any(w in chunk for w in ["청소", "닦았", "정리"] + ROOMS):
            results.append((room, past_date))
    return results


def _split_compound_actions(msg: str) -> list[str]:
    if any(w in msg for w in ["구매했고", "구매했어", "샀고", "사왔고"]) and any(w in msg for w in ["해 먹었어", "해먹었어", "먹었어", "먹을게"]):
        match = re.search(r'(.+?)(?:구매했고|구매했어|샀고|사왔고)\s*(?:,|그리고|이제|지금)?\s*(.+)$', msg)
        if match:
            left, right = match.groups()
            return [f"{left.strip()} 샀어", right.strip()]

    if "내일" in msg and "운동" in msg and any(w in msg for w in ["왔고", "왔어", "하고 왔", "하고왔"]):
        future = msg.split("내일", 1)[1].strip()
        future = re.sub(r'^(은|는|에|엔)\s*', '', future).strip()
        future = future.replace("운동갈", "운동 갈")
        future = re.sub(r'(갈거야|갈 거야|갈 예정이야|갈 예정)', '가야 해', future)
        if "운동" in future and not any(w in future for w in ["가야 해", "해야 해", "해야해"]):
            future = f"{future} 가야 해"
        return ["운동했어", f"내일 {future}"]

    buy_then_eat = re.search(
        r'^(?:(\d+)\s*원\s*주고\s*)?(.+?)\s*사서\s*(?:지금\s*)?(.+)$',
        msg,
    )
    if buy_then_eat and any(w in buy_then_eat.group(3) for w in ["먹었어", "먹었다", "먹을게", "먹을께", "끓여먹", "끓여 먹"]):
        amount, item_part, after = buy_then_eat.groups()
        item = _find_known_item(item_part) or _find_known_item(after)
        if not item:
            return []
        clean_item_part = _strip_price_context(item_part)
        buy_qty = _parse_qty(clean_item_part)
        eat_qty = _parse_qty(after)
        parts = []
        unit_price = re.search(r'(\d+)\s*원\s*짜리', item_part)
        if unit_price:
            parts.append(f"{int(unit_price.group(1)) * int(buy_qty)}원 식비로 썼어")
        elif amount:
            parts.append(f"{amount}원 식비로 썼어")
        parts.append(f"{item} {_format_qty(buy_qty)}개 샀어")
        parts.append(f"{item} {_format_qty(eat_qty)}개 먹었어")
        return parts
    if "사고" in msg and any(w in msg for w in ["먹었어", "먹었다", "먹을게", "먹을께"]):
        left, right = msg.split("사고", 1)
        return [f"{left.strip()} 샀어", right.strip()]
    if "청소했고" in msg and any(w in msg for w in ["썼어", "썼다", "지출했어", "결제했어"]):
        left, right = msg.split("청소했고", 1)
        room = _detect_room(left)
        return [f"{room} 청소했어", right.strip()]
    return []


def _detect_trash_type(text: str) -> str:
    for t in TRASH_TYPES:
        if t in text:
            return t
    return "일반쓰레기"


def _detect_supply(text: str) -> str:
    for s in SUPPLY_KEYWORDS:
        if s in text:
            return s
    return ""


def _detect_income_source(text: str) -> str:
    for s in INCOME_SOURCES:
        if s in text:
            return s
    return "수입"


def _detect_bill_type(text: str) -> str:
    for bt in BILL_TYPES:
        if bt in text:
            return bt
    return "기타"


def _detect_due_date(text: str) -> str:
    today = date.today()
    if "오늘" in text:
        return today.isoformat()
    if "내일" in text:
        return (today + timedelta(days=1)).isoformat()
    if "모레" in text:
        return (today + timedelta(days=2)).isoformat()
    if any(w in text for w in ["이번 주", "이번주"]):
        return (today + timedelta(days=7)).isoformat()
    m = re.search(r'(\d+)\s*(일|주)\s*(후|뒤|안에)', text)
    if m:
        n = int(m.group(1)) * (7 if m.group(2) == "주" else 1)
        return (today + timedelta(days=n)).isoformat()
    return ""


def _check_recipe_ingredients(meal_name: str) -> str:
    from database import get_conn
    recipe = RECIPES.get(meal_name)
    if not recipe:
        return f"'{meal_name}' 레시피 정보가 없어요."
    with get_conn() as conn:
        inv = {r["item"]: r["quantity"]
               for r in conn.execute("SELECT item, quantity FROM fridge").fetchall()}
    have = [f"  ✅ {ing} ({qty}개 필요, {inv.get(ing,0)}개 있음)"
            for ing, qty in recipe.items() if inv.get(ing, 0) >= qty]
    need = [f"  ❌ {ing} ({qty}개 필요, {inv.get(ing,0)}개 있음)"
            for ing, qty in recipe.items() if inv.get(ing, 0) < qty]
    lines = [f"🍳 {meal_name} 재료 현황\n"] + have + need
    if not need:
        lines += [f"\n✅ 재료 충분! 지금 바로 만들 수 있어요.",
                  f"→ '{meal_name} 만들어 먹었어' 라고 하면 재료 차감할게요."]
    else:
        lines.append(f"\n🛒 {len(need)}가지 재료가 부족해요.")
    return "\n".join(lines)


# ══════════════════════════════════════════════════════════════
#  인텐트 감지 — 우선순위 순서로 배치 (구체적인 것 먼저)
# ══════════════════════════════════════════════════════════════

def _detect_intent(msg: str) -> str:
    # ── 1단계: 복합 키워드 (가장 구체적) ──────────────────────

    # 인사
    if any(w in msg for w in ["안녕", "하이", "안녕하세요", "ㅎㅇ", "좋은 아침", "좋은아침", "굿모닝", "반가워"]):
        return "greeting"

    # 수입 (월급/용돈 + 들어왔어/받았어)
    if any(s in msg for s in INCOME_SOURCES):
        if any(w in msg for w in ["들어왔어", "들어왔다", "받았어", "받았다", "입금", "들어온"]):
            return "income_add"
        if any(w in msg for w in ["현황", "얼마", "잔액", "가계부"]):
            return "income_status"

    # 공과금 납부 (요금 종류 + 납부 동사)
    if any(bt in msg for bt in BILL_TYPES):
        if any(w in msg for w in ["냈어", "납부", "처리했어", "냈다", "결제했어"]):
            return "bill_pay"
        if _parse_amount(msg) > 0:
            return "bill_add"
        if any(w in msg for w in ["현황", "언제", "미납", "확인"]):
            return "bill_status"

    # 택배 (택배/배송/소포 필수 포함)
    if any(w in msg for w in PACKAGE_WORDS):
        if any(w in msg for w in ["주문했어", "주문했다", "시켰어", "등록", "신청했어"]):
            return "package_add"
        if any(w in msg for w in ["왔어", "도착", "받았어", "왔다"]):
            return "package_arrived"
        if any(w in msg for w in ["현황", "언제", "조회", "어디", "뭐 시켰", "뭐 왔"]):
            return "package_status"

    # 분리수거 (분리수거/재활용 + 행동)
    if any(w in msg for w in ["분리수거", "재활용"]):
        if any(w in msg for w in ["했어", "냈어", "버렸어", "내놨어", "완료"]):
            return "trash_log"
        return "trash_status"

    # 요리/레시피 (요리 동사)
    if any(w in msg for w in ["만들어 먹", "해먹었", "요리했어", "볶아 먹", "구워 먹", "끓여 먹",
                               "만들었어", "조리했어", "해먹음", "만들어 먹음", "요리해 먹"]):
        return "cook"

    # 청소 추천
    if any(w in msg for w in ["청소 추천", "뭐 청소", "청소 계획", "청소 순서", "오늘 청소"]):
        return "cleaning_suggest"

    # 청소 (완료 동사 또는 과거 표현)
    if any(w in msg for w in ["청소했어", "청소했다", "청소 완료", "청소함", "청소했음",
                               "닦았어", "청소 끝", "청소 다 했어", "걸레질했어", "청소 끝냈어"]):
        return "cleaning"
    # 과거 날짜 + 청소
    if any(w in msg for w in ["일전", "어제", "그제", "그저께"]) and "청소" in msg:
        return "cleaning"
    # 방 이름 + 청소 (완료 동사 없어도)
    if "청소" in msg and any(r in msg for r in ROOMS):
        return "cleaning"

    # 세탁 (완료 동사)
    if any(w in msg for w in ["빨래했어", "세탁했어", "빨래 완료", "세탁 완료",
                               "빨래함", "세탁기 돌렸어", "빨래 돌렸어", "건조했어",
                               "빨래 다 됐어", "세탁 끝냈어", "빨래 끝냈어"]):
        return "laundry"

    # 운동 — 특정 종류 또는 "운동" 단어 + 시간/완료
    if any(ex in msg for ex in EXERCISE_TYPES):
        if any(w in msg for w in ["했어", "했다", "완료", "함", "뛰었어", "탔어", "다녀왔어"]):
            return "exercise_log"
    if "운동" in msg and any(w in msg for w in ["했어", "했다", "완료", "다녀왔어", "함"]):
        return "exercise_log"
    if "운동" in msg and re.search(r'\d+\s*(분|시간)', msg):
        return "exercise_log"
    if any(w in msg for w in ["운동했어", "운동 완료", "운동 다녀왔어", "헬스장 다녀왔어",
                               "분 뛰었어", "시간 뛰었어", "분 운동", "시간 운동"]):
        return "exercise_log"

    # 수면 (수면 관련)
    if any(w in msg for w in ["시간 잤어", "잠을 잤어", "수면했어", "자서", "일어났어",
                               "기상했어", "잘 잤어", "못 잤어", "새벽에 잠들었어", "잠들었어"]):
        return "sleep_log"
    if re.search(r'\d+\s*시간\s*잤', msg):
        return "sleep_log"

    # 쓰레기 (쓰레기 + 버렸어)
    if any(t in msg for t in TRASH_TYPES) and any(w in msg for w in ["버렸어", "냈어", "내놨어", "버렸다"]):
        return "trash_log"

    # 생활용품 구매
    if _detect_supply(msg) and any(w in msg for w in ["샀어", "구매", "샀다", "들여왔어"]):
        return "supply_add"
    if _detect_supply(msg) and any(w in msg for w in ["다 썼어", "없어", "떨어졌어", "소진", "다 떨어져"]):
        return "supply_use"

    # 식재료 구매
    if any(w in msg for w in ["샀어", "사왔어", "구매했어", "샀다", "장봐왔어", "사 왔어", "들여왔어"]):
        return "purchase"

    # 칼로리를 고려한 메뉴 추천은 조회가 아니라 추천 의도입니다.
    if "칼로리" in msg and any(w in msg for w in ["추천", "메뉴", "저녁", "점심", "아침", "먹을까"]):
        return "suggest_meal"

    # 칼로리 조회 — "먹었어" 포함 문장보다 먼저 체크
    if any(w in msg for w in ["칼로리", "오늘 먹은 거", "식사 기록 보여"]):
        return "calories"
    if re.search(r'얼마나\s*먹었|얼마\s*먹었|몇\s*칼로리', msg):
        return "calories"

    # 소비/식사 (먹었어/먹을게/마셨어)
    if _find_recipe(msg) and any(w in msg for w in ["먹을게", "먹을께", "먹었어", "먹었다", "먹음", "먹었음"]):
        return "consume"
    if any(w in msg for w in ["먹었어", "먹었다", "먹을게", "먹을께", "마셨어", "다 먹었", "먹음", "먹었음", "소비했어"]):
        return "consume"

    # 지출
    if any(w in msg for w in ["썼어", "지출했어", "결제했어", "썼다", "계산했어", "돈 나갔어"]):
        if _parse_amount(msg) > 0:
            return "expense_add"

    # ── 2단계: 조회/현황 키워드 ───────────────────────────────

    # 할 일 조회 — "뭐 있어"보다 먼저 체크
    if any(w in msg for w in ["할 일", "해야 할", "오늘 할 거", "일정 뭐", "뭐 해야", "할일", "할일 뭐"]):
        return "todo_list"

    if "냉장고" in msg and any(w in msg for w in ["비워", "비우", "초기화", "싹 지워", "전부 지워", "다 지워"]):
        return "fridge_clear"
    if any(w in msg for w in ["냉장고", "재고", "뭐 있어", "뭐가 있어", "상태 보여", "재료 뭐"]):
        return "fridge_status"
    if any(w in msg for w in ["유통기한", "만료", "곧 떨어져", "오래된 거", "빨리 먹어야"]):
        return "expiry_check"
    if any(w in msg for w in ["뭐 먹을까", "메뉴 추천", "저녁 뭐", "점심 뭐", "아침 뭐",
                               "뭐 해먹", "오늘 뭐 먹", "먹고 싶어", "먹고싶어"]):
        return "suggest_meal"
    if _find_recipe_ingredient_query(msg):
        return "ingredient_recipes"
    if "레시피" in msg and any(w in msg for w in ["전체", "목록", "리스트", "보여", "알려", "뭐 있어", "가지고"]):
        return "recipe_list"
    if any(w in msg for w in ["먹을래"]):
        # 특정 레시피 이름 있으면 recipe_check
        if any(meal in msg for meal in RECIPES):
            return "recipe_check"
        return "suggest_meal"
    if any(w in msg for w in ["재료 뭐 필요", "재료 있어", "만들 수 있어", "뭐 필요해", "재료 확인"]):
        return "recipe_check"
    if any(w in msg for w in ["장보기", "장볼", "사야", "부족한 거", "리스트", "뭐 사야"]):
        return "shopping"
    if any(w in msg for w in ["오늘 먹은 거", "식사 기록 보여"]):
        return "calories"
    if any(w in msg for w in ["청소 현황", "청소 언제", "마지막 청소", "청소 상태", "청소 얼마나"]):
        return "cleaning_status"
    if any(w in msg for w in ["빨래 언제", "세탁 언제", "빨래 현황", "세탁 현황", "마지막 빨래",
                               "빨래 얼마나", "빨래 해야"]):
        return "laundry_status"
    if any(w in msg for w in ["공과금 현황", "요금 현황", "납부 현황", "미납", "공과금 얼마"]):
        return "bill_status"
    if any(w in msg for w in ["지출 얼마", "식비 얼마", "이번달 얼마", "이번달 지출",
                               "이번 달 얼마", "얼마나 썼", "소비 현황", "지출 현황"]):
        return "expense_summary"
    if any(w in msg for w in ["잔액", "가계부", "수입 현황", "이번달 수입", "남은 돈", "얼마 남았"]):
        return "income_status"
    if any(w in msg for w in ["운동 현황", "이번주 운동", "운동 얼마나", "운동 기록", "이번 주 운동"]):
        return "exercise_summary"
    if any(w in msg for w in ["수면 현황", "수면 기록", "얼마나 잤어", "잠 얼마나", "수면 평균", "평균 수면"]):
        return "sleep_summary"
    if any(w in msg for w in ["분리수거 현황", "쓰레기 현황", "재활용 현황", "분리수거 언제"]):
        return "trash_status"
    if any(w in msg for w in ["생활용품", "용품 현황", "용품 뭐", "생필품"]):
        return "supply_status"
    if any(w in msg for w in ["요약", "보고서", "정리해줘", "리포트", "하루 요약", "오늘 요약"]):
        return "report"
    if any(w in msg for w in ["오늘 추천", "오늘의 추천", "recommendation", "추천 액션"]):
        return "recommendation"
    if any(w in msg for w in ["도움말", "뭐 할 수 있어", "기능", "어떻게 사용", "사용법"]):
        return "help"

    # ── 3단계: 할 일 (광범위해서 마지막) ─────────────────────
    if any(w in msg for w in ["해야 해", "해야해", "기억해줘", "잊지 마", "할 일 추가",
                               "가야 해", "가야해", "해야 함", "잊지마"]):
        return "todo_add"
    if any(w in msg for w in ["완료했어", "끝냈어", "처리했어", "갔다 왔어", "해결했어", "다 했어"]):
        return "todo_done"

    return "unknown"


def _detect_intent_with_confidence(msg: str) -> tuple[str, float]:
    """Return the existing rule-based intent with a conservative confidence.

    This keeps the current NLU behavior intact while creating a routing point
    for an optional LLM fallback. The LLM path is only considered for unknown
    or broad/ambiguous advisory requests.
    """
    intent = _detect_intent(msg)
    if intent == "unknown":
        return intent, 0.0

    high_confidence = {
        "purchase", "cook", "consume", "cleaning", "laundry",
        "package_add", "package_arrived", "bill_pay", "bill_add",
        "expense_add", "income_add", "exercise_log", "supply_add",
        "supply_use", "todo_add", "todo_done", "sleep_log", "trash_log",
    }
    normal_confidence = {
        "fridge_status", "fridge_clear", "cleaning_status", "cleaning_suggest",
        "laundry_status", "package_status", "bill_status",
        "expense_summary", "income_status", "exercise_summary",
        "supply_status", "todo_list", "sleep_summary", "trash_status",
        "expiry_check", "shopping", "calories", "help", "greeting", "recipe_list",
        "ingredient_recipes",
    }

    ambiguous_words = [
        "조언", "패턴", "생활패턴", "같이 보고", "종합", "추천해줘",
        "빨리 먹어야", "가볍게", "피곤", "상태 알려줘", "많이 쓴",
    ]
    if intent in high_confidence:
        return intent, 0.95
    if intent == "cleaning_suggest":
        return intent, 0.85
    if any(word in msg for word in ambiguous_words):
        return intent, 0.65
    if intent in normal_confidence:
        return intent, 0.85
    if intent in {"suggest_meal", "recipe_check", "report", "recommendation"}:
        return intent, 0.85
    return intent, 0.65


# ══════════════════════════════════════════════════════════════
#  에이전트
# ══════════════════════════════════════════════════════════════

class RuleBasedAgent:
    def send(self, message: str, include_debug: bool = True) -> str:
        msg = message.strip()
        parts = _split_compound_actions(msg)
        if parts:
            reply = "\n\n".join(self.send(part, include_debug=False) for part in parts)
            return self._with_processing_info(
                reply,
                "compound",
                0.95,
                "Rule-Based 복합 처리",
                parts,
            ) if include_debug else reply
        intent, confidence = _detect_intent_with_confidence(msg)
        if confidence < 0.85 or intent == "unknown":
            reply = self._llm_fallback_placeholder(msg, intent, confidence)
            return self._with_processing_info(
                reply,
                intent,
                confidence,
                "LLM fallback 시도",
            ) if include_debug else reply
        reply = self._handle(intent, msg)
        return self._with_processing_info(
            reply,
            intent,
            confidence,
            "Rule-Based 기능으로 처리됨",
        ) if include_debug else reply

    def _with_processing_info(
        self,
        reply: str,
        intent: str,
        confidence: float,
        route: str,
        parts=None,
    ) -> str:
        if reply.startswith("⚠️ 수량이 너무 커서"):
            status = "🛡️ Guardrail로 차단됨"
        else:
            status = "✅ 기능으로 처리됨" if confidence >= 0.85 and intent != "unknown" else "⚠️ 기능 확정 실패"
        lines = [
            "🧠 처리 정보",
            f"- intent: {intent}",
            f"- confidence: {confidence:.2f}",
            f"- 처리 경로: {route}",
            f"- 결과: {status}",
        ]
        if parts:
            lines.append("- 나눈 문장: " + " / ".join(parts))
        return "\n".join(lines) + "\n\n" + reply

    def _handle(self, intent: str, msg: str) -> str:  # noqa: C901

        # ── 냉장고 구매 ──────────────────────────────────────
        if intent == "purchase":
            guard = _quantity_guard_message(msg)
            if guard:
                return guard
            supply = _detect_supply(msg)
            if supply:
                qty = _parse_qty(msg)
                return add_supply(supply, qty)
            items = _parse_items(msg)
            if not items:
                items = _parse_items_without_qty(msg)
            if not items:
                return "어떤 재료를 얼마나 샀는지 알려주세요!\n예) 계란 10개, 우유 1개 샀어"
            results = [add_to_fridge(item, qty, unit, expiry) for item, qty, unit, expiry in items]
            result = "\n".join(results)
            fridge = get_fridge_status()
            if "⚠️" in fridge:
                result += "\n\n" + "\n".join(l for l in fridge.splitlines() if "⚠️" in l)
            return result

        # ── 요리 ─────────────────────────────────────────────
        if intent == "cook":
            guard = _quantity_guard_message(msg)
            if guard:
                return guard
            meal = _find_recipe(msg)
            if meal:
                return cook_meal(meal) + f"\n\n{get_today_calories()}"
            return "어떤 요리를 하셨나요? 레시피 이름을 포함해 말해주세요.\n예) '계란 볶음밥 만들어 먹었어'"

        # ── 소비 ─────────────────────────────────────────────
        if intent == "consume":
            guard = _quantity_guard_message(msg)
            if guard:
                return guard
            meal = _find_recipe(msg)
            if meal and (" " in meal or any(w in msg for w in ["요리", "만들", "해먹", "볶아", "끓여", "구워"])):
                return cook_meal(meal) + f"\n\n{get_today_calories()}"

            items = _parse_items(msg)
            if items:
                lines = [remove_from_fridge(item, qty) for item, qty, _, _ in items]
                for item, qty, _, _ in items:
                    cal = ITEM_CALORIES.get(item, 0)
                    if cal:
                        log_meal_calories(item, int(cal * qty))
                return "\n".join(lines) + f"\n\n{get_today_calories()}"

            if meal:
                return cook_meal(meal) + f"\n\n{get_today_calories()}"
            for meal, cal in RECIPE_CALORIES.items():
                if meal in msg:
                    log_meal_calories(meal, cal)
                    return f"✅ {meal} ({cal}kcal) 기록!\n\n{get_today_calories()}"
            for item, cal in ITEM_CALORIES.items():
                if item in msg:
                    qty = _parse_qty(msg)
                    remove_from_fridge(item, qty)
                    log_meal_calories(item, int(cal * qty))
                    return f"✅ {item} {qty}개 소비!\n\n{get_today_calories()}"
            return "뭘 먹었는지 알려주세요!\n예) 계란 2개 먹었어, 라면 먹었어"

        # ── 청소 ─────────────────────────────────────────────
        if intent == "cleaning":
            # 여러 방 + 과거 날짜 한 번에 처리
            entries = _parse_multi_cleaning(msg)
            if entries:
                results = [log_cleaning(room, d) for room, d in entries]
                return "\n".join(results) + "\n\n수고하셨어요! 💪\n\n" + get_cleaning_status()
            # 단일 방
            room = _detect_room(msg)
            past = _parse_past_date(msg)
            return log_cleaning(room, past) + "\n수고하셨어요! 깨끗하겠네요 ✨"

        if intent == "cleaning_status":
            return get_cleaning_status()

        if intent == "cleaning_suggest":
            return suggest_cleaning()

        # ── 세탁 ─────────────────────────────────────────────
        if intent == "laundry":
            t = "건조" if "건조" in msg else ("정리" if "정리" in msg else "세탁")
            return log_laundry(t) + "\n빨래하느라 고생하셨어요! 👕"

        if intent == "laundry_status":
            return get_laundry_status()

        # ── 택배 ─────────────────────────────────────────────
        if intent == "package_add":
            name_raw = msg
            for w in ["주문했어", "주문했다", "시켰어", "등록", "신청했어"] + PACKAGE_WORDS:
                name_raw = name_raw.replace(w, "")
            name = name_raw.strip() or "택배"
            days = int(m.group(1)) if (m := re.search(r'(\d+)\s*일', msg)) else 3
            return add_package(name, days)

        if intent == "package_arrived":
            name_raw = msg
            for w in ["왔어", "도착", "받았어", "왔다"] + PACKAGE_WORDS:
                name_raw = name_raw.replace(w, "")
            name = name_raw.strip()
            return mark_package_arrived(name)

        if intent == "package_status":
            return get_packages()

        # ── 공과금 ───────────────────────────────────────────
        if intent == "bill_pay":
            btype = _detect_bill_type(msg)
            return pay_bill(btype)

        if intent == "bill_add":
            btype = _detect_bill_type(msg)
            amount = _parse_amount(msg)
            if amount == 0:
                return f"💡 {btype} 요금이 얼마인지 알려주세요!\n예) 전기요금 45000원"
            return add_bill(btype, amount)

        if intent == "bill_status":
            return get_bills()

        # ── 지출 ─────────────────────────────────────────────
        if intent == "expense_add":
            amount = _parse_amount(msg)
            category = _detect_expense_category(msg)
            desc = re.sub(r'\d+\s*(만?\s*원|만)', '', msg)
            desc = re.sub(r'(썼어|썼다|지출|결제|계산|돈 나갔어)', '', desc).strip() or "지출"
            return add_expense(desc, amount, category)

        if intent == "expense_summary":
            period = "weekly" if any(w in msg for w in ["이번주", "이번 주", "주간"]) else "monthly"
            return get_expense_summary(period)

        # ── 수입 ─────────────────────────────────────────────
        if intent == "income_add":
            source = _detect_income_source(msg)
            amount = _parse_amount(msg)
            if amount == 0:
                return f"💰 {source}이 얼마인지 알려주세요!\n예) 월급 300만원 들어왔어"
            return add_income(source, amount) + f"\n\n{get_balance_summary()}"

        if intent == "income_status":
            return get_balance_summary()

        # ── 운동 ─────────────────────────────────────────────
        if intent == "exercise_log":
            ex_type = _detect_exercise_type(msg)
            duration = _parse_duration_min(msg)
            return log_exercise(ex_type, duration)

        if intent == "exercise_summary":
            return get_exercise_summary()

        # ── 생활용품 ─────────────────────────────────────────
        if intent == "supply_add":
            supply = _detect_supply(msg)
            if not supply:
                supply = re.sub(r'(샀어|구매|추가|들여왔어)', '', msg).strip()
            qty = _parse_qty(msg)
            return add_supply(supply, qty)

        if intent == "supply_use":
            supply = _detect_supply(msg)
            return use_supply(supply) if supply else "어떤 용품이 다 떨어졌나요?"

        if intent == "supply_status":
            return get_supplies()

        # ── 할 일 ────────────────────────────────────────────
        if intent == "todo_add":
            due = _detect_due_date(msg)
            task = re.sub(r'(해야 해|해야해|기억해줘|잊지 마|잊지마|할 일 추가|가야 해|가야해|해야 함)', '', msg)
            task = re.sub(r'(오늘|내일|모레|까지|이번 주|이번주|\d+일 후|\d+주 후)', '', task).strip() or msg
            return add_todo(task, due)

        if intent == "todo_done":
            task = re.sub(r'(완료했어|다 했어|끝냈어|처리했어|갔다 왔어|해결했어)', '', msg).strip()
            return complete_todo(task)

        if intent == "todo_list":
            return get_todos()

        # ── 수면 ─────────────────────────────────────────────
        if intent == "sleep_log":
            hours = _parse_hours(msg)
            quality = ("좋음" if any(w in msg for w in ["잘 잤어", "잘 잤다", "깊이", "푹", "잘 잠"])
                       else "나쁨" if any(w in msg for w in ["못 잤어", "힘들게", "설쳤어", "잠 못", "별로"])
                       else "보통")
            return log_sleep(hours, quality)

        if intent == "sleep_summary":
            return get_sleep_summary()

        # ── 분리수거 ─────────────────────────────────────────
        if intent == "trash_log":
            return log_trash(_detect_trash_type(msg))

        if intent == "trash_status":
            return get_trash_status()

        # ── 냉장고/식사 ──────────────────────────────────────
        if intent == "fridge_clear":
            return clear_fridge()

        if intent == "fridge_status":
            return get_fridge_status()

        if intent == "expiry_check":
            return get_expiring_items()

        if intent == "suggest_meal":
            for meal in RECIPES:
                if meal in msg:
                    return _check_recipe_ingredients(meal)
            if "칼로리" in msg:
                return suggest_meals_with_calorie_context() + f"\n\n{get_today_calories()}"
            return suggest_meals() + f"\n\n{get_today_calories()}"

        if intent == "recipe_check":
            for meal in RECIPES:
                if meal in msg:
                    return _check_recipe_ingredients(meal)
            return suggest_meals()

        if intent == "recipe_list":
            return list_all_recipes()

        if intent == "ingredient_recipes":
            ingredient = _find_recipe_ingredient_query(msg)
            return list_recipes_by_ingredient(ingredient) if ingredient else list_all_recipes()

        if intent == "shopping":
            return get_shopping_list()

        if intent == "calories":
            return get_today_calories()

        # ── 보고서 ───────────────────────────────────────────
        if intent == "report":
            period = "weekly" if any(w in msg for w in ["주간", "이번 주", "이번주", "한 주"]) else "daily"
            return generate_report(period)

        if intent == "recommendation":
            return get_today_recommendations()

        if intent == "help":
            return self._help()

        if intent == "greeting":
            return "안녕하세요! 무엇을 도와드릴까요?"

        return self._smart_fallback(msg)

    def _smart_fallback(self, msg: str) -> str:
        """이해 못 한 경우 유사 기능 힌트 제공."""
        hints = []
        if any(c.isdigit() for c in msg) and "원" in msg:
            hints.append("💰 금액이 포함됐네요. '지출'인가요? → '편의점 3500원 썼어'")
        if any(w in msg for w in ["먹", "식", "밥", "음식"]):
            hints.append("🍽️ 식사 관련인가요? → '라면 먹었어' 또는 '오늘 뭐 먹을까?'")
        if any(w in msg for w in ["청소", "빨래", "정리"]):
            hints.append("🧹 청소/세탁인가요? → '화장실 청소했어' 또는 '빨래했어'")
        if hints:
            return "잘 이해 못 했어요. 이런 뜻인가요?\n\n" + "\n".join(hints) + '\n\n"도움말" 이라고 하면 전체 기능을 볼 수 있어요.'
        return '잘 이해 못 했어요. "도움말" 이라고 하면 사용법을 알려드릴게요!'

    def _llm_fallback_placeholder(self, msg: str, intent: str, confidence: float) -> str:
        """Route ambiguous requests through the optional Gemini fallback."""
        from llm_agent import infer_llm_action
        from llm_actions import handle_llm_action

        action = infer_llm_action(msg)
        if action.get("intent") == "unknown":
            return (
                "🤖 LLM fallback으로 넘길 수 있는 문장이지만 지금은 처리하지 않았어요.\n"
                f"rule intent: {intent} / confidence: {confidence:.2f}\n"
                f"fallback reason: {action.get('error', 'unknown')}\n\n"
                "기존 rule-based 기능은 그대로 동작합니다. 더 구체적으로 말해주면 바로 처리할게요."
            )
        return handle_llm_action(action, msg)

    def _help(self) -> str:
        return """🏠 ROOM-OS 사용법

🧊 냉장고/식사
  • "계란 10개, 우유 1개 샀어"  → 냉장고 입고
  • "라면 먹었어"  → 재고 차감 + 칼로리 기록
  • "계란 볶음밥 만들어 먹었어"  → 레시피 재료 자동 차감
  • "냉장고 비워줘"  → 냉장고 재고 전체 삭제
  • "냉장고 상태 보여줘"  /  "유통기한 확인해줘"
  • "오늘 저녁 뭐 먹을까?"  /  "파스타 재료 있어?"
  • "전체 레시피 보여줘"  → 가지고 있는 모든 레시피 확인
  • "장보기 리스트"  /  "오늘 칼로리 얼마야?"

🧹 청소/세탁
  • "화장실 청소했어"  /  "방 청소했어"
  • "하루전 방청소, 2일전 부엌 청소"  → 과거 날짜로 여러 방 한 번에 기록
  • "오늘 청소 추천해줘"  → 가장 오래된 공간 우선순위 추천
  • "청소 현황"  /  "빨래했어"  /  "세탁 현황"

📦 택배
  • "쿠팡 택배 주문했어"  /  "택배 왔어"  /  "택배 현황"

💡 공과금
  • "전기요금 45000원"  /  "가스요금 냈어"  /  "공과금 현황"

💰 수입/지출
  • "월급 300만원 들어왔어"  /  "용돈 50만원 받았어"
  • "편의점 3500원 썼어"  /  "이번달 지출 얼마야?"
  • "잔액 얼마야?"  /  "가계부 보여줘"

💪 운동
  • "달리기 30분 했어"  /  "헬스 1시간 했어"
  • "이번주 운동 현황"

🌙 수면
  • "오늘 7시간 잤어"
  • "어제 3시에 자서 오늘 7시에 일어났어"
  • "수면 현황"

♻️ 분리수거
  • "플라스틱 분리수거 했어"  /  "분리수거 현황"

🧴 생활용품
  • "샴푸 샀어"  /  "세제 다 떨어졌어"  /  "생활용품 현황"

📝 할 일
  • "내일 도서관 가야해"  /  "도서관 갔다 왔어"  /  "할 일 뭐 있어?"

📊 보고서
  • "오늘 요약해줘"  /  "이번주 보고서" """


_agent_instance = None


def get_agent():
    global _agent_instance
    if _agent_instance is None:
        _agent_instance = RuleBasedAgent()
    return _agent_instance
