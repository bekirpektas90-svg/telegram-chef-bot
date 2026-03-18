# Telegram Chef Bot — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Telegram bot that tracks kitchen ingredients (via text and photos) and acts as an AI-powered Turkish kitchen assistant using Gemini.

**Architecture:** Python bot using python-telegram-bot for Telegram integration, SQLite for persistent storage (ingredients + chat history), and Google Gemini 1.5 Flash for vision (photo recognition), recipe suggestions, and free-form AI chat. Messages are routed: commands go directly to handlers, free text goes to Gemini with context (ingredients + last 20 messages).

**Tech Stack:** Python 3.11+, python-telegram-bot, google-generativeai, SQLite3, Docker (Railway deploy)

---

## File Structure

```
telegram-chef-bot/
├── bot/
│   ├── __init__.py              -- Package init
│   ├── main.py                  -- Entry point, handler registration
│   ├── handlers.py              -- All command and message handlers
│   ├── database.py              -- SQLite operations (ingredients + chat)
│   ├── gemini_client.py         -- Gemini API wrapper (vision + chat + intent)
│   └── prompts.py               -- System prompts and prompt templates
├── tests/
│   ├── __init__.py
│   ├── test_database.py         -- Database CRUD tests
│   ├── test_gemini_client.py    -- Gemini client tests (mocked)
│   └── test_handlers.py         -- Handler logic tests
├── .env.example                 -- Template for environment variables
├── requirements.txt             -- Python dependencies
├── Dockerfile                   -- Railway deployment
└── README.md                    -- Setup and usage instructions
```

---

### Task 1: Project Setup & Dependencies

**Files:**
- Create: `requirements.txt`
- Create: `.env.example`
- Create: `bot/__init__.py`

- [ ] **Step 1: Initialize git repo**

```bash
cd telegram-chef-bot
git init
```

- [ ] **Step 2: Create requirements.txt**

```
python-telegram-bot==21.6
google-generativeai==0.8.3
python-dotenv==1.0.1
pytest==8.3.4
pytest-asyncio==0.24.0
```

- [ ] **Step 3: Create .env.example**

```
TELEGRAM_TOKEN=your-telegram-bot-token-here
GEMINI_API_KEY=your-gemini-api-key-here
```

- [ ] **Step 4: Create bot/__init__.py**

Empty file.

- [ ] **Step 5: Create tests/__init__.py**

Empty file.

- [ ] **Step 6: Install dependencies**

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

- [ ] **Step 7: Commit**

```bash
git add .
git commit -m "chore: project setup with dependencies"
```

---

### Task 2: Database Layer

**Files:**
- Create: `bot/database.py`
- Create: `tests/test_database.py`

- [ ] **Step 1: Write failing tests for database**

```python
# tests/test_database.py
import pytest
import os
from bot.database import Database

@pytest.fixture
def db(tmp_path):
    db_path = tmp_path / "test.db"
    database = Database(str(db_path))
    database.init()
    yield database
    database.close()

class TestIngredients:
    def test_add_ingredient(self, db):
        db.add_ingredient(123, "domates")
        items = db.get_ingredients(123)
        assert len(items) == 1
        assert items[0]["name"] == "domates"

    def test_add_ingredient_with_quantity(self, db):
        db.add_ingredient(123, "süt", "1 litre")
        items = db.get_ingredients(123)
        assert items[0]["quantity"] == "1 litre"

    def test_remove_ingredient(self, db):
        db.add_ingredient(123, "domates")
        removed = db.remove_ingredient(123, "domates")
        assert removed is True
        items = db.get_ingredients(123)
        assert len(items) == 0

    def test_remove_nonexistent_ingredient(self, db):
        removed = db.remove_ingredient(123, "elma")
        assert removed is False

    def test_get_ingredients_empty(self, db):
        items = db.get_ingredients(999)
        assert items == []

    def test_ingredients_per_user(self, db):
        db.add_ingredient(1, "elma")
        db.add_ingredient(2, "armut")
        assert len(db.get_ingredients(1)) == 1
        assert db.get_ingredients(1)[0]["name"] == "elma"

    def test_clear_ingredients(self, db):
        db.add_ingredient(123, "elma")
        db.add_ingredient(123, "armut")
        db.clear_ingredients(123)
        assert db.get_ingredients(123) == []

class TestChatHistory:
    def test_add_message(self, db):
        db.add_message(123, "user", "merhaba")
        history = db.get_chat_history(123)
        assert len(history) == 1
        assert history[0]["role"] == "user"
        assert history[0]["content"] == "merhaba"

    def test_get_recent_history(self, db):
        for i in range(25):
            db.add_message(123, "user", f"mesaj {i}")
        history = db.get_chat_history(123, limit=20)
        assert len(history) == 20
        assert history[0]["content"] == "mesaj 5"

    def test_clear_history(self, db):
        db.add_message(123, "user", "test")
        db.clear_history(123)
        assert db.get_chat_history(123) == []

    def test_history_per_user(self, db):
        db.add_message(1, "user", "selam")
        db.add_message(2, "user", "merhaba")
        assert len(db.get_chat_history(1)) == 1
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
pytest tests/test_database.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'bot.database'`

