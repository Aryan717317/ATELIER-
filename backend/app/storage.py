"""SQLite persistence layer for live user interactions and session events."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from app.models import UserEvent


class EventStore:
    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS user_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    item_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    query TEXT
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_events_user ON user_events(user_id, timestamp)"
            )

    def count_events(self) -> int:
        with self._connect() as conn:
            cur = conn.execute("SELECT COUNT(*) FROM user_events")
            return int(cur.fetchone()[0])

    def seed_if_empty(self, events: list[UserEvent]) -> None:
        if self.count_events() > 0:
            return
        with self._connect() as conn:
            conn.executemany(
                "INSERT INTO user_events (user_id, item_id, event_type, timestamp, query) VALUES (?, ?, ?, ?, ?)",
                [(e.user_id, e.item_id, e.event_type, e.timestamp, e.query) for e in events],
            )

    def load_all_events(self) -> list[UserEvent]:
        with self._connect() as conn:
            cur = conn.execute(
                "SELECT user_id, item_id, event_type, timestamp, query FROM user_events ORDER BY timestamp ASC, id ASC"
            )
            return [
                UserEvent(
                    user_id=row[0],
                    item_id=row[1],
                    event_type=row[2],
                    timestamp=row[3],
                    query=row[4],
                )
                for row in cur.fetchall()
            ]

    def append_event(self, ev: UserEvent) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO user_events (user_id, item_id, event_type, timestamp, query) VALUES (?, ?, ?, ?, ?)",
                (ev.user_id, ev.item_id, ev.event_type, ev.timestamp, ev.query),
            )

    def clear_user_events(self, user_id: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM user_events WHERE user_id = ?", (user_id,))
