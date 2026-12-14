# Anonim taklif bot

Telegram guruhlar uchun anonim takliflar boti. User botga taklif yozadi, bot uni
**tasodifiy kechikish bilan** (standart: 2–30 soat, sutkaning istalgan vaqtida)
guruhdagi «💡 Takliflar» topigiga yuboradi. Bitta bot istalgancha guruhga xizmat qiladi.

## Anonimlik — nima saqlanadi, nima saqlanmaydi

| Saqlanadi (DB) | Saqlanmaydi |
|---|---|
| Guruh: `chat_id`, topik ID, havola kodi, sozlamalar | user ID, username, ism |
| Navbatdagi taklif: matn, guruh, **yuborilish vaqti** | taklif **yozilgan** vaqti |
| | yozilgan tartib (ID tasodifiy UUID) |

- Taklif yuborilishi bilan DB'dan o'chiriladi. SQLite `secure_delete=ON` rejimida,
  ya'ni o'chirilgan ma'lumot fayl ichida qoldiq bo'lib qolmaydi.
- Bot taklifni **forward qilmaydi**, o'zi yangi xabar sifatida yozadi.
- Taklif qabul qilingach, userning xabari bot chatidan o'chiriladi.
- Kunlik limit user ID'ni saqlamaydi: har kuni yangilanadigan maxfiy kalit bilan
  HMAC olinadi va u faqat RAM'da turadi.
- Loglarda user ma'lumoti ham, taklif matni ham yo'q, faqat xato turlari bor.
- Bir vaqtda yuborilishi kerak bo'lgan takliflar aralash tartibda chiqadi.

**Cheklovlar (halol):** Telegram'ning o'zi kim botga yozganini biladi. Server egasi
kodni o'zgartirib log yoqishi nazariy jihatdan mumkin, shuning uchun bu kod ochiq.
Yozish uslubi orqali taxmin qilinishini bot oldini ololmaydi.

## O'rnatish

1. @BotFather → `/newbot` → token oling. `/setjoingroups` → Enable.
2. `.env.example` faylidan nusxa olib `.env` yarating va `BOT_TOKEN`ni yozing.
3. Ishga tushirish:

```bash
docker compose up -d --build
```

yoki lokal:

```bash
python -m venv .venv && .venv/Scripts/activate   # Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m app.main
```

## Guruhga ulash

1. Botni guruhga qo'shing va **admin** qiling (topik ochish uchun «Topiklarni boshqarish» huquqi kerak).
2. Guruhda `/setup` yozing:
   - topiklar yoqilgan bo'lsa, bot yangi «💡 Takliflar» topigini ochadi;
   - **mavjud topikdan foydalanish uchun** `/setup`ni o'sha topik ichida yozing;
   - topiksiz oddiy guruhda takliflar umumiy chatga boradi.
3. Bot taklif havolasini (`t.me/Bot?start=KOD`) yuboradi va pin qiladi.
   Faqat shu guruh a'zolari taklif yubora oladi.

### Admin buyruqlari

| Buyruq | Vazifasi |
|---|---|
| `/setup` | Guruhni ulash yoki topikni almashtirish |
| `/link` | Havolani qayta chiqarish |
| `/status` | Sozlamalar |
| `/delay 2 30` | Kechikish oralig'i (soat) |
| `/hours 9 19` | Faqat shu soatlarda chiqsin (standart 0–24, ya'ni kun bo'yi; Asia/Tashkent) |
| `/weekdays on` | Faqat dushanba–juma |
| `/off` | To'xtatish |

## Testlar

```bash
pytest
```
