"""Telegram public channel collector service with live MTProto support, FloodWait backoff, and data minimisation."""

import random
import re
import secrets
import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import cast

from app.core.errors import AppError
from app.core.logging import get_logger
from app.dtos.collector_dto import (
    CollectionRunDto,
    CollectionRunStatus,
    PurgeDeletedPostReceiptDto,
    RawTelegramPostDto,
)
from app.dtos.watchlist_dto import (
    ChannelLanguage,
    WatchlistChannelDto,
    normalize_telegram_handle,
)
from app.repositories.message_repository import IMessageRepository
from app.repositories.watchlist_repository import IWatchlistRepository
from app.services.telegram_client import (
    FloodWaitError,
    ITelegramClientAdapter,
)
from app.services.text_normaliser import ITextNormaliser

logger = get_logger("collector")

FIRST_DOWNLOAD_DAYS = 30


def _flood_message(seconds: int) -> str:
    return f"Telegram asked to wait {max(1, round(seconds / 60))} min before downloading more."


def _already_followed(channel: WatchlistChannelDto) -> AppError:
    return AppError(
        code="DUPLICATE_CHANNEL",
        message=f"{channel.handle} is already on your list.",
        status_code=409,
    )

_STANDARD_FOOTER_PATTERNS = [
    re.compile(
        r"^(?:.*?(?:Подписывайтесь|Следите|Abonați|Urmăriți|Canalul|Наш канал|Contact|Info|Sursa|Источник).*?)?(?:https?://)?(?:www\.)?t\.me/[a-zA-Z0-9_]+/?$",
        re.IGNORECASE,
    ),
    re.compile(r"^(?:Pentru detalii|Detalii|Подробнее|Читай дальше)[\s:]*(?:https?://\S+)?$", re.IGNORECASE),
]


def strip_channel_boilerplate(raw_text: str, known_patterns: list[str]) -> str:
    """Strips channel signatures, promo footers, and contact lines so they don't produce fake similarity."""
    cleaned = raw_text
    for pat in known_patterns:
        cleaned = cleaned.replace(pat, "")

    lines = cleaned.split("\n")
    kept_lines = []
    for line in lines:
        stripped = line.strip()
        if any(pat.match(stripped) for pat in _STANDARD_FOOTER_PATTERNS):
            continue
        kept_lines.append(line)
    return "\n".join(kept_lines).strip()


# Telegram allows one login; two accounts pressing "Refresh" must not collect the same posts twice.
_collection_lock = threading.Lock()


