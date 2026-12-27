"""Finds the same message posted by several channels, and groups the copies.

Four kinds of match, strongest first:

* forward  - Telegram itself says both posts come from the same original post
* exact    - the same words, ignoring links, emoji, case, punctuation and channel signatures
* near     - most of the wording is shared (a comment added, a sentence cut, words swapped)
* reworded - different wording or language but the same content, judged by a language model

Copies are searched through an index of three-word sequences, so only posts that share wording
are ever compared and the cost stays close to linear in the number of posts.
"""

import re
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    import numpy as np

MatchKind = Literal["forward", "exact", "near", "reworded"]
# Text -> unit-length vectors, one row per text.
Embedder = Callable[[Sequence[str]], "np.ndarray"]

COPY_WINDOW_SECONDS = 72 * 3600
REWORDED_WINDOW_SECONDS = 24 * 3600

MIN_WORDS = 5
MIN_LETTERS = 25
SHINGLE_WORDS = 3
# A word sequence found in this many posts is a stock phrase and says nothing about copying.
MAX_POSTS_PER_SHINGLE = 250

NEAR_JACCARD = 0.45
NEAR_CONTAINMENT = 0.70
NEAR_MIN_LENGTH_RATIO = 0.30

REWORDED_MIN_WORDS = 8
# For the model in text_embedder.py; another model needs another value. On 270 pairs of
# real posts (judged by an AI assistant), 98% above it are the same story; it finds about 6 in 10.
REWORDED_COSINE = 0.83
# Average similarity that every pair of posts in a group has to keep.
GROUP_MIN_AVERAGE = 0.55

_LINK_OR_HANDLE = re.compile(r"(?:https?://|www\.|t\.me/)\S+|@\w+", re.IGNORECASE)
_WORD = re.compile(r"[^\W_]+(?:[.,]\d+)*", re.UNICODE)
_FOLD = str.maketrans("ăâîşșţțё", "aaissttе")
_NEGATIONS = frozenset({"nu", "n", "nici", "fara", "niciun", "nicio", "не", "нет", "ни", "без"})


@dataclass(frozen=True)
class Post:
    id: str
    channel_id: str
    posted_at: int  # epoch seconds
    text: str
    # Same value for the original post and everything forwarded from it.
    origin: str | None = None


@dataclass(frozen=True)
class Match:
    first: str
    second: str
    kind: MatchKind
    score: float


@dataclass(frozen=True)
class PostGroup:
    """Posts with the same content, oldest first, from at least two channels."""

    posts: tuple[Post, ...]
    kind: MatchKind
    average_similarity: float
    # Each post's similarity to the first one.
    similarity_to_first: dict[str, float] = field(default_factory=dict)
    kind_to_first: dict[str, MatchKind] = field(default_factory=dict)


def words_of(text: str) -> list[str]:
    """Lower-case words without links, handles, punctuation, emoji or Romanian diacritics."""
    return _WORD.findall(_LINK_OR_HANDLE.sub(" ", text).lower().translate(_FOLD))


def strip_signatures(texts: Sequence[str]) -> list[str]:
    """Removes the lines one channel repeats under many posts ("Subscribe...", contacts)."""
    lines = [[line.strip() for line in text.splitlines() if line.strip()] for text in texts]
    seen_in = Counter(line for post_lines in lines for line in set(post_lines))
    limit = max(4, round(len(texts) * 0.1))
    cleaned = []
    for original, post_lines in zip(texts, lines, strict=True):
        kept = [line for line in post_lines if seen_in[line] < limit]
        # A post that is nothing but repeated lines is a repeated post, not a signature.
        cleaned.append("\n".join(kept) if kept else original)
    return cleaned


class _Prepared:
    __slots__ = ("post", "words", "shingles", "numbers", "negations")

    def __init__(self, post: Post) -> None:
        self.post = post
        self.words = words_of(post.text)
        n = SHINGLE_WORDS
        self.shingles = {
            hash(tuple(self.words[i : i + n])) for i in range(max(0, len(self.words) - n + 1))
        }
        self.numbers = {w for w in self.words if w[0].isdigit()}
        self.negations = sum(w in _NEGATIONS for w in self.words)

    @property
    def is_comparable(self) -> bool:
        return len(self.words) >= MIN_WORDS and sum(map(len, self.words)) >= MIN_LETTERS


