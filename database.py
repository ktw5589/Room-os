import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "room.db"


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS fridge (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item TEXT NOT NULL,
                quantity REAL NOT NULL,
                unit TEXT DEFAULT '개',
                expiry_date TEXT,
                added_date TEXT DEFAULT (date('now','localtime'))
            );
            CREATE TABLE IF NOT EXISTS cleaning_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                room TEXT NOT NULL,
                cleaned_at TEXT DEFAULT (datetime('now','localtime'))
            );
            CREATE TABLE IF NOT EXISTS meal_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                meal TEXT NOT NULL,
                calories INTEGER,
                logged_at TEXT DEFAULT (datetime('now','localtime'))
            );
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                message TEXT NOT NULL,
                created_at TEXT DEFAULT (datetime('now','localtime')),
                is_read INTEGER DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS laundry_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                laundry_type TEXT DEFAULT '세탁',
                logged_at TEXT DEFAULT (datetime('now','localtime'))
            );
            CREATE TABLE IF NOT EXISTS packages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                status TEXT DEFAULT '배송중',
                expected_date TEXT,
                arrived_at TEXT,
                created_at TEXT DEFAULT (datetime('now','localtime'))
            );
            CREATE TABLE IF NOT EXISTS bills (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bill_type TEXT NOT NULL,
                amount INTEGER,
                paid INTEGER DEFAULT 0,
                due_date TEXT,
                paid_at TEXT,
                logged_at TEXT DEFAULT (datetime('now','localtime'))
            );
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT DEFAULT '기타',
                description TEXT,
                amount INTEGER,
                logged_at TEXT DEFAULT (datetime('now','localtime'))
            );
            CREATE TABLE IF NOT EXISTS exercises (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                exercise_type TEXT,
                duration_min INTEGER,
                calories_burned INTEGER,
                logged_at TEXT DEFAULT (datetime('now','localtime'))
            );
            CREATE TABLE IF NOT EXISTS supplies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item TEXT NOT NULL,
                quantity REAL NOT NULL,
                unit TEXT DEFAULT '개',
                added_date TEXT DEFAULT (date('now','localtime'))
            );
            CREATE TABLE IF NOT EXISTS todos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task TEXT NOT NULL,
                due_date TEXT,
                done INTEGER DEFAULT 0,
                created_at TEXT DEFAULT (datetime('now','localtime'))
            );
            CREATE TABLE IF NOT EXISTS sleep_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                hours REAL,
                quality TEXT DEFAULT '보통',
                logged_at TEXT DEFAULT (datetime('now','localtime'))
            );
            CREATE TABLE IF NOT EXISTS trash_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trash_type TEXT,
                logged_at TEXT DEFAULT (datetime('now','localtime'))
            );
            CREATE TABLE IF NOT EXISTS income (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT,
                amount INTEGER,
                logged_at TEXT DEFAULT (datetime('now','localtime'))
            );
        """)
