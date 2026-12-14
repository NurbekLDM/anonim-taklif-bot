from html import escape

TOPIC_NAME = "💡 Takliflar"

# ---------- Guruh ----------
ONLY_ADMIN = "Bu buyruq faqat guruh adminlari uchun."
BOT_NOT_ADMIN = "Avval meni guruhda <b>admin</b> qiling, keyin /setup ni qayta yozing."
NEED_TOPIC_RIGHT = (
    "Yangi topik ochish uchun menga <b>«Topiklarni boshqarish»</b> huquqini bering.\n"
    "Yoki mavjud takliflar topigi ichida /setup yozing — o'sha topikni ishlataman."
)
NOT_SET_UP = "Bu guruh hali ulanmagan. Avval /setup yozing."
DISABLED = "⏸ Takliflar qabul qilish to'xtatildi. Qayta yoqish uchun /setup yozing."


def setup_done(created_topic: bool) -> str:
    where = "Yangi «Takliflar» topigi ochildi" if created_topic else "Takliflar shu yerga keladi"
    return f"✅ Tayyor! {where}. Havola pin qilindi."


def intro(link: str) -> str:
    return (
        "💡 <b>Anonim takliflar</b>\n\n"
        "Ish, jamoa yoki jarayonlar bo'yicha taklifingiz bormi? Pastdagi tugmani bosib botga yozing.\n\n"
        "🔒 Kim yozgani hech qayerda saqlanmaydi — adminlar ham, bot egasi ham ko'ra olmaydi.\n"
        "🕓 Taklif darhol emas, keyingi 1–2 kun ichida tasodifiy vaqtda shu yerga chiqadi, "
        "shuning uchun yozgan vaqtingizdan ham kimligingizni bilib bo'lmaydi.\n\n"
        f"Havola: {link}"
    )


def status(g) -> str:
    return (
        "⚙️ <b>Sozlamalar</b>\n"
        f"Holat: {'✅ yoqilgan' if g.active else '⏸ o’chirilgan'}\n"
        f"Kechikish: {g.min_delay_hours}–{g.max_delay_hours} soat  (/delay 2 30)\n"
        f"Yuborish soatlari: {g.work_start}:00–{g.work_end}:00  (/hours 9 19)\n"
        f"Faqat ish kunlari: {'ha' if g.weekdays_only else 'yo’q'}  (/weekdays on|off)\n"
        f"Vaqt zonasi: {g.timezone}"
    )


GROUP_HELP = (
    "<b>Admin buyruqlari</b>\n"
    "/setup — guruhni ulash (topik ichida yozsangiz o'sha topik ishlatiladi)\n"
    "/link — taklif havolasini qayta chiqarish\n"
    "/status — sozlamalar\n"
    "/delay MIN MAX — kechikish oralig'i, soatda (masalan /delay 2 30)\n"
    "/hours BOSH OXIR — qaysi soatlarda chiqsin (masalan /hours 9 19)\n"
    "/weekdays on|off — faqat ish kunlari\n"
    "/off — takliflarni to'xtatish"
)
BAD_DELAY = "Format: /delay 2 30  (0 ≤ MIN ≤ MAX ≤ 168)"
BAD_HOURS = "Format: /hours 9 19  (0 ≤ BOSH < OXIR ≤ 24)"
BAD_WEEKDAYS = "Format: /weekdays on  yoki  /weekdays off"
SAVED = "✅ Saqlandi."

# ---------- Shaxsiy chat ----------
HOW_TO = (
    "👋 Salom! Men anonim takliflar botiman.\n\n"
    "Taklif yozish uchun guruhingizdagi «Takliflar» topigida pin qilingan "
    "havolani bosing — shunda taklif aynan o'sha guruhga boradi."
)
BAD_LINK = "Bu havola eskirgan yoki guruhda takliflar o'chirilgan."
NOT_MEMBER = "Siz bu guruh a'zosi emassiz, shuning uchun taklif yubora olmaysiz."
LIMIT_REACHED = "Bugun uchun taklif limiti tugadi. Ertaga yana yozishingiz mumkin 🙂"
ONLY_TEXT = "Hozircha faqat matnli taklif qabul qilinadi. Matn ko'rinishida yozing."
PRESS_BUTTON = "Yuqoridagi xabarda «Yuborish» yoki «Bekor qilish» tugmasini bosing."
CANCELLED = "❌ Bekor qilindi. Matn o'chirildi, bu xabar ham 10 soniyadan keyin o'chadi."
NOTHING_TO_CANCEL = "Bekor qiladigan narsa yo'q."
SESSION_EXPIRED = "Sessiya eskirdi. Guruhdagi havolani qayta bosing."
ACCEPTED = (
    "✅ Taklifingiz qabul qilindi.\n\n"
    "U keyingi 1–2 kun ichida tasodifiy vaqtda guruhga chiqadi. "
    "Chatdagi barcha xabarlar o'chirildi, bu xabar ham 10 soniyadan keyin o'chadi."
)
BTN_SEND = "✅ Yuborish"
BTN_CANCEL = "❌ Bekor qilish"
BTN_WRITE = "✍️ Taklif yozish"


def ask(title: str) -> str:
    return (
        f"✍️ <b>{escape(title or 'Guruh')}</b> uchun taklifingizni bitta xabar qilib yozing.\n\n"
        "🔒 Ismingiz, username'ingiz va yozgan vaqtingiz hech qayerda saqlanmaydi.\n"
        "Bekor qilish: /cancel"
    )


def too_long(limit: int) -> str:
    return f"Matn juda uzun. Iltimos, {limit} belgidan qisqaroq yozing."


def too_short(limit: int) -> str:
    return f"Matn juda qisqa (kamida {limit} belgi)."


def preview(text: str) -> str:
    return f"Guruhga shunday ko'rinishda boradi:\n\n{group_post(text)}"


def group_post(text: str) -> str:
    return f"💡 <b>Anonim taklif</b>\n\n{escape(text)}"