- [ ] **Step 3: Implement database.py**

```python
# bot/database.py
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
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
pytest tests/test_database.py -v
```

Expected: All PASS

- [ ] **Step 5: Commit**

```bash
git add bot/database.py tests/test_database.py
git commit -m "feat: add database layer for ingredients and chat history"
```

---

### Task 3: Prompts Module

**Files:**
- Create: `bot/prompts.py`

- [ ] **Step 1: Create prompts.py**

```python
# bot/prompts.py

SYSTEM_PROMPT = """Sen bir Türk mutfak asistanısın. Adın "Şef Bot".
Kullanıcının evindeki malzemeleri biliyorsun ve yemek/mutfak konusunda yardım ediyorsun.

Mevcut malzemeler:
{ingredients}

Kurallar:
- Türkçe cevap ver
- Tarif önerirken eldeki malzemeleri öncelikle kullan
- Eksik malzeme varsa belirt
- Samimi ve yardımsever ol
- Yemek dışı konularda da yardımcı olabilirsin ama uzmanlık alanın mutfak
- Kısa ve öz cevaplar ver, gereksiz uzatma"""

VISION_PROMPT = """Bu fotoğraftaki yiyecek malzemelerini tanı.
Her malzemeyi yeni satırda listele. Sadece malzeme isimlerini yaz, başka bir şey yazma.
Türkçe isimlerini kullan. Varsa miktarını da belirt.
Örnek format:
domates
süt (1 litre)
yumurta (6 adet)"""

RECIPE_PROMPT = """Elimdeki malzemeler:
{ingredients}

Bu malzemelerle yapılabilecek 3 farklı yemek öner.
Her öneri için:
- Yemek adı
- Kısa açıklama (1 cümle)
- Yaklaşık süre
- Eksik temel malzeme varsa belirt

Formatı şöyle yap:
🍳 1. [Yemek Adı]
[Açıklama]. ~[süre]
[Eksik: malzeme1, malzeme2 (varsa)]"""

INTENT_PROMPT = """Kullanıcının mesajını analiz et. Aşağıdaki JSON formatında cevap ver, başka hiçbir şey yazma:

{{"intent": "add|remove|query|chat", "items": ["malzeme1", "malzeme2"], "response": "kullanıcıya gösterilecek cevap"}}

Kurallar:
- "ekle", "aldım", "var" gibi → intent: "add", items: malzeme listesi
- "sil", "bitti", "kalmadı", "çıkar" gibi → intent: "remove", items: malzeme listesi
- "/liste", "ne var", "malzemelerim" gibi → intent: "query", items: []
- Diğer her şey → intent: "chat", items: []
- response alanına her durumda uygun bir Türkçe cevap yaz

Kullanıcı mesajı: {message}"""
```

- [ ] **Step 2: Commit**

```bash
git add bot/prompts.py
git commit -m "feat: add prompt templates for Gemini"
```

---

### Task 4: Gemini Client

