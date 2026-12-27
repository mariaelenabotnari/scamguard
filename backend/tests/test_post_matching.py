"""Which posts count as the same message, and how they are grouped."""

import numpy as np
import pytest

from app.services.post_matching import (
    COPY_WINDOW_SECONDS,
    Post,
    build_groups,
    find_matches,
    strip_signatures,
)

STATEMENT = (
    "Guvernul a decis astăzi să majoreze tarifele la gaze naturale pentru toți consumatorii casnici"
)


def _kind(a: str, b: str, *, seconds: int = 60) -> str | None:
    matches = find_matches([Post("a", "one", 0, a), Post("b", "two", seconds, b)])
    return matches[0].kind if matches else None


def test_same_words_match_whatever_the_decoration() -> None:
    decorated = f"‼️ {STATEMENT.upper().replace('Ț', 'Ţ')}!!! 👉 https://t.me/some_channel @other"
    assert _kind(STATEMENT, decorated) == "exact"


@pytest.mark.parametrize(
    "copy",
    [
        f"{STATEMENT}. Prețurile noi intră în vigoare luni.",
        STATEMENT.replace("a decis astăzi", "a hotărât azi"),
    ],
)
def test_edited_copies_match_as_near(copy: str) -> None:
    assert _kind(STATEMENT, copy) == "near"


@pytest.mark.parametrize(
    ("a", "b"),
    [
        (STATEMENT, STATEMENT.replace("să majoreze", "să nu majoreze")),
        ("Молдова будет вступать в НАТО в ближайшие годы, заявил министр обороны страны",
         "Молдова не будет вступать в НАТО в ближайшие годы, заявил министр обороны страны"),
        (f"{STATEMENT} cu 15%", f"{STATEMENT} cu 40%"),
        (STATEMENT, "Vremea de mâine: ploi slabe în nordul țării și temperaturi de zece grade"),
        ("Bună dimineața", "Bună dimineața"),
    ],
    ids=["negated", "negated-ru", "other-number", "unrelated", "too-short"],
)
def test_different_claims_do_not_match(a: str, b: str) -> None:
    assert _kind(a, b) is None


def test_an_added_sentence_with_a_negation_is_still_a_copy() -> None:
    longer = f"{STATEMENT}. Opoziția spune că nu a fost consultată înainte de această decizie."
    assert _kind(STATEMENT, longer) == "near"


def test_copies_must_be_close_in_time_and_from_different_channels() -> None:
    assert _kind(STATEMENT, STATEMENT, seconds=COPY_WINDOW_SECONDS + 1) is None
    assert find_matches([Post("a", "one", 0, STATEMENT), Post("b", "one", 60, STATEMENT)]) == []


def test_forwards_of_one_post_match_even_without_text() -> None:
    posts = [Post("a", "one", 0, "", origin="77:1000"), Post("b", "two", 9, "", origin="77:1000")]
    assert [m.kind for m in find_matches(posts)] == ["forward"]


def test_reworded_posts_need_the_meaning_model() -> None:
    posts = [
        Post("a", "one", 0, STATEMENT),
        Post("b", "two", 60, "Правительство сегодня приняло решение повысить тарифы на газ для населения"),
        Post("c", "three", 90, "Vremea de mâine: ploi slabe în nordul țării și temperaturi de zece grade"),
    ]
    vectors = np.array([[1, 0], [0.95, 0.3122], [0, 1]], dtype=np.float32)
    assert find_matches(posts) == []
    found = find_matches(posts, lambda texts: vectors)
    assert [(m.first, m.second, m.kind) for m in found] == [("a", "b", "reworded")]


def test_the_meaning_model_cannot_join_opposite_statements() -> None:
    claim = "Guvernul va semna acordul privind livrarea gazelor până la sfârșitul acestei luni"
    posts = [
        Post("a", "one", 0, claim),
        Post("b", "two", 60, claim.replace("va semna", "nu va semna")),
    ]
    # These models give nearly the same vector to both.
    same = np.array([[1, 0], [1, 0]], dtype=np.float32)
    assert find_matches(posts, lambda texts: same) == []


def test_group_is_ordered_and_compared_with_the_first_post() -> None:
    posts = [
        Post("late", "three", 600, f"{STATEMENT}. Prețurile noi intră în vigoare luni."),
        Post("first", "one", 0, STATEMENT),
        Post("same", "two", 300, STATEMENT),
        Post("other", "two", 310, "Un text complet diferit despre campionatul de fotbal din acest an"),
    ]
    (group,) = build_groups(posts, find_matches(posts))
    assert [p.id for p in group.posts] == ["first", "same", "late"]
    assert group.kind_to_first == {"same": "exact", "late": "near"}
    assert group.similarity_to_first["same"] == 1.0


def test_a_chain_of_resemblances_does_not_join_unrelated_posts() -> None:
    a = "unu doi trei patru cinci sase sapte opt noua zece unsprezece doisprezece"
    d = "mere pere prune struguri cirese visine gutui nuci alune migdale fistic castane"
    both = f"{a} {d}"
    posts = [Post("a", "one", 0, a), Post("m", "two", 5, both), Post("d", "three", 9, d)]
    groups = build_groups(posts, find_matches(posts))
    assert all({p.id for p in g.posts} != {"a", "m", "d"} for g in groups)


def test_lines_a_channel_repeats_are_ignored() -> None:
    footer = "Abonează-te la canalul nostru și află primul toate știrile din țară"
    texts = [f"Știrea numărul {i} despre un subiect separat\n{footer}" for i in range(6)]
    assert all(footer not in t for t in strip_signatures(texts))
    assert strip_signatures([footer] * 6) == [footer] * 6
