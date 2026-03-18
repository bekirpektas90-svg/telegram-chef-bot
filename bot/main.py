import os
import logging
from dotenv import load_dotenv

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters
from bot.database import Database
from bot.claude_client import ClaudeClient
from bot.handlers import create_handlers


def main():
    load_dotenv()

    token = os.getenv("TELEGRAM_TOKEN")
    anthropic_key = os.getenv("ANTHROPIC_API_KEY")

    if not token or not anthropic_key:
        print("TELEGRAM_TOKEN ve ANTHROPIC_API_KEY .env dosyasında tanımlanmalı!")
        return

    database_url = os.getenv("DATABASE_URL")
    db = Database(database_url)
    db.init()

    ai = ClaudeClient(anthropic_key)
    handlers = create_handlers(db, ai)

    app = ApplicationBuilder().token(token).build()

    app.add_handler(handlers["onboarding_conv"])
    app.add_handler(CommandHandler("liste", handlers["liste"]))
    app.add_handler(CommandHandler("ekle", handlers["ekle"]))
    app.add_handler(CommandHandler("sil", handlers["sil"]))
    app.add_handler(CommandHandler("neyapsam", handlers["neyapsam"]))
    app.add_handler(CommandHandler("gecmis", handlers["gecmis"]))
    app.add_handler(CommandHandler("temizle", handlers["temizle"]))
    app.add_handler(CommandHandler("profil", handlers["profil"]))
    app.add_handler(CommandHandler("profilsil", handlers["profilsil"]))
    app.add_handler(CommandHandler("tercih", handlers["tercih"]))
    app.add_handler(MessageHandler(filters.PHOTO, handlers["handle_photo"]))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handlers["handle_text"]))

    print("Şef Bot çalışıyor...")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
