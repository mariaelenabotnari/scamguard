"""Makes texts comparable for searching."""

_DIACRITICS = tuple(zip("ăâîșşțţ", "aaisstt", strict=True))


def fold(text: str) -> str:
    """Ignores case and Romanian diacritics. The length stays the same for these letters."""
    text = text.casefold()
    # Much faster than str.translate, and a search reads thousands of posts.
    for letter, plain in _DIACRITICS:
        text = text.replace(letter, plain)
    return text


def fold_words(text: str) -> str:
    """Also ignores line breaks and extra spaces."""
    return " ".join(fold(text).split())
