import sqlite3
from datetime import datetime


class Database:
    def __init__(self, db_path: str = "bot_data.db"):
        self.db_path = db_path
        self.conn = None

    def init(self):
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self._create_tables()

    def _create_tables(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS ingredients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                quantity TEXT,
                added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS chat_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE INDEX IF NOT EXISTS idx_ingredients_user ON ingredients(user_id);
            CREATE INDEX IF NOT EXISTS idx_chat_user ON chat_history(user_id, created_at);
        """)
        self.conn.commit()

    def add_ingredient(self, user_id: int, name: str, quantity: str = None):
        self.conn.execute(
            "INSERT INTO ingredients (user_id, name, quantity) VALUES (?, ?, ?)",
            (user_id, name.strip().lower(), quantity),
        )
        self.conn.commit()

    def remove_ingredient(self, user_id: int, name: str) -> bool:
        cursor = self.conn.execute(
            "DELETE FROM ingredients WHERE user_id = ? AND name = ?",
            (user_id, name.strip().lower()),
        )
        self.conn.commit()
        return cursor.rowcount > 0

    def get_ingredients(self, user_id: int) -> list[dict]:
        rows = self.conn.execute(
            "SELECT name, quantity, added_at FROM ingredients WHERE user_id = ? ORDER BY added_at",
            (user_id,),
        ).fetchall()
        return [dict(row) for row in rows]

    def clear_ingredients(self, user_id: int):
        self.conn.execute("DELETE FROM ingredients WHERE user_id = ?", (user_id,))
        self.conn.commit()

    def add_message(self, user_id: int, role: str, content: str):
        self.conn.execute(
            "INSERT INTO chat_history (user_id, role, content) VALUES (?, ?, ?)",
            (user_id, role, content),
        )
        self.conn.commit()

    def get_chat_history(self, user_id: int, limit: int = 20) -> list[dict]:
        rows = self.conn.execute(
            """SELECT role, content, created_at FROM chat_history 
               WHERE user_id = ? ORDER BY created_at DESC LIMIT ?""",
            (user_id, limit),
        ).fetchall()
        return [dict(row) for row in reversed(rows)]

    def clear_history(self, user_id: int):
        self.conn.execute("DELETE FROM chat_history WHERE user_id = ?", (user_id,))
        self.conn.commit()

    def close(self):
        if self.conn:
            self.conn.close()