def _numbers_conflict(a: _Prepared, b: _Prepared) -> bool:
    """Both state numbers the other doesn't: a different claim, or a template such as rates."""
    return bool(a.numbers - b.numbers) and bool(b.numbers - a.numbers)


def _meaning_flipped(a: list[str], b: list[str]) -> bool:
    """A "not" was added or removed inside otherwise unchanged wording.

    A longer passage that happens to contain "not" is an added sentence, which is fine.
    """
    for tag, a1, a2, b1, b2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag != "equal" and max(a2 - a1, b2 - b1) <= 3:
            before = sum(w in _NEGATIONS for w in a[a1:a2])
            if before != sum(w in _NEGATIONS for w in b[b1:b2]):
                return True
    return False


def _says_the_opposite(a: _Prepared, b: _Prepared) -> bool:
    return a.negations != b.negations and _meaning_flipped(a.words, b.words)


def _wording_similarity(a: _Prepared, b: _Prepared, shared: int) -> float | None:
    """How much wording two posts share, or None when it is too little to be a copy."""
    small, large = sorted((len(a.shingles), len(b.shingles)))
    if not small:
        return None
    jaccard = shared / (small + large - shared)
    containment = shared / small
    is_near = jaccard >= NEAR_JACCARD or (
        containment >= NEAR_CONTAINMENT and small / large >= NEAR_MIN_LENGTH_RATIO
    )
    return max(jaccard, containment) if is_near else None


def _wording_match(a: _Prepared, b: _Prepared, shared: int) -> Match | None:
    if a.words == b.words:
        return Match(a.post.id, b.post.id, "exact", 1.0)
    similarity = _wording_similarity(a, b, shared)
    if similarity is None or _numbers_conflict(a, b) or _says_the_opposite(a, b):
        return None
    return Match(a.post.id, b.post.id, "near", round(min(0.99, similarity), 4))


def _pair(a: str, b: str) -> tuple[str, str]:
    return (a, b) if a < b else (b, a)


def find_matches(posts: Iterable[Post], embedder: Embedder | None = None) -> list[Match]:
    """All matching pairs of posts from different channels within the time windows."""
    prepared = sorted((_Prepared(p) for p in posts), key=lambda p: (p.post.posted_at, p.post.id))
    found: dict[tuple[str, str], Match] = {}

    by_origin: dict[str, list[_Prepared]] = defaultdict(list)
    for item in prepared:
        if item.post.origin:
            by_origin[item.post.origin].append(item)
    for copies in by_origin.values():
        for i, a in enumerate(copies):
            for b in copies[i + 1 :]:
                if b.post.posted_at - a.post.posted_at > COPY_WINDOW_SECONDS:
                    break
                if a.post.channel_id != b.post.channel_id:
                    found[_pair(a.post.id, b.post.id)] = Match(
                        a.post.id, b.post.id, "forward", 1.0
                    )

    comparable = [p for p in prepared if p.is_comparable]
    index: dict[int, list[int]] = defaultdict(list)
    for position, item in enumerate(comparable):
        shared: Counter[int] = Counter()
        for shingle in item.shingles:
            holders = index[shingle]
            if len(holders) <= MAX_POSTS_PER_SHINGLE:
                shared.update(holders)
            holders.append(position)
        for other_position, count in shared.items():
            other = comparable[other_position]
            key = _pair(other.post.id, item.post.id)
            if (
                other.post.channel_id == item.post.channel_id
                or item.post.posted_at - other.post.posted_at > COPY_WINDOW_SECONDS
                or key in found
            ):
                continue
            match = _wording_match(other, item, count)
            if match:
                found[key] = match

    if embedder is not None:
        for match in _reworded_matches(comparable, embedder):
            found.setdefault(_pair(match.first, match.second), match)
    return list(found.values())