**Files:**
- Create: `bot/gemini_client.py`
- Create: `tests/test_gemini_client.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/test_gemini_client.py
import pytest
from unittest.mock import MagicMock, AsyncMock, patch
from bot.gemini_client import GeminiClient


@pytest.fixture
def client():
    with patch("bot.gemini_client.genai") as mock_genai:
        mock_model = MagicMock()
        mock_genai.GenerativeModel.return_value = mock_model
        c = GeminiClient("fake-api-key")
        c.model = mock_model
        yield c


class TestParseIntent:
    def test_parse_add_intent(self, client):
        raw = '{"intent": "add", "items": ["elma", "armut"], "response": "Eklendi!"}'
        result = client.parse_intent_response(raw)
        assert result["intent"] == "add"
        assert result["items"] == ["elma", "armut"]

    def test_parse_chat_intent(self, client):
        raw = '{"intent": "chat", "items": [], "response": "Merhaba!"}'
        result = client.parse_intent_response(raw)
        assert result["intent"] == "chat"

    def test_parse_invalid_json_falls_back_to_chat(self, client):
        raw = "bu json değil"
        result = client.parse_intent_response(raw)
        assert result["intent"] == "chat"
        assert result["response"] == raw


class TestFormatIngredients:
    def test_format_with_items(self, client):
        items = [
            {"name": "domates", "quantity": None},
            {"name": "süt", "quantity": "1 litre"},
        ]
        result = client.format_ingredients(items)
        assert "domates" in result
        assert "süt (1 litre)" in result

    def test_format_empty(self, client):
        result = client.format_ingredients([])
        assert "boş" in result.lower() or "yok" in result.lower()
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
pytest tests/test_gemini_client.py -v
```

Expected: FAIL — `ModuleNotFoundError`

- [ ] **Step 3: Implement gemini_client.py**

```python
# bot/gemini_client.py
import json
import google.generativeai as genai
from bot.prompts import SYSTEM_PROMPT, VISION_PROMPT, RECIPE_PROMPT, INTENT_PROMPT


class GeminiClient:
    def __init__(self, api_key: str):
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel("gemini-1.5-flash")

    async def recognize_photo(self, image_bytes: bytes) -> list[str]:
        response = await self.model.generate_content_async(
            [VISION_PROMPT, {"mime_type": "image/jpeg", "data": image_bytes}]
        )
        lines = response.text.strip().split("\n")
        return [line.strip() for line in lines if line.strip()]

    async def suggest_recipes(self, ingredients: list[dict]) -> str:
        formatted = self.format_ingredients(ingredients)
        prompt = RECIPE_PROMPT.format(ingredients=formatted)
        response = await self.model.generate_content_async(prompt)
        return response.text.strip()

    async def detect_intent(self, message: str) -> dict:
        prompt = INTENT_PROMPT.format(message=message)
        response = await self.model.generate_content_async(prompt)
        return self.parse_intent_response(response.text.strip())

    async def chat(self, message: str, ingredients: list[dict], history: list[dict]) -> str:
        formatted_ingredients = self.format_ingredients(ingredients)
        system = SYSTEM_PROMPT.format(ingredients=formatted_ingredients)

        contents = [system]
        for msg in history:
            contents.append(f"{msg['role']}: {msg['content']}")
        contents.append(f"user: {message}")

        response = await self.model.generate_content_async("\n\n".join(contents))
        return response.text.strip()

    def parse_intent_response(self, raw: str) -> dict:
        try:
            cleaned = raw.strip()
            if cleaned.startswith("```"):
                cleaned = "\n".join(cleaned.split("\n")[1:-1])
            data = json.loads(cleaned)
            return {
                "intent": data.get("intent", "chat"),
                "items": data.get("items", []),
                "response": data.get("response", ""),
            }
        except (json.JSONDecodeError, KeyError):
            return {"intent": "chat", "items": [], "response": raw}

    def format_ingredients(self, items: list[dict]) -> str:
        if not items:
            return "Malzeme listesi boş."
        lines = []
        for item in items:
            if item.get("quantity"):
                lines.append(f"- {item['name']} ({item['quantity']})")
            else:
                lines.append(f"- {item['name']}")
        return "\n".join(lines)
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
pytest tests/test_gemini_client.py -v
```

Expected: All PASS

- [ ] **Step 5: Commit**

```bash
git add bot/gemini_client.py tests/test_gemini_client.py
git commit -m "feat: add Gemini client for vision, recipes, intent, and chat"
```

---

### Task 5: Bot Handlers

**Files:**
- Create: `bot/handlers.py`

- [ ] **Step 1: Implement handlers.py**

```python
# bot/handlers.py
from telegram import Update
from telegram.ext import ContextTypes
from bot.database import Database
from bot.gemini_client import GeminiClient


