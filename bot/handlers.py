import logging
import traceback

from telegram import Update
from telegram.ext import ContextTypes
from bot.database import Database
from bot.claude_client import ClaudeClient

logger = logging.getLogger(__name__)


def create_handlers(db: Database, ai: ClaudeClient):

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
            recipes = await ai.suggest_recipes(items)
            db.add_message(user_id, "user", "/neyapsam")
            db.add_message(user_id, "assistant", recipes)
            await update.message.reply_text(recipes)
        except Exception as e:
            logger.error(f"neyapsam error: {e}\n{traceback.format_exc()}")
            await update.message.reply_text(f"Hata: {e}")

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
            recognized = await ai.recognize_photo(bytes(image_bytes))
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
            logger.error(f"handle_photo error: {e}\n{traceback.format_exc()}")
            await update.message.reply_text(f"Fotoğraf hatası: {e}")

    async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user_id = update.effective_user.id
        text = update.message.text.strip()

        pending = context.user_data.get("pending_ingredients")
        if pending:
            return await _handle_photo_confirmation(update, context, pending, text)

        try:
            intent_result = await ai.detect_intent(text)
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
                response = await ai.chat(text, ingredients, history)
                db.add_message(user_id, "assistant", response)
                await update.message.reply_text(response)
        except Exception as e:
            logger.error(f"handle_text error: {e}\n{traceback.format_exc()}")
            await update.message.reply_text(f"Hata: {e}")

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
