import os
from contextlib import asynccontextmanager
from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from database import get_conn, init_db
from tools import generate_report, get_fridge_status, get_cleaning_status

scheduler = AsyncIOScheduler(timezone="Asia/Seoul")


def push_notification(message: str):
    with get_conn() as conn:
        conn.execute("INSERT INTO notifications (message) VALUES (?)", (message,))


def daily_report_job():
    report = generate_report("daily")
    push_notification(f"🌙 저녁 보고\n{report}")


def weekly_report_job():
    report = generate_report("weekly")
    push_notification(f"📅 주간 보고\n{report}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    scheduler.add_job(daily_report_job, "cron", hour=21, minute=0)
    scheduler.add_job(weekly_report_job, "cron", day_of_week="sun", hour=20, minute=0)
    scheduler.start()
    yield
    scheduler.shutdown()


app = FastAPI(lifespan=lifespan)
app.mount("/static", StaticFiles(directory="static"), name="static")


class ChatRequest(BaseModel):
    message: str


@app.get("/", response_class=HTMLResponse)
async def root():
    with open("static/index.html", encoding="utf-8") as f:
        return f.read()


@app.post("/api/chat")
async def chat(req: ChatRequest):
    from agent import get_agent
    agent = get_agent()
    reply = agent.send(req.message)
    return {"reply": reply}


@app.get("/api/status")
async def status():
    fridge = get_fridge_status()
    cleaning = get_cleaning_status()
    return {"fridge": fridge, "cleaning": cleaning}


@app.get("/api/notifications")
async def notifications():
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, message, created_at FROM notifications WHERE is_read = 0 ORDER BY created_at DESC LIMIT 10"
        ).fetchall()
        ids = [r["id"] for r in rows]
        if ids:
            conn.execute(
                f"UPDATE notifications SET is_read = 1 WHERE id IN ({','.join('?' * len(ids))})",
                ids,
            )
    return {"notifications": [{"id": r["id"], "message": r["message"], "time": r["created_at"]} for r in rows]}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
