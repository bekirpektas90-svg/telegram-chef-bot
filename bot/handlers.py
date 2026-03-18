import logging
import traceback

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ContextTypes, ConversationHandler, CommandHandler,
    MessageHandler, CallbackQueryHandler, filters,
)
from bot.database import Database
from bot.claude_client import ClaudeClient
from bot.nutrition import calculate_daily_needs, format_household_summary, ACTIVITY_LABELS

logger = logging.getLogger(__name__)

# Conversation states
(ASK_PERSON_COUNT, ASK_NAME, ASK_GENDER, ASK_AGE,
 ASK_HEIGHT, ASK_WEIGHT, ASK_ACTIVITY) = range(7)


def create_handlers(db: Database, ai: ClaudeClient):

    # --- onboarding ---

    async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user_id = update.effective_user.id
        profiles = db.get_profiles(user_id)

        if profiles:
            summary = format_household_summary(profiles)
            await update.message.reply_text(
                f"Tekrar hoş geldin! 👨‍🍳\n\n{summary}\n\n"
                "Profili sıfırlamak için /profilsil yaz."
            )
            return ConversationHandler.END

        await update.message.reply_text(
            "Merhaba! Ben Şef Bot 👨‍🍳\n\n"
            "Seni tanımak istiyorum ki sana en uygun tarifleri önereyim.\n\n"
            "Kaç kişilik yemek yapıyorsun genelde?"
        )
        keyboard = [
            [
                InlineKeyboardButton("1 kişi", callback_data="count_1"),
                InlineKeyboardButton("2 kişi", callback_data="count_2"),
            ],
            [
                InlineKeyboardButton("3 kişi", callback_data="count_3"),
                InlineKeyboardButton("4 kişi", callback_data="count_4"),
            ],
        ]
        await update.message.reply_text(
            "Seç:",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )
        return ASK_PERSON_COUNT

    async def ask_person_count(update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        count = int(query.data.split("_")[1])
        context.user_data["onboarding"] = {
            "person_count": count,
            "current_person": 1,
            "persons": [],
        }
        await query.edit_message_text(f"✅ {count} kişilik ayarlanıyor.\n\n1. kişinin adını yaz:")
        return ASK_NAME

    async def ask_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
        name = update.message.text.strip()
        if not name or len(name) > 50:
            await update.message.reply_text("Lütfen geçerli bir isim yaz.")
            return ASK_NAME

        ob = context.user_data["onboarding"]
        if len(ob["persons"]) < ob["current_person"]:
            ob["persons"].append({"name": name})
        else:
            ob["persons"][ob["current_person"] - 1]["name"] = name

        keyboard = [
            [
                InlineKeyboardButton("👨 Erkek", callback_data="gender_male"),
                InlineKeyboardButton("👩 Kadın", callback_data="gender_female"),
            ]
        ]
        await update.message.reply_text(
            f"{name} için cinsiyet:",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )
        return ASK_GENDER

    async def ask_gender(update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        gender = query.data.split("_")[1]
        ob = context.user_data["onboarding"]
        ob["persons"][ob["current_person"] - 1]["gender"] = gender
        gender_label = "Erkek" if gender == "male" else "Kadın"
        await query.edit_message_text(f"✅ {gender_label}\n\nYaşını yaz (örn: 28):")
        return ASK_AGE

    async def ask_age(update: Update, context: ContextTypes.DEFAULT_TYPE):
        try:
            age = int(update.message.text.strip())
            if not 10 <= age <= 100:
                raise ValueError
        except ValueError:
            await update.message.reply_text("10-100 arası bir yaş yaz.")
            return ASK_AGE

        ob = context.user_data["onboarding"]
        ob["persons"][ob["current_person"] - 1]["age"] = age
        await update.message.reply_text(f"✅ {age} yaş\n\nBoyunu yaz (cm, örn: 175):")
        return ASK_HEIGHT

    async def ask_height(update: Update, context: ContextTypes.DEFAULT_TYPE):
        try:
            height = int(update.message.text.strip())
            if not 100 <= height <= 220:
                raise ValueError
        except ValueError:
            await update.message.reply_text("100-220 arası boy (cm) yaz.")
            return ASK_HEIGHT

        ob = context.user_data["onboarding"]
        ob["persons"][ob["current_person"] - 1]["height_cm"] = height
        await update.message.reply_text(f"✅ {height} cm\n\nKilosunu yaz (kg, örn: 70):")
        return ASK_WEIGHT

    async def ask_weight(update: Update, context: ContextTypes.DEFAULT_TYPE):
        try:
            weight = int(update.message.text.strip())
            if not 30 <= weight <= 250:
                raise ValueError
        except ValueError:
            await update.message.reply_text("30-250 arası kilo (kg) yaz.")
            return ASK_WEIGHT

        ob = context.user_data["onboarding"]
        ob["persons"][ob["current_person"] - 1]["weight_kg"] = weight

        keyboard = [
            [InlineKeyboardButton("🪑 Hareketsiz", callback_data="act_sedentary")],
            [InlineKeyboardButton("🚶 Az hareketli", callback_data="act_light")],
            [InlineKeyboardButton("🏃 Orta", callback_data="act_moderate")],
            [InlineKeyboardButton("💪 Aktif", callback_data="act_active")],
            [InlineKeyboardButton("🔥 Çok aktif", callback_data="act_very_active")],
        ]
        await update.message.reply_text(
            f"✅ {weight} kg\n\nAktivite seviyesi:",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )
        return ASK_ACTIVITY

    async def ask_activity(update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        activity = query.data.split("_", 1)[1]
        ob = context.user_data["onboarding"]
        person = ob["persons"][ob["current_person"] - 1]
        person["activity_level"] = activity

        needs = calculate_daily_needs(
            person["gender"], person["age"],
            person["height_cm"], person["weight_kg"], activity,
        )
        person["daily_calories"] = needs["calories"]
        person["daily_protein"] = needs["protein"]

        activity_label = ACTIVITY_LABELS.get(activity, activity)
        await query.edit_message_text(f"✅ {activity_label}")

        if ob["current_person"] < ob["person_count"]:
            ob["current_person"] += 1
            idx = ob["current_person"]
            await query.message.reply_text(f"\n{idx}. kişinin adını yaz:")
            return ASK_NAME
        else:
            return await _finish_onboarding(query.message, context)

    async def _finish_onboarding(message, context):
        user_id = context._user_id if hasattr(context, '_user_id') else message.chat.id
        ob = context.user_data["onboarding"]

        for i, person in enumerate(ob["persons"], 1):
            db.save_profile(user_id, i, person)

        profiles = db.get_profiles(user_id)
        summary = format_household_summary(profiles)

        await message.reply_text(
            f"🎉 Profil kaydedildi!\n\n{summary}\n\n"
            "Artık sana özel tarif önerebilirim!\n\n"
            "Yapabileceklerim:\n"
            "📷 Fotoğraf gönder → malzemeleri tanırım\n"
            "✏️ 'elma ekle' yaz → listeye eklerim\n"
            "/liste → malzemelerini gösterir\n"
            "/neyapsam → kişisel tarif önerir\n"
            "/profil → profil bilgilerin\n"
            "/tercih → tercihlerini yönet\n"
            "/gecmis → sohbet geçmişi\n"
            "/temizle → malzeme listesini sıfırla\n\n"
            "Ya da direkt soru sor, sohbet edelim!"
        )
        context.user_data.pop("onboarding", None)
        return ConversationHandler.END

    async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
        context.user_data.pop("onboarding", None)
        await update.message.reply_text("Kurulum iptal edildi. /start ile tekrar başlayabilirsin.")
        return ConversationHandler.END

    # --- profile commands ---

    async def profil(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user_id = update.effective_user.id
        profiles = db.get_profiles(user_id)
        if not profiles:
            await update.message.reply_text("Henüz profil yok. /start ile kurulumu yap!")
            return
        summary = format_household_summary(profiles)
        prefs = db.get_preferences(user_id)
        pref_text = ""
        if prefs:
            pref_text = "\n\n📌 Tercihlerim:\n"
            for i, p in enumerate(prefs, 1):
                pref_text += f"  {i}. {p['preference']}\n"
        await update.message.reply_text(f"👤 Profil Bilgileri\n\n{summary}{pref_text}")

    async def profilsil(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user_id = update.effective_user.id
        db.clear_profiles(user_id)
        await update.message.reply_text("🗑️ Profil silindi. /start ile yeniden kurulum yapabilirsin.")

    # --- preference commands ---

    async def tercih(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user_id = update.effective_user.id
        args = context.args

        if not args:
            prefs = db.get_preferences(user_id)
            if not prefs:
                await update.message.reply_text(
                    "📌 Henüz tercih yok.\n\n"
                    "Kullanım:\n"
                    "/tercih ekle glutensiz tarifler istiyorum\n"
                    "/tercih sil 1\n"
                    "/tercih temizle\n\n"
                    "Veya doğal dille yaz:\n"
                    "\"bundan sonra makarna önerme\""
                )
                return
            lines = ["📌 Tercihlerim:\n"]
            for i, p in enumerate(prefs, 1):
                lines.append(f"  {i}. {p['preference']}")
            lines.append("\nSilmek için: /tercih sil [numara]")
            await update.message.reply_text("\n".join(lines))
            return

        action = args[0].lower()

        if action == "ekle" and len(args) > 1:
            pref_text = " ".join(args[1:])
            db.add_preference(user_id, pref_text)
            await update.message.reply_text(f"✅ Tercih eklendi: {pref_text}")
        elif action == "sil" and len(args) > 1:
            try:
                idx = int(args[1])
                prefs = db.get_preferences(user_id)
                if 1 <= idx <= len(prefs):
                    pref = prefs[idx - 1]
                    db.remove_preference(user_id, pref["id"])
                    await update.message.reply_text(f"✅ Tercih silindi: {pref['preference']}")
                else:
                    await update.message.reply_text("Geçersiz numara.")
            except ValueError:
                await update.message.reply_text("Kullanım: /tercih sil [numara]")
        elif action == "temizle":
            db.clear_preferences(user_id)
            await update.message.reply_text("🗑️ Tüm tercihler silindi.")
        else:
            await update.message.reply_text(
                "Kullanım:\n"
                "/tercih → listele\n"
                "/tercih ekle [tercih]\n"
                "/tercih sil [numara]\n"
                "/tercih temizle"
            )

    # --- existing commands ---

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
            profiles = db.get_profiles(user_id)
            preferences = db.get_preferences(user_id)
            recipes = await ai.suggest_recipes(items, profiles, preferences)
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
            history = db.get_chat_history(user_id)
            intent_result = await ai.detect_intent(text, history)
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
            elif intent == "preference_add" and items:
                for item in items:
                    db.add_preference(user_id, item)
                await update.message.reply_text(f"📌 Tercih kaydedildi: {', '.join(items)}")
            elif intent == "preference_remove" and items:
                prefs = db.get_preferences(user_id)
                removed_any = False
                for item in items:
                    for p in prefs:
                        if item.lower() in p["preference"].lower():
                            db.remove_preference(user_id, p["id"])
                            removed_any = True
                            break
                if removed_any:
                    await update.message.reply_text("✅ Tercih kaldırıldı.")
                else:
                    await update.message.reply_text("Eşleşen tercih bulamadım. /tercih ile listele.")
            else:
                ingredients = db.get_ingredients(user_id)
                profiles = db.get_profiles(user_id)
                preferences = db.get_preferences(user_id)
                db.add_message(user_id, "user", text)
                response = await ai.chat(text, ingredients, history, profiles, preferences)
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

    # --- build conversation handler ---

    onboarding_conv = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            ASK_PERSON_COUNT: [CallbackQueryHandler(ask_person_count, pattern=r"^count_")],
            ASK_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_name)],
            ASK_GENDER: [CallbackQueryHandler(ask_gender, pattern=r"^gender_")],
            ASK_AGE: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_age)],
            ASK_HEIGHT: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_height)],
            ASK_WEIGHT: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_weight)],
            ASK_ACTIVITY: [CallbackQueryHandler(ask_activity, pattern=r"^act_")],
        },
        fallbacks=[CommandHandler("iptal", cancel)],
        per_user=True,
        per_chat=True,
        per_message=False,
    )

    return {
        "onboarding_conv": onboarding_conv,
        "liste": liste,
        "ekle": ekle,
        "sil": sil,
        "neyapsam": neyapsam,
        "gecmis": gecmis,
        "temizle": temizle,
        "profil": profil,
        "profilsil": profilsil,
        "tercih": tercih,
        "handle_photo": handle_photo,
        "handle_text": handle_text,
    }
