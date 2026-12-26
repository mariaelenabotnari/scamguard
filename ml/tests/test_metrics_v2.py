"""Tests for the stricter v2 metrics and builder helpers."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_v2_dataset import split_of  # noqa: E402
from metrics_v2 import expected_calibration_error, report  # noqa: E402


def test_split_is_deterministic_and_group_safe() -> None:
    assert split_of("grp-a") == split_of("grp-a")
    assert {split_of(f"g{i}") for i in range(200)} == {"train", "val", "test"}


def test_report_flags_confounded_split() -> None:
    en = "The government of the country is not able to pay for the war and it has failed"
    ro = "Guvernul a anunțat că a fost aprobat un buget pentru anul care vine și este în vigoare"
    r = report([2, 10, 2, 10], [2, 10, 2, 10], [en, ro, en, ro], [True, False, True, False], "t")
    assert r["is_english_rule_balanced_acc"] == 1.0
    assert r["split_is_trustworthy"] is False
    assert r["macro_f1_present"] == 1.0


def test_report_only_scores_present_classes() -> None:
    r = report([1, 1, 10], [1, 10, 10], ["a b c d", "e f g h", "i j k l"], [True, True, False], "t")
    assert set(r["per_class"]) == {"1", "10"}


def test_ece_perfectly_calibrated_certain_predictions_is_zero() -> None:
    probs = np.array([[1.0, 0.0], [0.0, 1.0]])
    assert expected_calibration_error(probs, np.array([0, 1])) == 0.0
