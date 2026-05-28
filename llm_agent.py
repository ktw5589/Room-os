import json
import os
import re
from typing import Any

from dotenv import load_dotenv


ALLOWED_INTENTS = {
    "add_fridge_item",
    "consume_fridge_item",
    "fridge_status",
    "recipe_recommend",
    "cleaning_log",
    "laundry_log",
    "package_add",
    "package_arrived",
    "utility_bill_add",
    "expense_add",
    "income_add",
    "sleep_log",
    "exercise_log",
    "todo_add",
    "todo_list",
    "daily_summary",
    "weekly_report",
    "recommendation",
    "unknown",
}


def _unknown(reason: str = "") -> dict[str, Any]:
    return {
        "intent": "unknown",
        "entities": {},
        "confidence": 0.0,
        "requires_db": False,
        "reply_style": "short",
        "error": reason,
    }


def _strip_code_fence(text: str) -> str:
    text = text.strip()
    fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, flags=re.DOTALL)
    return fenced.group(1).strip() if fenced else text


def parse_llm_json(text: str) -> dict[str, Any]:
    try:
        data = json.loads(_strip_code_fence(text))
    except Exception:
        return _unknown("json_parse_failed")

    if not isinstance(data, dict):
        return _unknown("json_not_object")

    intent = data.get("intent", "unknown")
    invalid_intent = intent not in ALLOWED_INTENTS
    if intent not in ALLOWED_INTENTS:
        intent = "unknown"

    entities = data.get("entities")
    confidence = data.get("confidence", 0.0)
    try:
        confidence = float(confidence)
    except (TypeError, ValueError):
        confidence = 0.0

    return {
        "intent": intent,
        "entities": entities if isinstance(entities, dict) else {},
        "confidence": 0.0 if invalid_intent else max(0.0, min(confidence, 1.0)),
        "requires_db": bool(data.get("requires_db", True)),
        "reply_style": data.get("reply_style", "short") if isinstance(data.get("reply_style", "short"), str) else "short",
    }


def infer_llm_action(message: str) -> dict[str, Any]:
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or api_key in {"your_gemini_api_key_here", "여기에_API_키_입력"}:
        return _unknown("missing_gemini_api_key")
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    try:
        from google import genai
    except Exception:
        return _unknown("google_genai_not_installed")

    prompt = f"""
너는 ROOM-OS의 자연어 해석 모듈이다.
사용자의 한국어 문장을 읽고 intent/action JSON만 출력한다.
JSON 외의 설명 문장은 절대 출력하지 않는다.
확실하지 않으면 intent는 unknown으로 둔다.
DB 저장/삭제를 직접 했다고 말하지 않는다.
날짜, 수량, 금액, 음식명, 장소, 카테고리 등은 entities에 넣는다.
사용자의 요청이 복합적이면 primary intent를 하나 고르고, 필요한 정보는 entities에 넣는다.

허용 intent:
{", ".join(sorted(ALLOWED_INTENTS))}

반환 형식:
{{
  "intent": "...",
  "entities": {{}},
  "confidence": 0.0,
  "requires_db": true,
  "reply_style": "short"
}}

사용자 문장:
{message}
""".strip()

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model,
            contents=prompt,
        )
        return parse_llm_json(getattr(response, "text", "") or "")
    except Exception:
        return _unknown("gemini_call_failed")
