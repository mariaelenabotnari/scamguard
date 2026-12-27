"""Downloads the channels of the built-in list, so your channels can be compared with them.

One background run at a time, one channel after another with a pause, because all requests go
through one Telegram account.
"""

import threading
import time
from collections.abc import Callable, Sequence
from datetime import timedelta

from app.core.errors import AppError
from app.core.logging import get_logger
from app.services.channel_directory import DirectoryChannel
from app.services.collector_service import TelegramCollectorService
from app.services.telegram_client import FloodWaitError

logger = get_logger("directory")

# A channel downloaded less than this long ago is left alone.
REFRESH_AFTER = timedelta(hours=1)
# Results show up while the rest of the list is still downloading.
ANALYSE_EVERY = 15


class DirectoryRunner:
    def __init__(
        self,
        build_collector: Callable[[], TelegramCollectorService],
        entries: Sequence[DirectoryChannel],
        days: int,
        on_new_posts: Callable[[], None],
        background: bool = True,
        pause_seconds: float = 2.0,
    ) -> None:
        self._build_collector = build_collector
        self.entries = tuple(entries)
        self._days = days
        self._on_new_posts = on_new_posts
        self._background = background
        self._pause = pause_seconds
        self._lock = threading.Lock()
        self.running = False
        self.done = 0

    def request(self) -> None:
        with self._lock:
            if self.running or not self.entries:
                return
            self.running = True
            self.done = 0
        if self._background:
            threading.Thread(target=self._work, name="directory", daemon=True).start()
        else:
            self._work()

    def _work(self) -> None:
        try:
            self._download()
        except Exception:
            logger.exception("The built-in channels could not be downloaded")
        finally:
            self.running = False

    def _download(self) -> None:
        collector = self._build_collector()
        unsaved = 0
        for entry in self.entries:
            try:
                saved = collector.collect_listed_channel(entry.handle, self._days, REFRESH_AFTER)
            except AppError as err:  # Telegram isn't connected: the same for every channel.
                logger.warning("Stopped downloading the built-in channels: %s", err.message)
                break
            except FloodWaitError as err:
                logger.warning("Telegram asked to wait %s s; continuing later", err.seconds)
                break
            except Exception as exc:  # A renamed or closed channel must not stop the others.
                logger.warning("Could not download %s: %s", entry.handle, exc)
                saved = 0
            self.done += 1
            if saved is None:  # Nothing was asked of Telegram.
                continue
            unsaved += saved
            if unsaved and self.done % ANALYSE_EVERY == 0:
                self._on_new_posts()
                unsaved = 0
            if self._background:
                time.sleep(self._pause)
        if unsaved:
            self._on_new_posts()