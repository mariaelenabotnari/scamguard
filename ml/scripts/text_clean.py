"""Cleans Telegram-style text so training and inference see the same thing (stdlib only)."""

import re

_URL = re.compile(r"https?://\S+|www\.\S+|t\.me/\S+")
_HANDLE = re.compile(r"@\w+")
_BOILER = re.compile(r"(Detalii aici|Подробнее здесь|Mlive|WTF\?!|Друзья, новый выпуск|Prieteni, noua ediție)[^\n]*", re.I)
_EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿️‍⬀-⯿←-⇿]+")
_SEP = re.compile(r"\s*\*{3,}\s*")


def clean_telegram_text(text: str, first_language_only: bool = True) -> str:
    """Strips URLs, @handles, emoji, channel boilerplate; keeps the first of RO/RU duplicate halves (split at ***)."""
    if first_language_only:
        text = _SEP.split(text)[0]
    text = _URL.sub(" ", text)
    text = _HANDLE.sub(" ", text)
    text = _BOILER.sub(" ", text)
    text = _EMOJI.sub(" ", text)
    return re.sub(r"\s+", " ", text).strip()
