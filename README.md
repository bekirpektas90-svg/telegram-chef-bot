# Şef Bot — Telegram Mutfak Asistanı

Evdeki malzemeleri takip eden ve AI destekli yemek önerisi yapan Telegram botu.

## Kurulum

1. Telegram'da @BotFather ile bot oluştur, token'ı al
2. Google AI Studio'dan Gemini API key al
3. `.env.example` dosyasını `.env` olarak kopyala, token'ları yaz

```bash
cp .env.example .env
pip install -r requirements.txt
python -m bot.main
```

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