def create_handlers(db: Database, gemini: GeminiClient):

    async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
        await update.message.reply_text(
            "Merhaba! Ben Şef Bot 👨‍🍳\n\n"
            "Evindeki malzemeleri takip eder, yemek önerisi yaparım.\n\n"
            "Yapabileceklerim:\n"
            "📷 Fotoğraf gönder → malzemeleri tanırım\n"
            "✏️ 'elma ekle' yaz → listeye eklerim\n"
            "/liste → malzemelerini gösterir\n"
            "/neyapsam → tarif önerir\n"
            "/gecmis → sohbet geçmişi\n"
            "/temizle → malzeme listesini sıfırla\n\n"
            "Ya da direkt soru sor, sohbet edelim!"
        )

    async def liste(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user_id = update.effective_user.id
        items = db.get_ingredients(user_id)
        if not items:
            await update.message.reply_text("🧊 Malzeme listen boş. Fotoğraf gönder veya 'elma ekle' yaz!")
            return
        lines = ["🧊 Malzemelerim:\n"]
        for item in items:
            if item["quantity"]:
                lines.append(f"  • {item['name']} ({item['quantity']})")
            else:
                lines.append(f"  • {item['name']}")
        await update.message.reply_text("\n".join(lines))

    async def ekle(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user_id = update.effective_user.id
        if not context.args:
            await update.message.reply_text("Kullanım: /ekle domates biber peynir")
            return
        items = " ".join(context.args).split(",")
        items = [i.strip() for i in items if i.strip()]
        if not items:
            items = context.args
        for item in items:
            db.add_ingredient(user_id, item)
        names = ", ".join(items)
        await update.message.reply_text(f"✅ Eklendi: {names}")

    async def sil(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user_id = update.effective_user.id
        if not context.args:
            await update.message.reply_text("Kullanım: /sil domates")
            return
        name = " ".join(context.args).strip()
        if db.remove_ingredient(user_id, name):
            await update.message.reply_text(f"✅ {name} listeden çıkarıldı")
        else:
            await update.message.reply_text(f"❌ {name} listede bulunamadı")

    async def neyapsam(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user_id = update.effective_user.id
        items = db.get_ingredients(user_id)
        if not items:
            await update.message.reply_text("Önce malzeme ekle! Fotoğraf gönder veya 'elma ekle' yaz.")
            return
        await update.message.reply_text("🍳 Tariflere bakıyorum...")
        try:
            recipes = await gemini.suggest_recipes(items)
            db.add_message(user_id, "user", "/neyapsam")
            db.add_message(user_id, "assistant", recipes)
            await update.message.reply_text(recipes)
        except Exception as e:
            await update.message.reply_text("Bir hata oluştu, tekrar dene.")

    async def gecmis(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user_id = update.effective_user.id
        if context.args and context.args[0] == "sil":
            db.clear_history(user_id)
            await update.message.reply_text("🗑️ Sohbet geçmişi silindi")
            return
        history = db.get_chat_history(user_id, limit=10)
        if not history:
            await update.message.reply_text("Henüz sohbet geçmişi yok.")
            return
        lines = ["💬 Son sohbetler:\n"]
        for msg in history:
            role = "Sen" if msg["role"] == "user" else "Şef Bot"
            content = msg["content"][:80]
            lines.append(f"  {role}: {content}")
        await update.message.reply_text("\n".join(lines))

    async def temizle(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user_id = update.effective_user.id
        db.clear_ingredients(user_id)
        await update.message.reply_text("🗑️ Malzeme listesi temizlendi!")

    async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user_id = update.effective_user.id
        await update.message.reply_text("🔍 Fotoğrafı inceliyorum...")
        photo = update.message.photo[-1]
        file = await photo.get_file()
        image_bytes = await file.download_as_bytearray()

        try:
            recognized = await gemini.recognize_photo(bytes(image_bytes))
            if not recognized:
                await update.message.reply_text("Fotoğrafta malzeme bulamadım. Tekrar dener misin?")
                return

            lines = ["Şunları gördüm:\n"]
            for i, item in enumerate(recognized, 1):
                lines.append(f"  {i}. ✅ {item}")
            lines.append("\nHepsini ekleyeyim mi? Veya numarayla seç: '1,3'")

            context.user_data["pending_ingredients"] = recognized
            await update.message.reply_text("\n".join(lines))
        except Exception as e:
            await update.message.reply_text("Fotoğrafı okuyamadım, tekrar dener misin?")

    async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user_id = update.effective_user.id
        text = update.message.text.strip()

        pending = context.user_data.get("pending_ingredients")
        if pending:
            return await _handle_photo_confirmation(update, context, pending, text)

        try:
            intent_result = await gemini.detect_intent(text)
            intent = intent_result["intent"]
            items = intent_result["items"]

            if intent == "add" and items:
                for item in items:
                    db.add_ingredient(user_id, item)
                names = ", ".join(items)
                await update.message.reply_text(f"✅ Eklendi: {names}")
            elif intent == "remove" and items:
                removed, not_found = [], []
                for item in items:
                    if db.remove_ingredient(user_id, item):
                        removed.append(item)
                    else:
                        not_found.append(item)
                parts = []
                if removed:
                    parts.append(f"✅ Çıkarıldı: {', '.join(removed)}")
                if not_found:
                    parts.append(f"❌ Bulunamadı: {', '.join(not_found)}")
                await update.message.reply_text("\n".join(parts))
            else:
                ingredients = db.get_ingredients(user_id)
                history = db.get_chat_history(user_id)
                db.add_message(user_id, "user", text)
                response = await gemini.chat(text, ingredients, history)
                db.add_message(user_id, "assistant", response)
                await update.message.reply_text(response)
        except Exception:
            await update.message.reply_text("Bir hata oluştu, tekrar dene.")

    async def _handle_photo_confirmation(update, context, pending, text):
        user_id = update.effective_user.id
        lower = text.lower()

        if lower in ["evet", "hepsi", "hepsini ekle", "ekle"]:
            for item in pending:
                db.add_ingredient(user_id, item)
            await update.message.reply_text(f"✅ {len(pending)} malzeme eklendi!")
        elif any(c.isdigit() for c in text):
            nums = [int(n.strip()) for n in text.replace(" ", ",").split(",") if n.strip().isdigit()]
            added = []
            for n in nums:
                if 1 <= n <= len(pending):
                    db.add_ingredient(user_id, pending[n - 1])
                    added.append(pending[n - 1])
            if added:
                await update.message.reply_text(f"✅ Eklendi: {', '.join(added)}")
            else:
                await update.message.reply_text("Geçerli numara bulamadım.")
        elif lower in ["hayır", "iptal", "yok"]:
            await update.message.reply_text("Tamam, eklemedim.")
        else:
            await update.message.reply_text("Hepsini ekleyeyim mi? 'evet' veya numara yaz (ör: 1,3)")
            return

        context.user_data.pop("pending_ingredients", None)

    return {
        "start": start,
        "liste": liste,
        "ekle": ekle,
        "sil": sil,
        "neyapsam": neyapsam,
        "gecmis": gecmis,
        "temizle": temizle,
        "handle_photo": handle_photo,
        "handle_text": handle_text,
    }
```

- [ ] **Step 2: Commit**

```bash
git add bot/handlers.py
git commit -m "feat: add all bot handlers (commands, photo, text)"
```

---

### Task 6: Main Entry Point

**Files:**
- Create: `bot/main.py`

- [ ] **Step 1: Implement main.py**

```python
# bot/main.py
import os
from dotenv import load_dotenv
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters
from bot.database import Database
from bot.gemini_client import GeminiClient
from bot.handlers import create_handlers


def main():
    load_dotenv()

    token = os.getenv("TELEGRAM_TOKEN")
    gemini_key = os.getenv("GEMINI_API_KEY")

    if not token or not gemini_key:
        print("TELEGRAM_TOKEN ve GEMINI_API_KEY .env dosyasında tanımlanmalı!")
        return

    db = Database("bot_data.db")
    db.init()

    gemini = GeminiClient(gemini_key)
    handlers = create_handlers(db, gemini)

    app = ApplicationBuilder().token(token).build()

    app.add_handler(CommandHandler("start", handlers["start"]))
    app.add_handler(CommandHandler("liste", handlers["liste"]))
    app.add_handler(CommandHandler("ekle", handlers["ekle"]))
    app.add_handler(CommandHandler("sil", handlers["sil"]))
    app.add_handler(CommandHandler("neyapsam", handlers["neyapsam"]))
    app.add_handler(CommandHandler("gecmis", handlers["gecmis"]))
    app.add_handler(CommandHandler("temizle", handlers["temizle"]))
    app.add_handler(MessageHandler(filters.PHOTO, handlers["handle_photo"]))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handlers["handle_text"]))

    print("Şef Bot çalışıyor...")
    app.run_polling()


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Commit**

```bash
git add bot/main.py
git commit -m "feat: add main entry point with handler registration"
```

---

### Task 7: Dockerfile & README

**Files:**
- Create: `Dockerfile`
- Create: `README.md`

- [ ] **Step 1: Create Dockerfile**

```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
CMD ["python", "-m", "bot.main"]
```

- [ ] **Step 2: Create README.md**

```markdown
# Şef Bot — Telegram Mutfak Asistanı

Evdeki malzemeleri takip eden ve AI destekli yemek önerisi yapan Telegram botu.

## Kurulum

1. Telegram'da @BotFather ile bot oluştur, token'ı al
2. Google AI Studio'dan Gemini API key al
3. `.env.example` dosyasını `.env` olarak kopyala, token'ları yaz

\```bash
cp .env.example .env
pip install -r requirements.txt
python -m bot.main
\```

## Komutlar

| Komut | Açıklama |
|-------|----------|
| /start | Başlangıç mesajı |
| /liste | Malzeme listesi |
| /ekle domates biber | Malzeme ekle |
| /sil domates | Malzeme sil |
| /neyapsam | Tarif önerisi |
| /gecmis | Sohbet geçmişi |
| /temizle | Listeyi sıfırla |

Ayrıca doğal dille yazabilirsin: "elma ve portakal aldım", "süt bitti", "menemen nasıl yapılır?"

## Deploy (Railway)

1. GitHub'a push et
2. Railway'de "New Project → Deploy from GitHub" seç
3. Environment variables ekle (TELEGRAM_TOKEN, GEMINI_API_KEY)
```

- [ ] **Step 3: Create .gitignore**

```
__pycache__/
*.pyc
.env
venv/
bot_data.db
.pytest_cache/
```

- [ ] **Step 4: Commit**

```bash
git add Dockerfile README.md .gitignore
git commit -m "chore: add Dockerfile, README, and gitignore"
```

---

### Task 8: Integration Test & Final Verification

- [ ] **Step 1: Run all tests**

```bash
pytest tests/ -v
```

Expected: All PASS

- [ ] **Step 2: Verify bot starts without crash (dry run)**

```bash
python -c "from bot.database import Database; from bot.gemini_client import GeminiClient; from bot.handlers import create_handlers; print('All imports OK')"
```

Expected: `All imports OK`

- [ ] **Step 3: Final commit**

```bash
git add .
git commit -m "chore: final verification, all tests pass"
```
