import sqlite3
import time
from datetime import datetime
from pathlib import Path


class Database:
    def __init__(self, data_dir: str | Path) -> None:
        self.db_path = Path(data_dir) / "bot.db"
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
            conn.commit()

    def _get_today_date(self) -> str:
        return datetime.now().strftime("%Y-%m-%d")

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
