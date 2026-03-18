import os
import sqlite3
from urllib.parse import urlparse

try:
    import psycopg2
    import psycopg2.extras
    HAS_PG = True
except ImportError:
    HAS_PG = False


class Database:
    def __init__(self, database_url: str = None):
        self.database_url = database_url
        self.use_pg = bool(database_url and HAS_PG)
        self.conn = None

    def init(self):
        if self.use_pg:
            self.conn = psycopg2.connect(self.database_url)
            self.conn.autocommit = True
        else:
            self.conn = sqlite3.connect("bot_data.db")
            self.conn.row_factory = sqlite3.Row
        self._create_tables()

    def _create_tables(self):
        if self.use_pg:
            with self.conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS ingredients (
                        id SERIAL PRIMARY KEY,
                        user_id BIGINT NOT NULL,
                        name TEXT NOT NULL,
                        quantity TEXT,
                        added_at TIMESTAMP DEFAULT NOW()
                    );
                    CREATE TABLE IF NOT EXISTS chat_history (
                        id SERIAL PRIMARY KEY,
                        user_id BIGINT NOT NULL,
                        role TEXT NOT NULL,
                        content TEXT NOT NULL,
                        created_at TIMESTAMP DEFAULT NOW()
                    );
                    CREATE INDEX IF NOT EXISTS idx_ingredients_user ON ingredients(user_id);
                    CREATE INDEX IF NOT EXISTS idx_chat_user ON chat_history(user_id, created_at);
                """)
        else:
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

    def _execute(self, query, params=()):
        query = self._adapt_query(query)
        if self.use_pg:
            with self.conn.cursor() as cur:
                cur.execute(query, params)
                return cur
        else:
            return self.conn.execute(query, params)

    def _fetchall(self, query, params=()) -> list[dict]:
        query = self._adapt_query(query)
        if self.use_pg:
            with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(query, params)
                return [dict(row) for row in cur.fetchall()]
        else:
            rows = self.conn.execute(query, params).fetchall()
            return [dict(row) for row in rows]

    def _adapt_query(self, query: str) -> str:
        if self.use_pg:
            return query.replace("?", "%s")
        return query

    def add_ingredient(self, user_id: int, name: str, quantity: str = None):
        self._execute(
            "INSERT INTO ingredients (user_id, name, quantity) VALUES (?, ?, ?)",
            (user_id, name.strip().lower(), quantity),
        )
        if not self.use_pg:
            self.conn.commit()

    def remove_ingredient(self, user_id: int, name: str) -> bool:
        if self.use_pg:
            query = self._adapt_query("DELETE FROM ingredients WHERE user_id = ? AND name = ?")
            with self.conn.cursor() as cur:
                cur.execute(query, (user_id, name.strip().lower()))
                return cur.rowcount > 0
        else:
            cursor = self.conn.execute(
                "DELETE FROM ingredients WHERE user_id = ? AND name = ?",
                (user_id, name.strip().lower()),
            )
            self.conn.commit()
            return cursor.rowcount > 0

    def get_ingredients(self, user_id: int) -> list[dict]:
        return self._fetchall(
            "SELECT name, quantity, added_at FROM ingredients WHERE user_id = ? ORDER BY added_at",
            (user_id,),
        )

    def clear_ingredients(self, user_id: int):
        self._execute("DELETE FROM ingredients WHERE user_id = ?", (user_id,))
        if not self.use_pg:
            self.conn.commit()

    def add_message(self, user_id: int, role: str, content: str):
        self._execute(
            "INSERT INTO chat_history (user_id, role, content) VALUES (?, ?, ?)",
            (user_id, role, content),
        )
        if not self.use_pg:
            self.conn.commit()

    def get_chat_history(self, user_id: int, limit: int = 20) -> list[dict]:
        rows = self._fetchall(
            "SELECT role, content, created_at FROM chat_history WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
            (user_id, limit),
        )
        return list(reversed(rows))

    def clear_history(self, user_id: int):
        self._execute("DELETE FROM chat_history WHERE user_id = ?", (user_id,))
        if not self.use_pg:
            self.conn.commit()

    def close(self):
        if self.conn:
            self.conn.close()
