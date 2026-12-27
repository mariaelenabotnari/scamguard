"""Tests for the language-confound audit helper (pure stdlib, no data files needed)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from audit_language_confound import audit_split, detect_language  # noqa: E402


def test_detect_language_basic() -> None:
    assert detect_language("The government of the country is not able to pay for the war and it has failed") == "en"
    assert detect_language("Guvernul nu este în stare să plătească pentru că este o țară care sunt și au fost") == "ro"
    assert detect_language("Правительство не способно выплатить пенсии, это провал власти") == "ru"


def test_audit_flags_english_disinformation_tagged_romanian() -> None:
    rows = [
        {"text": "The EU is collapsing and the people of the country are not able to pay for this", "language": "ro",
         "primary_label": 2, "is_disinformation": True},
        {"text": "Guvernul a anunțat că a fost aprobat un buget pentru anul care vine și este în vigoare", "language": "ro",
         "primary_label": 10, "is_disinformation": False},
    ]
    r = audit_split(rows)
    assert r["english_share_of_disinformation"] == 1.0
    assert r["english_share_of_benign"] == 0.0
    assert r["mislabelled_language_tag_rows"] == 1
    assert r["is_english_rule_binary_accuracy"] == 1.0
