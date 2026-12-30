"""Posts reserved for comparing models must not reach the training files through reposts."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import labels_io as L  # noqa: E402
from build_collected_dataset import CopyFinder  # noqa: E402

RESERVED = "The city hall announced that the bridge over the river will be closed for repairs from Monday until the end of March"


def test_exact_and_lightly_edited_copies_are_found() -> None:
    finder = CopyFinder([RESERVED])
    assert finder.is_copy(RESERVED)
    assert finder.is_copy("Breaking! " + RESERVED + ". Subscribe to our channel")


def test_other_posts_on_the_same_topic_are_kept() -> None:
    finder = CopyFinder([RESERVED])
    assert not finder.is_copy("The bridge over the river was reopened today after four months of repairs, the ministry said on Friday")


def test_nothing_is_removed_without_reserved_posts() -> None:
    assert not CopyFinder([]).is_copy(RESERVED)


def test_reserved_and_outside_channel_lists_do_not_overlap() -> None:
    groups = [L.HELDOUT_CHANNELS, L.TEST_WEEK_CHANNELS, L.MODEL_CHOICE_CHANNELS, L.OUTSIDE_CHANNELS]
    names = [name for group in groups for name in group]
    assert len(names) == len(set(names))
    assert all(name == name.lower() for name in names)
