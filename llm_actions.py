from typing import Any

from tools import (
    add_expense,
    add_income,
    add_todo,
    generate_report,
    get_todos,
    log_sleep,
    suggest_meals,
)


def _amount(value: Any) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return 0


def _hours(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def handle_llm_action(action: dict[str, Any], original_message: str) -> str:
    """Map validated LLM JSON to existing ROOM-OS backend tools.

    The LLM never touches SQLite directly. It only proposes an intent/entities
    payload, and this function decides which safe backend tool to call.
    """
    intent = action.get("intent", "unknown")
    entities = action.get("entities") if isinstance(action.get("entities"), dict) else {}

    if intent == "recipe_recommend":
        return suggest_meals()

    if intent == "daily_summary":
        return generate_report("daily")

    if intent == "weekly_report":
        return generate_report("weekly")

    if intent == "expense_add":
        amount = _amount(entities.get("amount"))
        if amount <= 0:
            return "지출 금액을 찾지 못했어요. 예) 편의점 3500원 썼어"
        description = str(entities.get("description") or entities.get("item") or original_message)
        category = str(entities.get("category") or "기타")
        return add_expense(description, amount, category)

    if intent == "income_add":
        amount = _amount(entities.get("amount"))
        if amount <= 0:
            return "수입 금액을 찾지 못했어요. 예) 월급 300만원 들어왔어"
        source = str(entities.get("source") or "수입")
        return add_income(source, amount)

    if intent == "sleep_log":
        hours = _hours(entities.get("hours"))
        if hours <= 0:
            return "수면 시간을 찾지 못했어요. 예) 오늘 7시간 잤어"
        quality = str(entities.get("quality") or "보통")
        return log_sleep(hours, quality)

    if intent == "todo_add":
        task = str(entities.get("task") or entities.get("title") or "").strip()
        if not task:
            return "할 일 내용을 찾지 못했어요. 예) 내일 도서관 가야해"
        due_date = str(entities.get("due_date") or "")
        return add_todo(task, due_date)

    if intent == "todo_list":
        return get_todos()

    if intent == "recommendation":
        from tools import get_today_recommendations

        return get_today_recommendations()

    return (
        "아직 이 문장은 안전하게 처리할 수 있는 intent로 확정하지 못했어요.\n"
        "조금 더 구체적으로 말해주면 기존 rule-based 기능으로 처리할게요."
    )