class TelegramCollectorService:
    """Adds channels to an account and downloads their new posts."""

    def __init__(
        self,
        watchlist_repo: IWatchlistRepository,
        message_repo: IMessageRepository,
        normaliser: ITextNormaliser,
        telegram_client: ITelegramClientAdapter,
        sleep_fn: Callable[[float], None] = time.sleep,
        max_retries: int = 3,
        add_jitter: bool = False,
        max_wait_seconds: float | None = None,
        on_new_posts: Callable[[], None] = lambda: None,
    ) -> None:
        self._watchlist_repo = watchlist_repo
        self._message_repo = message_repo
        self._normaliser = normaliser
        self._client = telegram_client
        self._sleep_fn = sleep_fn
        self._max_retries = max_retries
        self._add_jitter = add_jitter
        # A web request gives up instead of waiting longer than this for Telegram.
        self._max_wait_seconds = max_wait_seconds
        self._on_new_posts = on_new_posts

    def add_channel(
        self, user_id: str, handle_or_url: str, backfill_days: int = 7
    ) -> WatchlistChannelDto:
        """Puts a public channel on this account's list and downloads its recent posts.

        A channel another account already follows is linked, not stored a second time.
        """
        handle = normalize_telegram_handle(handle_or_url)
        if handle is None:
            raise AppError(
                code="INVALID_TELEGRAM_HANDLE",
                message="Write the channel as @name or https://t.me/name.",
                status_code=422,
            )
        known = self._watchlist_repo.find(handle)
        if known and known.id in self._watchlist_repo.list_followed(user_id):
            raise _already_followed(known)

        channel = self._store_channel(handle)
        if not self._watchlist_repo.follow(user_id, channel.id):
            raise _already_followed(channel)

        # Failures are stored with the channel and shown on its row.
        self.backfill_channel(channel_id=channel.id, days=backfill_days)
        return self._watchlist_repo.get_by_id(channel.id) or channel

    def collect_listed_channel(self, handle: str, days: int, refresh_after: timedelta) -> int | None:
        """Downloads a channel of the built-in list: the last `days` the first time, then only
        what is new. None when there was nothing to ask Telegram for."""
        channel = self._watchlist_repo.find(handle)
        if channel is not None:
            self._watchlist_repo.mark_in_directory(channel.id)
            # Followed channels are downloaded by the people who follow them.
            if self._watchlist_repo.is_followed(channel.id):
                return None
            last = channel.last_collected_at
            if last and datetime.now(UTC) - datetime.fromisoformat(last) < refresh_after:
                return None
        else:
            channel = self._store_channel(handle)
            self._watchlist_repo.mark_in_directory(channel.id)

        with _collection_lock:
            last_id = self._message_repo.get_last_message_id(channel.id)
            posts = (
                self._client.fetch_messages_since(
                    channel_id=channel.id, handle=channel.handle, min_message_id=last_id
                )
                if last_id
                else self._client.fetch_messages_backfill(
                    channel_id=channel.id, handle=channel.handle, days=days
                )
            )
            saved = self._store_fetched_posts(channel.id, posts)
            self._watchlist_repo.update_last_collection(
                channel.id, datetime.now(UTC).isoformat(), last_error=None
            )
        return saved

    def _store_channel(self, handle: str) -> WatchlistChannelDto:
        """Looks the channel up on Telegram and stores it once, whoever asked for it."""
        resolved = self._client.resolve_channel(handle)
        channel = self._watchlist_repo.find(resolved.handle, resolved.telegram_channel_id)
        if channel is None:
            language: ChannelLanguage = "RO"
            if resolved.language_guess in ("RO", "RU", "MIXED"):
                language = cast(ChannelLanguage, resolved.language_guess)
            channel = self._watchlist_repo.create_channel(
                channel_id=f"ch-{resolved.handle.lstrip('@').lower().replace('_', '-')}",
                handle=resolved.handle,
                title=resolved.title,
                language=language,
                subscribers_count=resolved.subscribers_count,
                telegram_channel_id=resolved.telegram_channel_id,
            )
        else:
            self._watchlist_repo.update_metadata(
                channel.id, resolved.handle, resolved.title, resolved.subscribers_count
            )
        return channel

    def backfill_channel(self, channel_id: str, days: int = 7) -> CollectionRunDto:
        """Loads the last N days of messages in batches, oldest first."""
        channel = self._watchlist_repo.get_by_id(channel_id)
        if channel is None:
            raise AppError(
                code="CHANNEL_NOT_FOUND",
                message=f"Channel '{channel_id}' not found.",
                status_code=404,
            )

        started_at = datetime.now(UTC).isoformat()
        messages_saved = 0
        flood_waits_count = 0
        errors: list[str] = []

        try:
            posts = self._client.fetch_messages_backfill(
                channel_id=channel.id, handle=channel.handle, days=days
            )
            messages_saved = self._store_fetched_posts(channel.id, posts)
            now_iso = datetime.now(UTC).isoformat()
            self._watchlist_repo.update_last_collection(channel.id, now_iso, last_error=None)
        except FloodWaitError as flood_err:
            flood_waits_count += 1
            errors.append(_flood_message(flood_err.seconds))
            self._watchlist_repo.update_last_collection(
                channel.id, datetime.now(UTC).isoformat(), last_error=errors[-1]
            )
        except Exception as exc:
            errors.append(str(exc))
            self._watchlist_repo.update_last_collection(
                channel.id, datetime.now(UTC).isoformat(), last_error=str(exc)
            )

        finished_at = datetime.now(UTC).isoformat()
        status: CollectionRunStatus = "completed" if not errors else "failed"
        run = CollectionRunDto(
            id=f"run-{secrets.token_hex(4)}",
            channelId=channel.id,
            startedAt=started_at,
            finishedAt=finished_at,
            status=status,
            channelsPolled=1,
            messagesSaved=messages_saved,
            floodWaitsCount=flood_waits_count,
            errorMessage="; ".join(errors) if errors else None,
        )
        # Even without new posts: a channel that was already stored joins this account's list.
        self._on_new_posts()
        return self._message_repo.record_collection_run(run)

    def poll_active_channels(self, user_id: str | None = None) -> CollectionRunDto:
        """Downloads new posts of one account's active channels, or of everyone's."""
        with _collection_lock:
            return self._poll(self._watchlist_repo.list_to_collect(user_id))

    def _poll(self, active_channels: list[WatchlistChannelDto]) -> CollectionRunDto:
        started_at = datetime.now(UTC).isoformat()

        channels_polled = 0
        messages_saved = 0
        flood_waits_count = 0
        errors: list[str] = []

        for channel in active_channels:
            last_id = self._message_repo.get_last_message_id(channel.id)
            attempt = 0
            fetched_posts: list[RawTelegramPostDto] | None = None

            while attempt < self._max_retries:
                attempt += 1
                try:
                    if last_id:
                        fetched_posts = self._client.fetch_messages_since(
                            channel_id=channel.id,
                            handle=channel.handle,
                            min_message_id=last_id,
                        )
                    else:  # The first download failed: don't fetch the channel's whole past.
                        fetched_posts = self._client.fetch_messages_backfill(
                            channel_id=channel.id, handle=channel.handle, days=FIRST_DOWNLOAD_DAYS
                        )
                    break
                except AppError:
                    raise  # Telegram isn't connected: the same for every channel.
                except FloodWaitError as flood_err:
                    flood_waits_count += 1
                    if (
                        self._max_wait_seconds is not None
                        and flood_err.seconds > self._max_wait_seconds
                    ):
                        errors.append(f"{channel.handle}: {_flood_message(flood_err.seconds)}")
                        self._watchlist_repo.update_last_collection(
                            channel.id,
                            datetime.now(UTC).isoformat(),
                            last_error=_flood_message(flood_err.seconds),
                        )
                        break
                    wait_time = float(flood_err.seconds)
                    if self._add_jitter:
                        wait_time += random.uniform(1.0, 3.0)
                    logger.warning(
                        f"FloodWaitError on {channel.handle}: sleeping {wait_time:.1f}s"
                    )
                    self._sleep_fn(wait_time)
                except Exception as exc:
                    backoff = float(2 ** (attempt - 1))
                    if self._add_jitter:
                        backoff += random.uniform(0.5, 1.5)
                    logger.error(f"Error polling {channel.handle} (attempt {attempt}): {exc}")
                    if attempt >= self._max_retries:
                        errors.append(f"{channel.handle}: {exc}")
                        # Shown on the channel; the next collection tries again.
                        self._watchlist_repo.update_last_collection(
                            channel.id, datetime.now(UTC).isoformat(), last_error=str(exc)
                        )
                    else:
                        self._sleep_fn(backoff)

            if fetched_posts is None:
                continue

            channels_polled += 1
            saved = self._store_fetched_posts(channel.id, fetched_posts)
            messages_saved += saved
            self._watchlist_repo.update_last_collection(
                channel.id, datetime.now(UTC).isoformat(), last_error=None
            )

        if messages_saved > 0:
            self._on_new_posts()

        finished_at = datetime.now(UTC).isoformat()
        status: CollectionRunStatus = (
            "completed" if not errors else ("partial" if channels_polled > 0 else "failed")
        )
        run = CollectionRunDto(
            id=f"run-{secrets.token_hex(4)}",
            channelId=None,
            startedAt=started_at,
            finishedAt=finished_at,
            status=status,
            channelsPolled=channels_polled,
            messagesSaved=messages_saved,
            floodWaitsCount=flood_waits_count,
            errorMessage="; ".join(errors) if errors else None,
        )
        return self._message_repo.record_collection_run(run)

    def _store_fetched_posts(self, channel_id: str, posts: list[RawTelegramPostDto]) -> int:
        """Stores posts, strips boilerplate, handles edits, and advances channel checkpoint."""
        last_id = self._message_repo.get_last_message_id(channel_id)
        highest_id = last_id
        messages_saved = 0

        self._detect_and_register_boilerplates(channel_id, posts)
        known_boilerplates = self._message_repo.get_channel_boilerplates(channel_id)

        for post in sorted(posts, key=lambda p: p.telegram_message_id):
            cleaned_text = strip_channel_boilerplate(post.raw_text, known_boilerplates)
            norm = self._normaliser.normalise(cleaned_text)

            _, created = self._message_repo.save_message(post=post, norm=norm)
            if created:
                messages_saved += 1
            if post.telegram_message_id > highest_id:
                highest_id = post.telegram_message_id

        if highest_id > last_id:
            self._message_repo.update_last_message_id(channel_id, highest_id)

        return messages_saved

    def _detect_and_register_boilerplates(
        self, channel_id: str, posts: list[RawTelegramPostDto]
    ) -> None:
        """Detects recurring lines across posts (>50% frequency) and registers as boilerplate."""
        if len(posts) < 4:
            return

        line_counts: dict[str, int] = {}
        for post in posts:
            for line in post.raw_text.split("\n"):
                stripped = line.strip()
                if len(stripped) > 15:
                    line_counts[stripped] = line_counts.get(stripped, 0) + 1

        threshold = max(3, int(len(posts) * 0.5))
        for line, count in line_counts.items():
            if count >= threshold:
                self._message_repo.add_channel_boilerplate(channel_id, line)

    def check_and_purge_deleted_posts(self, channel_id: str | None = None) -> int:
        """Checks if recent messages exist at source. If deleted, purges raw text and sets deleted_at."""
        channels: list[WatchlistChannelDto] = []
        if channel_id:
            ch = self._watchlist_repo.get_by_id(channel_id)
            if ch:
                channels = [ch]
        else:
            channels = self._watchlist_repo.list_to_collect()

        total_purged = 0
        for channel in channels:
            recent_msgs = self._message_repo.get_messages_for_deletion_check(channel.id, limit=50)
            if not recent_msgs:
                continue

            ids = [m.telegram_message_id for m in recent_msgs]
            try:
                existing_ids = self._client.check_messages_exist(channel.id, channel.handle, ids)
            except Exception as exc:
                logger.error(f"Failed to check message existence for {channel.handle}: {exc}")
                continue

            for msg in recent_msgs:
                if msg.telegram_message_id not in existing_ids:
                    logger.info(
                        f"Post {msg.id} ({channel.handle}/{msg.telegram_message_id}) was deleted at source. Purging raw text."
                    )
                    self._message_repo.mark_message_deleted(msg.id)
                    total_purged += 1

        return total_purged

    def purge_deleted_post(self, message_id: str) -> PurgeDeletedPostReceiptDto:
        receipt = self._message_repo.purge_deleted_post_raw_text(message_id)
        if receipt is None:
            raise AppError(
                code="MESSAGE_NOT_FOUND",
                message=f"Message '{message_id}' was not found.",
                status_code=404,
            )
        return receipt
