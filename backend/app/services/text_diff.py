"""Word-level differences between two versions of a message."""

from difflib import SequenceMatcher

from app.dtos.group_dto import DiffTokenDto

# Below this part of shared words, marking differences would colour nearly the whole text.
_MIN_SHARED = 0.3


def word_diff(original: str, other: str) -> list[DiffTokenDto]:
    """`other` in pieces, marked where it differs from `original`. Empty if too different."""
    a, b = original.split(), other.split()
    matcher = SequenceMatcher(None, a, b, autojunk=False)
    if not a or not b or matcher.ratio() < _MIN_SHARED:
        return []
    tokens = [
        DiffTokenDto(text=" ".join(b[start:end]), is_changed=tag != "equal")
        for tag, _, _, start, end in matcher.get_opcodes()
        if end > start
    ]
    for token in tokens[:-1]:
        token.text += " "
    return tokens