def _reworded_matches(items: list[_Prepared], embedder: Embedder) -> list[Match]:
    import numpy as np

    items = [p for p in items if len(p.words) >= REWORDED_MIN_WORDS]
    if len(items) < 2:
        return []
    vectors = embedder([p.post.text for p in items])
    times = np.array([p.post.posted_at for p in items])
    matches: list[Match] = []
    for i in range(len(items) - 1):
        end = int(np.searchsorted(times, times[i] + REWORDED_WINDOW_SECONDS, side="right"))
        if end <= i + 1:
            continue
        cosines = vectors[i + 1 : end] @ vectors[i]
        for offset in np.nonzero(cosines >= REWORDED_COSINE)[0]:
            a, b = items[i], items[i + 1 + int(offset)]
            if a.post.channel_id == b.post.channel_id or _numbers_conflict(a, b):
                continue
            # Language models see "will" and "will not" as nearly the same sentence.
            if _wording_similarity(
                a, b, len(a.shingles & b.shingles)
            ) is not None and _says_the_opposite(a, b):
                continue
            matches.append(
                Match(a.post.id, b.post.id, "reworded", round(min(0.99, float(cosines[offset])), 4))
            )
    return matches


def build_groups(posts: Iterable[Post], matches: Sequence[Match]) -> list[PostGroup]:
    """Joins matching posts, strongest matches first.

    Two groups are only joined when their posts resemble each other on average. That stops the
    chain A~B, B~C, C~D from putting the unrelated posts A and D in one group.
    """
    by_id = {p.id: p for p in posts}
    match_of = {_pair(m.first, m.second): m for m in matches}
    group_of: dict[str, set[str]] = {}
    for match in matches:
        for post_id in (match.first, match.second):
            group_of.setdefault(post_id, {post_id})

    for match in sorted(matches, key=lambda m: (-m.score, m.first, m.second)):
        a, b = group_of[match.first], group_of[match.second]
        if a is b:
            continue
        scores = [
            match_of[key].score if (key := _pair(x, y)) in match_of else 0.0
            for x in a
            for y in b
            # The same channel repeating itself is never compared, so it can't count against.
            if by_id[x].channel_id != by_id[y].channel_id
        ]
        times = [by_id[x].posted_at for x in a | b]
        if (
            sum(scores) / len(scores) < GROUP_MIN_AVERAGE
            or max(times) - min(times) > COPY_WINDOW_SECONDS
        ):
            continue
        a |= b
        for post_id in b:
            group_of[post_id] = a

    groups = []
    for members in {id(g): g for g in group_of.values()}.values():
        ordered = tuple(sorted((by_id[m] for m in members), key=lambda p: (p.posted_at, p.id)))
        if len({p.channel_id for p in ordered}) >= 2:
            groups.append(_describe(ordered, match_of))
    return sorted(groups, key=lambda g: (-g.posts[0].posted_at, g.posts[0].id))


def _describe(posts: tuple[Post, ...], match_of: dict[tuple[str, str], Match]) -> PostGroup:
    ids = [p.id for p in posts]
    inside = [
        match_of[key]
        for i, a in enumerate(ids)
        for b in ids[i + 1 :]
        if (key := _pair(a, b)) in match_of
    ]
    to_first: dict[str, float] = {ids[0]: 1.0}
    kind_to_first: dict[str, MatchKind] = {}
    for post_id in ids[1:]:
        direct = match_of.get(_pair(ids[0], post_id))
        # Not matched with the first post directly: show its closest match in the group.
        best = direct or max(
            (m for m in inside if post_id in (m.first, m.second)), key=lambda m: m.score
        )
        to_first[post_id], kind_to_first[post_id] = best.score, best.kind
    kinds = Counter(m.kind for m in inside)
    return PostGroup(
        posts=posts,
        kind=max(kinds, key=lambda k: (kinds[k], k)),
        average_similarity=round(sum(m.score for m in inside) / len(inside), 4),
        similarity_to_first=to_first,
        kind_to_first=kind_to_first,
    )
