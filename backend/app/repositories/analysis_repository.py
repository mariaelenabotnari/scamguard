"""Everything the analysis reads and writes: posts, groups, model results, risk and alerts."""

import json
import sqlite3
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from app.db.database import DatabaseManager
from app.dtos.watchlist_dto import ChannelRiskDto
from app.services.period import ALL_TIME, Period
from app.services.post_matching import Post, PostGroup
from app.services.time_format import to_epoch

# SQLite accepts a limited number of `?` in one statement.
_BATCH = 500


@dataclass(frozen=True)
class GroupLabel:
    """`is_flagged` None: not checked, because no narrative model is installed."""

    is_flagged: bool | None = None
    score: float | None = None
    narrative: str | None = None
    # Ids of the posts whose own wording matches a narrative.
    flagged_posts: frozenset[str] = frozenset()


@dataclass(frozen=True)
class LabelledGroup:
    id: str
    group: PostGroup
    label: GroupLabel


class AnalysisRepository:
    def __init__(self, db_manager: DatabaseManager) -> None:
        self._db = db_manager

    @property
    def _conn(self) -> sqlite3.Connection:
        return self._db.connection

    def load_posts(self, since_epoch: int) -> list[Post]:
        """Posts of followed channels and of the built-in list, oldest first."""
        rows = self._conn.execute(
            """
            SELECT m.id, m.channel_id, m.posted_at, m.telegram_message_id,
                   m.forward_source_channel_id, m.forward_source_date, w.telegram_channel_id,
                   COALESCE(t.raw_text, n.normalised_text) AS text
            FROM messages m
            JOIN watchlist_channels w ON w.id = m.channel_id
            JOIN message_norm n ON n.message_id = m.id
            LEFT JOIN message_texts t ON t.message_id = m.id
            WHERE m.posted_at >= ?
              AND (w.in_directory = 1
                   OR EXISTS (SELECT 1 FROM user_channels u WHERE u.channel_id = m.channel_id))
            ORDER BY m.posted_at, m.id
            """,
            (datetime.fromtimestamp(since_epoch, UTC).strftime("%Y-%m-%dT%H:%M:%S"),),
        ).fetchall()
        posts = []
        for row in rows:
            posted_at = to_epoch(str(row["posted_at"]))
            source, date = row["forward_source_channel_id"], row["forward_source_date"]
            if source and date:
                origin = f"{source}:{to_epoch(str(date))}"
            elif row["telegram_channel_id"]:
                origin = f"{row['telegram_channel_id']}:{posted_at}"
            else:
                origin = None
            posts.append(
                Post(str(row["id"]), str(row["channel_id"]), posted_at, str(row["text"]), origin)
            )
        return posts

    def assign_ids(self, groups: Sequence[PostGroup]) -> list[str]:
        """Keeps the id of a group that grew or shrank, so links and dismissed alerts stay valid."""
        old_id = {
            str(r["message_id"]): str(r["group_id"])
            for r in self._conn.execute("SELECT message_id, group_id FROM post_group_posts")
        }
        overlaps = [
            (count, group_id, position)
            for position, group in enumerate(groups)
            for group_id, count in Counter(
                old_id[p.id] for p in group.posts if p.id in old_id
            ).items()
        ]
        ids: dict[int, str] = {}
        taken: set[str] = set()
        for _, group_id, position in sorted(overlaps, key=lambda o: (-o[0], o[1], o[2])):
            if position not in ids and group_id not in taken:
                ids[position] = group_id
                taken.add(group_id)
        for position, group in enumerate(groups):
            if position not in ids:
                new_id = f"grp-{group.posts[0].id.removeprefix('msg-')}"
                while new_id in taken:
                    new_id += "-b"
                ids[position] = new_id
                taken.add(new_id)
        return [ids[i] for i in range(len(groups))]

    def save(
        self,
        groups: Sequence[LabelledGroup],
        risks: dict[str, ChannelRiskDto],
        alerts: dict[str, str],
    ) -> None:
        """Replaces the previous results in one transaction. `alerts`: group id -> severity."""
        now = datetime.now(UTC)
        with self._conn as conn:
            conn.execute("DELETE FROM post_group_posts")
            conn.execute("DELETE FROM post_groups")
            conn.executemany(
                "INSERT INTO post_groups VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (
                        g.id,
                        g.group.kind,
                        g.group.average_similarity,
                        len({p.channel_id for p in g.group.posts}),
                        len(g.group.posts),
                        g.group.posts[0].posted_at,
                        g.group.posts[-1].posted_at,
                        g.label.is_flagged,
                        g.label.score,
                        g.label.narrative,
                    )
                    for g in groups
                ],
            )
            conn.executemany(
                "INSERT INTO post_group_posts VALUES (?, ?, ?, ?, ?, ?)",
                [
                    (
                        g.id,
                        p.id,
                        p.channel_id,
                        p.posted_at,
                        g.group.similarity_to_first[p.id],
                        g.group.kind_to_first.get(p.id),
                    )
                    for g in groups
                    for p in g.group.posts
                ],
            )
            conn.executemany(
                "INSERT OR REPLACE INTO channel_risk VALUES (?, ?, ?, ?)",
                [
                    (channel_id, now.strftime("%Y-%m-%d"), risk.score, risk.model_dump_json())
                    for channel_id, risk in risks.items()
                ],
            )
            created = {
                str(r["id"]): str(r["created_at"])
                for r in conn.execute("SELECT id, created_at FROM alerts")
            }
            conn.execute("DELETE FROM alerts")
            conn.executemany(
                "INSERT INTO alerts VALUES (?, ?, ?, ?)",
                [
                    (alert_id, group_id, severity, created.get(alert_id, now.isoformat()))
                    for group_id, severity in alerts.items()
                    for alert_id in (f"alert-{group_id}",)
                ],
            )

    def record_run(self, engine: str, posts: int, groups: int, flagged: int) -> None:
        with self._conn as conn:
            conn.execute(
                """
                INSERT INTO analysis_runs
                    (engine, finished_at, posts_count, groups_count, flagged_count)
                VALUES (?, ?, ?, ?, ?)
                """,
                (engine, datetime.now(UTC).isoformat(), posts, groups, flagged),
            )

    def last_run(self) -> tuple[str, str] | None:
        """(engine, finished at) of the latest finished analysis."""
        row = self._conn.execute(
            "SELECT engine, finished_at FROM analysis_runs ORDER BY id DESC LIMIT 1"
        ).fetchone()
        return (str(row["engine"]), str(row["finished_at"])) if row else None

    def cached_labels(self, model: str, hashes: Iterable[str]) -> dict[str, dict[str, float]]:
        return {
            h: json.loads(value)
            for h, value in self._cached("text_labels", "probabilities", model, hashes)
        }

    def store_labels(self, model: str, labels: dict[str, dict[str, float]]) -> None:
        with self._conn as conn:
            conn.executemany(
                "INSERT OR REPLACE INTO text_labels VALUES (?, ?, ?)",
                [(h, model, json.dumps(p)) for h, p in labels.items()],
            )

    def cached_vectors(self, model: str, hashes: Iterable[str]) -> dict[str, bytes]:
        return dict(self._cached("text_embeddings", "vector", model, hashes))

    def store_vectors(self, model: str, vectors: dict[str, bytes]) -> None:
        with self._conn as conn:
            conn.executemany(
                "INSERT OR REPLACE INTO text_embeddings VALUES (?, ?, ?)",
                [(h, model, v) for h, v in vectors.items()],
            )

    def _cached(self, table: str, column: str, model: str, hashes: Iterable[str]) -> list[tuple]:  # type: ignore[type-arg]
        wanted = sorted(set(hashes))
        found = []
        for start in range(0, len(wanted), _BATCH):
            part = wanted[start : start + _BATCH]
            found += self._conn.execute(
                f"SELECT text_hash, {column} FROM {table} "
                f"WHERE model = ? AND text_hash IN ({','.join('?' * len(part))})",
                (model, *part),
            ).fetchall()
        return [(row[0], row[1]) for row in found]

    # --- reading the results ---

    def latest_risks(self) -> dict[str, ChannelRiskDto]:
        rows = self._conn.execute(
            "SELECT channel_id, details, MAX(day) FROM channel_risk GROUP BY channel_id"
        ).fetchall()
        return {
            str(r["channel_id"]): ChannelRiskDto.model_validate_json(r["details"]) for r in rows
        }

    def risk_history(self, days: int = 30) -> dict[str, list[tuple[str, int]]]:
        history: dict[str, list[tuple[str, int]]] = defaultdict(list)
        for r in self._conn.execute("SELECT channel_id, day, score FROM channel_risk ORDER BY day"):
            history[str(r["channel_id"])].append((str(r["day"]), int(r["score"])))
        return {channel: points[-days:] for channel, points in history.items()}

    def group_rows(self, user_id: str, period: Period = ALL_TIME) -> list[sqlite3.Row]:
        """Groups with a post from a channel the account follows, newest first. At least one post
        of the group, from any channel, is in the period."""
        return self._conn.execute(
            """
            SELECT * FROM post_groups g
            WHERE EXISTS (
                SELECT 1 FROM post_group_posts p
                WHERE p.group_id = g.id AND p.posted_at >= ? AND p.posted_at < ?
            ) AND EXISTS (
                SELECT 1 FROM post_group_posts p
                JOIN user_channels u ON u.channel_id = p.channel_id AND u.user_id = ?
                WHERE p.group_id = g.id
            ) ORDER BY g.first_posted_at DESC, g.id
            """,
            (period.since, period.until, user_id),
        ).fetchall()

    def group_posts(self, group_ids: Sequence[str]) -> dict[str, list[sqlite3.Row]]:
        """The posts of each group, oldest first, with their text and channel."""
        result: dict[str, list[sqlite3.Row]] = defaultdict(list)
        for start in range(0, len(group_ids), _BATCH):
            part = group_ids[start : start + _BATCH]
            for row in self._conn.execute(
                f"""
                SELECT p.*, w.handle, w.title, m.post_link, m.is_deleted_at_source,
                       COALESCE(t.raw_text, n.normalised_text) AS text
                FROM post_group_posts p
                JOIN messages m ON m.id = p.message_id
                JOIN message_norm n ON n.message_id = p.message_id
                JOIN watchlist_channels w ON w.id = p.channel_id
                LEFT JOIN message_texts t ON t.message_id = p.message_id
                WHERE p.group_id IN ({",".join("?" * len(part))})
                ORDER BY p.posted_at, p.message_id
                """,
                tuple(part),
            ):
                result[str(row["group_id"])].append(row)
        return result

    def alert_rows(self, user_id: str) -> list[sqlite3.Row]:
        """Alerts the account hasn't dismissed, about groups it can see."""
        return self._conn.execute(
            """
            SELECT a.* FROM alerts a
            WHERE NOT EXISTS (
                SELECT 1 FROM dismissed_alerts d WHERE d.alert_id = a.id AND d.user_id = ?
            ) AND EXISTS (
                SELECT 1 FROM post_group_posts p
                JOIN user_channels u ON u.channel_id = p.channel_id AND u.user_id = ?
                WHERE p.group_id = a.group_id
            )
            """,
            (user_id, user_id),
        ).fetchall()

    def dismiss_alert(self, user_id: str, alert_id: str) -> None:
        with self._conn as conn:
            conn.execute(
                "INSERT OR IGNORE INTO dismissed_alerts VALUES (?, ?)", (user_id, alert_id)
            )

    def dismiss_alerts(self, user_id: str, alert_ids: Iterable[str]) -> None:
        with self._conn as conn:
            conn.executemany(
                "INSERT OR IGNORE INTO dismissed_alerts VALUES (?, ?)",
                [(user_id, alert_id) for alert_id in alert_ids],
            )

    def iter_messages(self, user_id: str) -> Iterable[sqlite3.Row]:
        """Posts of the channels the account follows, newest first."""
        return self._conn.execute(
            """
            SELECT m.id, m.channel_id, m.posted_at, m.post_link, w.handle, p.group_id,
                   COALESCE(t.raw_text, n.normalised_text) AS text
            FROM messages m
            JOIN user_channels u ON u.channel_id = m.channel_id AND u.user_id = ?
            JOIN watchlist_channels w ON w.id = m.channel_id
            JOIN message_norm n ON n.message_id = m.id
            LEFT JOIN message_texts t ON t.message_id = m.id
            LEFT JOIN post_group_posts p ON p.message_id = m.id
            ORDER BY m.posted_at DESC
            """,
            (user_id,),
        )
