"""Three-language support (uz Latin / ru / en) for the bot's CHAT surfaces.

Scope: developer DM chat, /ask and agent replies (what the owner and
developers read in Telegram). The bug-report *pipeline* output (summary for
staff in groups) keeps its own prompts. No LLM call happens here: the language
of the user's message is detected locally and handed to the model as a
directive, so the answer follows the user (ru->ru, en->en, uz->uz).
"""
from __future__ import annotations

import re

LANGS = ("uz", "ru", "en")
DEFAULT_LANG = "uz"
LANG_NAMES = {"uz": "Uzbek (Latin script)", "ru": "Russian", "en": "English"}

_UZ_CYR = set("ўқғҳЎҚҒҲ")
_WORD = re.compile(r"[a-zA-Z\u0400-\u04FF'‘’ʻʼ`]+")
_UZ_WORDS = {
    "salom", "assalomu", "alaykum", "qanday", "nima", "nega", "qachon", "qayerda", "bilan",
    "uchun", "men", "siz", "sen", "biz", "yoki", "bor", "yoq", "kerak", "qil", "qilib", "iltimos",
    "rahmat", "ha", "bu", "va", "ham", "endi", "mumkin", "bolsa", "boladi", "xato", "ishlamayapti",
    "tekshir", "yoz", "ko'rsat", "korsat", "qani", "mana", "shu", "lekin", "agar", "keyin", "hozir",
    "qaysi", "nechta", "bormi", "yo'q", "yoqmi", "ishla", "tuzat", "qo'sh", "qosh", "o'zgartir",
}
_EN_WORDS = {
    "the", "is", "are", "was", "what", "how", "why", "when", "where", "can", "could", "please", "you",
    "i", "my", "to", "of", "and", "this", "that", "with", "for", "it", "do", "does", "not", "have",
    "has", "show", "fix", "check", "why", "hello", "hi", "thanks", "thank", "in", "on", "me", "we",
    "should", "would", "there", "from", "about", "a", "an", "be", "will", "just", "need", "want",
}
_RU_LAT_WORDS = {"privet", "spasibo", "pozhaluysta", "kak", "chto"}  # transliterated Russian -> ru


def _norm(s: str) -> str:
    return s.lower().replace("’", "'").replace("‘", "'").replace("ʻ", "'").replace("ʼ", "'").replace("`", "'")


def detect_language(text: str | None, default: str = DEFAULT_LANG) -> str:
    """Return 'uz' | 'ru' | 'en' for [text]; [default] when it is too short/ambiguous."""
    default = default if default in LANGS else DEFAULT_LANG
    t = (text or "").strip()
    if not t:
        return default
    cyr = sum(1 for c in t if "\u0400" <= c <= "\u04FF")
    lat = sum(1 for c in t if c.isascii() and c.isalpha())
    if cyr > lat:
        # Cyrillic Uzbek has its own letters; plain Cyrillic is Russian.
        return "uz" if any(c in _UZ_CYR for c in t) else "ru"
    words = [_norm(w) for w in _WORD.findall(t)]
    uz = en = 0
    for w in words:
        if w in _UZ_WORDS:
            uz += 1
        if w in _EN_WORDS:
            en += 1
        if w in _RU_LAT_WORDS:
            return "ru"
        # Uzbek orthography marks: o' / g' and the digraph-heavy endings.
        if re.search(r"[og]'", w):
            uz += 2
        elif w.endswith(("lar", "ing", "mi", "ni", "dan", "ga", "da")) and w not in _EN_WORDS and len(w) > 3 and not w.endswith("ing"):
            uz += 0.5
    if uz == en:
        return default
    return "uz" if uz > en else "en"


