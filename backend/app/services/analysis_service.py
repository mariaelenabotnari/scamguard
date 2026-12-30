"""Finds shared messages, labels them, scores the channels and raises alerts."""

import hashlib
import threading
import time
from collections import Counter, defaultdict
from collections.abc import Callable, Sequence
from dataclasses import replace
from itertools import islice
from typing import TYPE_CHECKING

from app.core.logging import get_logger
from app.db.database import DatabaseManager
from app.dtos.group_dto import AnalysisStatusDto
from app.repositories.analysis_repository import (
    AnalysisRepository,
    GroupLabel,
    LabelledGroup,
    SinglePost,
)
from app.repositories.watchlist_repository import SqliteWatchlistRepository
from app.services.narrative_model import BENIGN, INarrativeModel, clean_for_model
from app.services.post_matching import (
    Embedder,
    Post,
    PostGroup,
    build_groups,
    find_matches,
    strip_signatures,
)
from app.services.risk_score import SharedMessage, score_channels
from app.services.text_embedder import ITextEmbedder
from app.services.time_format import display_time, to_epoch

if TYPE_CHECKING:
    import numpy as np

logger = get_logger("analysis")

# Bump when matching, labelling or scoring changes: stored results are then computed again.
ENGINE_VERSION = "6"
UNFINISHED = "unfinished"
ANALYSED_DAYS = 60
SCORED_DAYS = 30
_EMBED_BATCH = 256
# The model guesses on posts of a few words, so shorter ones without a copy are left out.
MIN_SINGLE_LENGTH = 40
_SINGLE_BATCH = 128

StageCallback = Callable[[str], None]


def _hash(text: str) -> str:
    return hashlib.sha256(" ".join(text.split()).encode()).hexdigest()


def alert_severity(group: PostGroup) -> str:
    channels = len({p.channel_id for p in group.posts})
    minutes = (group.posts[-1].posted_at - group.posts[0].posted_at) / 60
    if channels >= 4 or (channels == 3 and minutes <= 30):
        return "high"
    if channels == 3 or minutes <= 30:
        return "medium"
    return "low"


