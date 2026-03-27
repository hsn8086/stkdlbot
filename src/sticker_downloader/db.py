import sqlite3
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo


class Database:
    def __init__(self, data_dir: str | Path, timezone: ZoneInfo | None = None) -> None:
        self.db_path = Path(data_dir) / "bot.db"
        self.timezone = timezone
        self._init_db()

    def _init_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    chat_id INTEGER PRIMARY KEY,
                    total_downloads INTEGER DEFAULT 0,
                    daily_downloads INTEGER DEFAULT 0,
                    daily_packs INTEGER DEFAULT 0,
                    last_reset_date TEXT
                )
            """)
            # Pack sessions table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS pack_sessions (
                    chat_id INTEGER PRIMARY KEY,
                    expires_at REAL,
                    message_id INTEGER,
                    total_size INTEGER DEFAULT 0
                )
            """)
            # Daily aggregate stats
            conn.execute("""
                CREATE TABLE IF NOT EXISTS daily_stats (
                    date TEXT PRIMARY KEY,
                    total_calls INTEGER DEFAULT 0,
                    total_packs INTEGER DEFAULT 0,
                    unique_users INTEGER DEFAULT 0
                )
            """)
            # Ad trigger tracking
            conn.execute("""
                CREATE TABLE IF NOT EXISTS ad_triggers (
                    date TEXT,
                    ad_title TEXT,
                    trigger_count INTEGER DEFAULT 0,
                    PRIMARY KEY (date, ad_title)
                )
            """)
            # Track unique users per day
            conn.execute("""
                CREATE TABLE IF NOT EXISTS daily_users (
                    date TEXT,
                    chat_id INTEGER,
                    PRIMARY KEY (date, chat_id)
                )
            """)
            conn.commit()

    def _get_today_date(self) -> str:
        return datetime.now(self.timezone).strftime("%Y-%m-%d")

    def _reset_daily_if_needed(self, conn: sqlite3.Connection, chat_id: int) -> None:
        today = self._get_today_date()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT last_reset_date FROM users WHERE chat_id = ?", (chat_id,)
        )
        row = cursor.fetchone()

        if not row:
            conn.execute(
                "INSERT INTO users (chat_id, last_reset_date) VALUES (?, ?)",
                (chat_id, today),
            )
        elif row[0] != today:
            conn.execute(
                "UPDATE users SET daily_downloads = 0, daily_packs = 0, last_reset_date = ? WHERE chat_id = ?",
                (today, chat_id),
            )

    def get_user_stats(self, chat_id: int) -> dict:
        with sqlite3.connect(self.db_path) as conn:
            self._reset_daily_if_needed(conn, chat_id)
            cursor = conn.cursor()
            cursor.execute(
                "SELECT total_downloads, daily_downloads, daily_packs FROM users WHERE chat_id = ?",
                (chat_id,),
            )
            row = cursor.fetchone()
            if row:
                return {
                    "total_downloads": row[0],
                    "daily_downloads": row[1],
                    "daily_packs": row[2],
                }
            return {"total_downloads": 0, "daily_downloads": 0, "daily_packs": 0}

    def increment_download(self, chat_id: int) -> int:
        """Increment both total and daily downloads, returning the new total_downloads."""
        with sqlite3.connect(self.db_path) as conn:
            self._reset_daily_if_needed(conn, chat_id)
            conn.execute(
                """
                UPDATE users
                SET total_downloads = total_downloads + 1,
                    daily_downloads = daily_downloads + 1
                WHERE chat_id = ?
            """,
                (chat_id,),
            )
            conn.commit()

            cursor = conn.cursor()
            cursor.execute(
                "SELECT total_downloads FROM users WHERE chat_id = ?", (chat_id,)
            )
            row = cursor.fetchone()
            return row[0] if row else 1

    def increment_pack(self, chat_id: int) -> None:
        with sqlite3.connect(self.db_path) as conn:
            self._reset_daily_if_needed(conn, chat_id)
            conn.execute(
                "UPDATE users SET daily_packs = daily_packs + 1 WHERE chat_id = ?",
                (chat_id,),
            )
            conn.commit()

    def start_pack_session(
        self, chat_id: int, message_id: int, timeout_minutes: int = 5
    ) -> None:
        expires_at = time.time() + (timeout_minutes * 60)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO pack_sessions (chat_id, expires_at, message_id, total_size)
                VALUES (?, ?, ?, 0)
            """,
                (chat_id, expires_at, message_id),
            )
            conn.commit()

    def get_pack_session(self, chat_id: int) -> dict | None:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT expires_at, message_id, total_size FROM pack_sessions WHERE chat_id = ?",
                (chat_id,),
            )
            row = cursor.fetchone()
            if row:
                if time.time() > row[0]:
                    self.end_pack_session(chat_id)
                    return None
                return {
                    "expires_at": row[0],
                    "message_id": row[1],
                    "total_size": row[2],
                }
            return None

    def update_pack_session_size(self, chat_id: int, added_size: int) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "UPDATE pack_sessions SET total_size = total_size + ? WHERE chat_id = ?",
                (added_size, chat_id),
            )
            conn.commit()

    def end_pack_session(self, chat_id: int) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("DELETE FROM pack_sessions WHERE chat_id = ?", (chat_id,))
            conn.commit()

    def record_call(self, chat_id: int) -> None:
        """Record a bot call for daily stats."""
        today = self._get_today_date()
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO daily_stats (date, total_calls) VALUES (?, 1)
                ON CONFLICT(date) DO UPDATE SET total_calls = total_calls + 1
                """,
                (today,),
            )
            conn.execute(
                "INSERT OR IGNORE INTO daily_users (date, chat_id) VALUES (?, ?)",
                (today, chat_id),
            )
            conn.commit()

    def record_pack_call(self, chat_id: int) -> None:
        """Record a pack download for daily stats."""
        today = self._get_today_date()
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO daily_stats (date, total_packs) VALUES (?, 1)
                ON CONFLICT(date) DO UPDATE SET total_packs = total_packs + 1
                """,
                (today,),
            )
            conn.execute(
                "INSERT OR IGNORE INTO daily_users (date, chat_id) VALUES (?, ?)",
                (today, chat_id),
            )
            conn.commit()

    def record_ad_trigger(self, ad_title: str) -> None:
        """Record an ad trigger for daily stats."""
        today = self._get_today_date()
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO ad_triggers (date, ad_title, trigger_count) VALUES (?, ?, 1)
                ON CONFLICT(date, ad_title) DO UPDATE SET trigger_count = trigger_count + 1
                """,
                (today, ad_title),
            )
            conn.commit()

    def get_daily_report(self, date: str | None = None) -> dict:
        """Get daily report data for the given date (defaults to today)."""
        if date is None:
            date = self._get_today_date()
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            # Get aggregate stats
            cursor.execute(
                "SELECT total_calls, total_packs FROM daily_stats WHERE date = ?",
                (date,),
            )
            row = cursor.fetchone()
            total_calls = row[0] if row else 0
            total_packs = row[1] if row else 0

            # Get unique user count
            cursor.execute(
                "SELECT COUNT(*) FROM daily_users WHERE date = ?",
                (date,),
            )
            unique_users = cursor.fetchone()[0]

            # Get ad triggers
            cursor.execute(
                "SELECT ad_title, trigger_count FROM ad_triggers WHERE date = ?",
                (date,),
            )
            ad_stats = {r[0]: r[1] for r in cursor.fetchall()}

            return {
                "date": date,
                "total_calls": total_calls,
                "total_packs": total_packs,
                "unique_users": unique_users,
                "ad_triggers": ad_stats,
            }
