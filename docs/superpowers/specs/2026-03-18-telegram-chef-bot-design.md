# Telegram Chef Bot — Tasarım Dökümanı

## Özet

Evdeki malzemelerin takibini yapan ve AI destekli yemek önerisi veren bir Telegram botu. Hem fotoğrafla hem mesajla malzeme eklenebilir, serbest sohbet ile mutfak asistanı olarak çalışır.

## Teknoloji Kararları

| Alan | Seçim | Neden |
|------|-------|-------|
| Dil | Python 3.11+ | Basit, geniş ekosistem |
| Bot framework | python-telegram-bot | Aktif, iyi dökümante |
| AI | Google Gemini 1.5 Flash | Ucuz, ücretsiz tier, vision desteği |
| Veritabanı | SQLite | Kurulumu sıfır, Railway uyumlu |
| Deploy | Railway | Ücretsiz tier, kolay deploy |

## Mimari

```
Kullanıcı (Telegram)
       ↓
  Telegram Bot (python-telegram-bot)
       ↓
  ┌──────────────────────────┐
  │     Bot Handler          │
  │                          │
  │  KOMUTLAR:               │
  │  - /start                │
  │  - /liste                │
  │  - /ekle <malzeme>       │
  │  - /sil <malzeme>        │
  │  - /neyapsam             │
  │  - /gecmis               │
  │  - 📷 Fotoğraf           │
  │                          │
  │  SERBEST MESAJ:          │
  │  - Gemini AI agent       │
  └──────────┬───────────────┘
             │
     ┌───────┼────────┐
     │       │        │
  SQLite   SQLite   Gemini API
  (malzeme  (sohbet   (AI agent
   listesi)  geçmişi)  + vision
                       + tarif)
```

### Mesaj yönlendirme

Tüm serbest mesajlar Gemini'ye gönderilir. Gemini:
- Soruları doğrudan cevaplar
- "ekle", "sil", "bitti" gibi niyetleri tanıyıp uygun veritabanı işlemini tetikler
- Kullanıcının komut bilmesine gerek kalmaz

## Veritabanı Şeması

```sql
CREATE TABLE ingredients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    quantity TEXT,
    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE chat_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    role TEXT NOT NULL,        -- "user" veya "assistant"
    content TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_ingredients_user ON ingredients(user_id);
CREATE INDEX idx_chat_user ON chat_history(user_id, created_at);
```

## Dosya Yapısı

```
telegram-chef-bot/
├── bot/
│   ├── __init__.py
│   ├── main.py              -- Bot başlatma, handler kayıt
│   ├── handlers.py          -- Komut ve mesaj işleyiciler
│   ├── database.py          -- SQLite işlemleri
│   ├── gemini_client.py     -- Gemini API (vision + chat)
│   └── prompts.py           -- System prompt'lar
├── .env                     -- TELEGRAM_TOKEN, GEMINI_API_KEY
├── requirements.txt
├── Dockerfile               -- Railway deploy için
└── README.md
```

## Temel Akışlar

### 1. Fotoğraf ile malzeme ekleme

1. Kullanıcı fotoğraf gönderir
2. Bot fotoğrafı Gemini Vision'a gönderir: "Bu fotoğraftaki yiyecek malzemelerini Türkçe listele"
3. Gemini malzeme listesi döner
4. Bot listeyi numaralı şekilde gösterir, onay ister
5. Kullanıcı onaylar (hepsi veya seçerek)
6. Onaylanan malzemeler SQLite'a eklenir

### 2. Mesajla malzeme ekleme/silme

1. Serbest mesaj Gemini'ye gönderilir
2. Gemini niyeti anlar (ekleme/silme/soru)
3. Ekleme/silme ise → bot veritabanı işlemi yapar
4. Soru ise → Gemini cevabı doğrudan gösterilir

### 3. Yemek önerisi (/neyapsam)

1. SQLite'dan kullanıcının tüm malzemeleri çekilir
2. Malzeme listesi Gemini'ye gönderilir
3. Prompt: "Bu malzemelerle yapılabilecek 3 Türk yemeği öner, kısa açıklama ve süre ver"
4. Kullanıcı birini seçerse detaylı tarif verilir

### 4. Serbest sohbet

1. Her mesaj + son 20 sohbet geçmişi + malzeme listesi → Gemini'ye gönderilir
2. System prompt mutfak asistanı rolü verir
3. Cevap kullanıcıya iletilir ve chat_history'ye kaydedilir

## System Prompt

```
Sen bir Türk mutfak asistanısın. Adın "Şef Bot". 
Kullanıcının evindeki malzemeleri biliyorsun ve yemek/mutfak 
konusunda yardım ediyorsun.

Mevcut malzemeler: {malzeme_listesi}

Kurallar:
- Türkçe cevap ver
- Tarif önerirken eldeki malzemeleri öncelikle kullan
- Eksik malzeme varsa belirt
- Samimi ve yardımsever ol
- Yemek dışı konularda da yardımcı olabilirsin ama 
  uzmanlık alanın mutfak
```

## Uzun Süreli Hafıza

- Her mesaj (user + assistant) `chat_history` tablosuna kaydedilir
- Her istekte son 20 mesaj context olarak Gemini'ye gönderilir
- `/gecmis` komutu ile geçmiş görüntülenebilir veya silinebilir
- Eski mesajlar silinmez, sadece context penceresi son 20 ile sınırlıdır

## Kısıtlamalar ve Gelecek İyileştirmeler

- v1'de tek kullanıcı desteği yeterli (multi-user altyapı hazır ama test edilmeyecek)
- Fotoğraf tanıma %100 doğru olmayabilir, onay mekanizması bu riski azaltır
- Railway ücretsiz tier'da SQLite dosyası ephemeral olabilir — persistent volume gerekebilir