class AnalysisService:
    def __init__(
        self,
        db_manager: DatabaseManager,
        narrative_model: INarrativeModel,
        embedder: ITextEmbedder,
        flag_threshold: float,
    ) -> None:
        self._repo = AnalysisRepository(db_manager)
        self._channels = SqliteWatchlistRepository(db_manager)
        self._model = narrative_model
        self._embedder = embedder
        self._threshold = flag_threshold
        # Text hash -> text of the posts without a copy that the model still has to read.
        self._unread: dict[str, str] = {}

    @property
    def engine(self) -> str:
        """Everything the stored results depend on, besides the posts themselves."""
        return f"{ENGINE_VERSION}/{self._threshold}/{self._model.version or 'no-model'}"

    def is_outdated(self) -> bool:
        last = self._repo.last_run()
        if last is None or last[0] != self.engine:
            return True
        # The app was stopped before every post without a copy was checked.
        return self._model.version is not None and self._repo.has_unchecked_single_posts()

    def run(self, on_stage: StageCallback = lambda _stage: None) -> None:
        now = int(time.time())
        on_stage("Reading posts")
        posts = self._repo.load_posts(now - ANALYSED_DAYS * 86_400)
        by_channel: dict[str, list[Post]] = defaultdict(list)
        for post in posts:
            by_channel[post.channel_id].append(post)
        posts = [
            replace(post, text=text)
            for own in by_channel.values()
            for post, text in zip(own, strip_signatures([p.text for p in own]), strict=True)
        ]

        on_stage("Comparing the wording of posts")
        is_second_pass_needed = len(by_channel) > 1 and self._embedder.is_available()
        # Marked as unfinished, so a restart between the two passes runs the analysis again.
        self._publish(
            posts, None, now, on_stage, UNFINISHED if is_second_pass_needed else self.engine
        )
        if is_second_pass_needed:
            # Slower on the first run, so the results so far are already visible.
            on_stage("Looking for the same story in other words")
            self._publish(posts, self._embed, now, on_stage, self.engine)

    def _publish(
        self,
        posts: list[Post],
        embedder: Embedder | None,
        now: int,
        on_stage: StageCallback,
        engine: str,
    ) -> None:
        followed = self._channels.followed_channel_ids()
        # Messages that only channels of the built-in list posted are never shown to anyone.
        all_groups = build_groups(posts, find_matches(posts, embedder))
        groups = [
            g
            for g in all_groups
            if any(p.channel_id in followed for p in g.posts)
        ]
        on_stage("Checking repeated messages for disinformation")
        labels = self._label(groups)
        labelled = [
            LabelledGroup(group_id, group, label)
            for group_id, group, label in zip(
                self._repo.assign_ids(groups), groups, labels, strict=True
            )
        ]
        channels = self._channels.list_channels({p.channel_id for p in posts})
        scored_from = now - SCORED_DAYS * 86_400
        counts = Counter({c.id: 0 for c in self._channels.list_to_collect()})
        counts.update(
            p.channel_id
            for p in posts
            if p.channel_id in followed and p.posted_at >= scored_from and p.text.strip()
        )
        risks = score_channels(
            dict(counts),
            [_shared(g) for g in labelled if g.group.posts[0].posted_at >= scored_from],
            {c.id: c.handle for c in channels},
        )
        flagged = [g for g in labelled if g.label.is_flagged]
        self._repo.save(labelled, risks, {g.id: alert_severity(g.group) for g in flagged})
        if engine != UNFINISHED:  # Until then a copy in other words may still turn up.
            repeated = {p.id for g in all_groups for p in g.posts}
            self._save_single_posts([p for p in posts if p.id not in repeated], followed)
        self._repo.record_run(engine, len(posts), len(labelled), len(flagged))

    def _save_single_posts(self, posts: list[Post], followed: set[str]) -> None:
        """Labels from earlier runs are used at once; the rest waits for `check_single_posts`."""
        long_enough = [p for p in posts if len(clean_for_model(p.text)) >= MIN_SINGLE_LENGTH]
        hashes = [_hash(p.text) for p in long_enough]
        version = self._model.version
        known = self._repo.cached_labels(version, hashes) if version else {}
        labels = {h: self._combine({h: row}) for h, row in known.items()}
        self._repo.save_single_posts(
            [
                SinglePost(post, h, labels.get(h, GroupLabel()))
                for post, h in zip(long_enough, hashes, strict=True)
            ]
        )
        # The channels people follow come first, and the newest posts before older ones.
        order = sorted(
            zip(long_enough, hashes, strict=True),
            key=lambda item: (item[0].channel_id not in followed, -item[0].posted_at),
        )
        self._unread = {h: post.text for post, h in order if h not in labels}

    def check_single_posts(self) -> bool:
        """Labels the next posts without a copy. False when there is nothing left to do."""
        version = self._model.version
        part = dict(islice(self._unread.items(), _SINGLE_BATCH))
        if version is None or not part:
            return False
        try:
            rows = self._model.probabilities(list(part.values()))
        except Exception:
            logger.exception("The narrative model could not be used")
            return False
        new = dict(zip(part, rows, strict=True))
        self._repo.store_labels(version, new)
        self._repo.label_single_posts({h: self._combine({h: row}) for h, row in new.items()})
        for text_hash in part:
            del self._unread[text_hash]
        return bool(self._unread)

    def _label(self, groups: Sequence[PostGroup]) -> list[GroupLabel]:
        version = self._model.version
        if version is None or not groups:
            return [GroupLabel() for _ in groups]
        texts_of: list[dict[str, str]] = []  # post id -> hash of its text, per group
        text_by_hash: dict[str, str] = {}
        for group in groups:
            texts = {p.id: p.text for p in group.posts if clean_for_model(p.text)}
            texts_of.append({post_id: _hash(text) for post_id, text in texts.items()})
            text_by_hash.update((_hash(text), text) for text in texts.values())
        known = self._repo.cached_labels(version, text_by_hash)
        missing = [h for h in text_by_hash if h not in known]
        if missing:
            try:
                fresh = self._model.probabilities([text_by_hash[h] for h in missing])
            except Exception:
                logger.exception("The narrative model could not be used")
                return [GroupLabel() for _ in groups]
            new = dict(zip(missing, fresh, strict=True))
            self._repo.store_labels(version, new)
            known.update(new)
        return [
            self._combine({post_id: known[h] for post_id, h in hashes.items()})
            for hashes in texts_of
        ]

    def _combine(self, label_of: dict[str, dict[str, float]]) -> GroupLabel:
        """The label of the message is the average over its different wordings."""
        rows = list({id(row): row for row in label_of.values()}.values())
        if not rows:  # only links or emoji: nothing that could be a narrative
            return GroupLabel(is_flagged=False)
        mean = {name: sum(r[name] for r in rows) / len(rows) for name in rows[0]}
        score = 1 - mean.pop(BENIGN)
        if score < self._threshold:
            return GroupLabel(is_flagged=False, score=round(score, 4))
        return GroupLabel(
            is_flagged=True,
            score=round(score, 4),
            narrative=max(mean, key=mean.__getitem__),
            flagged_posts=frozenset(
                post_id
                for post_id, row in label_of.items()
                if 1 - row[BENIGN] >= self._threshold
            ),
        )

    def _embed(self, texts: Sequence[str]) -> "np.ndarray":
        import numpy as np

        hashes = [_hash(t) for t in texts]
        name = self._embedder.name
        known = self._repo.cached_vectors(name, hashes)
        missing = {h: t for h, t in zip(hashes, texts, strict=True) if h not in known}
        items = list(missing.items())
        for start in range(0, len(items), _EMBED_BATCH):
            part = items[start : start + _EMBED_BATCH]
            vectors = self._embedder.embed([text for _, text in part])
            new = {h: v.astype(np.float32).tobytes() for (h, _), v in zip(part, vectors, strict=True)}
            self._repo.store_vectors(name, new)
            known.update(new)
        return np.stack([np.frombuffer(known[h], dtype=np.float32) for h in hashes])


