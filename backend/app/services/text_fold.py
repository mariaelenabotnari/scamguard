"""Makes texts comparable for searching."""

_DIACRITICS = str.maketrans("ăâîșşțţ", "aaisstt")


def fold(text: str) -> str:
    """Ignores case and Romanian diacritics."""
    return text.casefold().translate(_DIACRITICS)


def fold_words(text: str) -> str:
    """Also ignores line breaks and extra spaces."""
    return " ".join(fold(text).split())
