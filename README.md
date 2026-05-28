# ROOM-OS

ROOM-OS는 자취생을 위한 로컬 생활관리 에이전트 웹앱입니다. FastAPI, SQLite, HTML/CSS/Vanilla JS 기반으로 동작하며, 기본 생활관리 명령은 Rule-Based NLU로 빠르게 처리합니다.

## 실행

```bash
cd /Users/taewony5589/CODING/room-agent-gemini-fallback
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```

브라우저에서 `http://127.0.0.1:8000`을 엽니다.

Gemini fallback을 사용하려면 `.env` 파일을 만들고 무료 Gemini API 키를 넣습니다. 키는 코드에 직접 쓰지 않고, `.gitignore`에 포함된 `.env`에만 보관합니다.

```bash
cp .env.example .env
```

`.env`:

```bash
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash
```

API 키가 없어도 기존 rule-based 기능은 그대로 동작합니다.

## ROOM-OS Hybrid Agent Architecture

### 1. 문제 정의

자취 생활에서는 냉장고 재고, 식사, 청소, 세탁, 택배, 공과금, 운동, 수면, 지출, 수입, 할 일을 계속 기억하고 관리해야 합니다. ROOM-OS는 사용자의 한국어 자연어 입력을 생활관리 action으로 바꾸고, SQLite에 장기 기록으로 저장합니다.

### 2. 기존 Rule-Based NLU를 채택한 이유

생활관리 명령 대부분은 패턴이 명확합니다. 예를 들어 “라면 3개 샀어”, “어제 방 청소했어”, “오늘 12000원 썼어” 같은 입력은 LLM 없이도 빠르고 안정적으로 처리할 수 있습니다. 그래서 ROOM-OS는 기본 경로를 Rule-Based NLU로 유지합니다.

### 3. Rule-Based 방식의 한계

복합적이거나 애매한 문장은 단순 키워드 매칭으로 의도를 놓칠 수 있습니다. 예를 들어 “냉장고에 있는 것 중에서 빨리 먹어야 하는 걸로 저녁 추천해줘”는 냉장고 상태 조회, 유통기한 확인, 레시피 추천이 섞여 있습니다. 이런 입력은 LLM fallback이 더 자연스럽게 intent와 entities를 뽑을 수 있습니다.

### 4. Gemini LLM Fallback을 추가한 이유

ROOM-OS는 모든 요청을 LLM으로 보내지 않습니다. 명확한 명령은 rule-based로 처리하고, confidence가 낮거나 intent가 unknown인 문장만 Gemini fallback으로 넘깁니다. 이렇게 하면 속도와 안정성을 유지하면서도 복잡한 자연어를 처리할 수 있습니다.

### 5. Agent Loop

ROOM-OS의 loop는 다음 순서입니다.

```text
understand → decide → act → store → respond
```

- understand: `agent.py`의 Rule-Based NLU 또는 `llm_agent.py`의 Gemini JSON parser
- decide: confidence threshold와 허용 intent 검증
- act: `tools.py`의 backend 함수 호출
- store: `database.py`를 통한 SQLite state update/query
- respond: 사용자에게 자연어 응답 반환

### 6. State, Tool, Guardrail, Long-Term Memory

- State: SQLite에 저장되는 냉장고, 수면, 지출, 청소, 할 일, 수입, 운동, 택배, 공과금 기록
- Tool: `add_to_fridge`, `add_expense`, `log_sleep`, `add_todo`, `generate_report` 같은 backend 함수
- Guardrail: intent priority, confidence threshold, LLM fallback, JSON validation, 허용 intent 목록
- Long-term Memory: `room.db`에 누적되는 사용자의 생활 기록

### 7. 데모 시나리오

1. “라면 3개 샀어” → Rule-Based NLU → 냉장고 저장
2. “오늘 12000원 썼어” → Rule-Based NLU → 지출 저장
3. “할 일 뭐 있어?” → Rule-Based NLU → 할 일 조회
4. “냉장고에 있는 것 중에서 빨리 먹어야 하는 걸로 저녁 추천해줘” → 낮은 confidence → Gemini fallback → JSON intent → backend tool 실행
5. “오늘의 추천” → SQLite 상태 기반 추천 액션 3개 출력

### 8. 한계와 향후 LangGraph Multi-Agent 확장 방향

현재 구조는 단일 FastAPI backend 안에서 rule-based router와 Gemini fallback이 함께 동작합니다. 향후에는 LangGraph 기반으로 NLU Agent, Planner Agent, Tool Executor Agent, Report Agent를 분리할 수 있습니다. 다만 현재 단계에서는 기존 기능을 보존하기 위해 단일 앱 구조를 유지하고, LLM은 optional fallback으로만 사용합니다.

발표용 한 문장:

> ROOM-OS는 모든 요청을 LLM으로 처리하지 않고, 명확한 생활관리 명령은 로컬 Rule-Based NLU로 빠르게 처리하며, 복잡하거나 애매한 자연어 입력만 Gemini LLM fallback으로 넘기는 Hybrid Personal Agent입니다.