def language_directive(user_message: str | None = None, default: str = DEFAULT_LANG) -> str:
    """System-prompt block telling the model which language to answer in."""
    default = default if default in LANGS else DEFAULT_LANG
    detected = detect_language(user_message, default)
    return (
        "LANGUAGE: Supported languages are Uzbek (Latin script), Russian and English. "
        "Reply in the language of the user's LATEST message: Russian -> Russian, English -> English, "
        "Uzbek -> Uzbek (Latin script, never Cyrillic Uzbek unless the user writes it). "
        "If the message language is unclear, use "
        f"{LANG_NAMES[default]}. Keep code, file paths and identifiers unchanged. "
        f"Detected language of the latest message: {LANG_NAMES[detected]}.\n\n"
    )


_T = {
    "empty_msg": {"uz": "(bo'sh xabar)", "ru": "(пустое сообщение)", "en": "(empty message)"},
    "empty_reply": {"uz": "(bo'sh javob)", "ru": "(пустой ответ)", "en": "(empty reply)"},
    "image_only": {"uz": "(rasm yuborildi, matn yo'q)", "ru": "(отправлено изображение, текста нет)", "en": "(image sent, no text)"},
    "thinking": {"uz": "Savol tahlil qilinmoqda...", "ru": "Анализирую вопрос...", "en": "Analyzing the question..."},
    "timeout": {"uz": "(javob vaqt tugashi tufayli qaytmadi)", "ru": "(ответ не получен: время вышло)", "en": "(no reply: timed out)"},
    "agent_timeout": {
        "uz": "Vaqt tugadi ({s}s). Vazifani kichikroq bo'laklarga bo'ling.",
        "ru": "Время вышло ({s}s). Разбейте задачу на части поменьше.",
        "en": "Timed out ({s}s). Split the task into smaller pieces.",
    },
    "cli_missing": {
        "uz": "Claude CLI topilmadi — Sozlamalarda CLAUDE_CLI yo'lini ko'rsating.",
        "ru": "Claude CLI не найден — укажите путь CLAUDE_CLI в настройках.",
        "en": "Claude CLI not found — set the CLAUDE_CLI path in settings.",
    },
    "claude_rc": {
        "uz": "(Claude xato {rc} bilan chiqdi — loglarni tekshiring)",
        "ru": "(Claude завершился с ошибкой {rc} — проверьте логи)",
        "en": "(Claude exited with error {rc} — check the logs)",
    },
    "agent_rc": {
        "uz": "Claude xato qaytardi (rc={rc}).",
        "ru": "Claude вернул ошибку (rc={rc}).",
        "en": "Claude returned an error (rc={rc}).",
    },
    "chat_not_found": {"uz": "Chat '{name}' topilmadi.", "ru": "Чат '{name}' не найден.", "en": "Chat '{name}' not found."},
    "chat_stopped": {"uz": "[{name}] to'xtatildi.", "ru": "[{name}] остановлен.", "en": "[{name}] stopped."},
    "chat_error": {"uz": "[{name}] xato: {err}", "ru": "[{name}] ошибка: {err}", "en": "[{name}] error: {err}"},
    "agent_failed": {"uz": "Bajarilmadi: {err}", "ru": "Не выполнено: {err}", "en": "Failed: {err}"},
    "ask_failed": {"uz": "Javob berilmadi: {err}", "ru": "Ответ не получен: {err}", "en": "No answer: {err}"},
    "ask_failed_dm": {"uz": "Savolga javob berilmadi: {err}", "ru": "На вопрос не получен ответ: {err}", "en": "The question got no answer: {err}"},
    "ask_usage": {
        "uz": "Ishlatish: `/ask <savol>`. Misol: `/ask OrderService nima qiladi?`",
        "ru": "Использование: `/ask <вопрос>`. Пример: `/ask Что делает OrderService?`",
        "en": "Usage: `/ask <question>`. Example: `/ask What does OrderService do?`",
    },
}


def tr(key: str, lang: str = DEFAULT_LANG, **kw) -> str:
    """Localized string; unknown language falls back to default, unknown key to the key."""
    row = _T.get(key)
    if row is None:
        return key
    s = row.get(lang) or row[DEFAULT_LANG]
    return s.format(**kw) if kw else s