def _shared(item: LabelledGroup) -> SharedMessage:
    first: dict[str, int] = {}
    for post in item.group.posts:
        first.setdefault(post.channel_id, post.posted_at)
    return SharedMessage(
        first_post_at=first,
        posts_by_channel=dict(Counter(p.channel_id for p in item.group.posts)),
        flagged_channels=(
            None
            if item.label.is_flagged is None
            else frozenset(
                p.channel_id for p in item.group.posts if p.id in item.label.flagged_posts
            )
        ),
        narrative=item.label.narrative,
    )


class AnalysisRunner:
    """Runs one analysis at a time in the background.

    A request during a run starts one more run afterwards, so new posts are never missed.
    Posts without a copy are checked last, in small parts, and a new request goes before them.
    """

    def __init__(
        self,
        build_service: Callable[[], AnalysisService],
        narrative_model: INarrativeModel,
        background: bool = True,
    ) -> None:
        self._build_service = build_service
        self._model = narrative_model
        self._background = background
        self._lock = threading.Lock()
        self._running = False
        self._again = False
        self._failed = False
        self._only_single_posts_left = False
        self._stage: str | None = None

    def request(self) -> None:
        with self._lock:
            if self._running:
                self._again = True
                return
            self._running = True
        if self._background:
            threading.Thread(target=self._work, name="analysis", daemon=True).start()
        else:
            self._work()

    def _work(self) -> None:
        while True:
            try:
                service = self._build_service()
                service.run(self._set_stage)
                self._failed = False
                self._only_single_posts_left = True
                while not self._again and service.check_single_posts():
                    pass
            except Exception:
                logger.exception("The analysis failed")
                self._failed = True
            with self._lock:
                self._stage = None
                self._only_single_posts_left = False
                if not self._again:
                    self._running = False
                    return
                self._again = False

    def _set_stage(self, stage: str) -> None:
        self._stage = stage

    @property
    def is_running(self) -> bool:
        return self._running

    def status(self, repo: AnalysisRepository) -> AnalysisStatusDto:
        last = repo.last_run()
        # Repeated messages are ready before the single posts, which can take much longer.
        is_ready = self._only_single_posts_left and not self._again
        return AnalysisStatusDto(
            state="running" if self._running and not is_ready else "idle",
            stage=None if is_ready else self._stage,
            last_finished_at=display_time(to_epoch(last[1])) if last else None,
            failed=self._failed,
            narrative_model_installed=self._model.version is not None,
        )
