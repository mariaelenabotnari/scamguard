"""Shared helpers: a real app on its own in-memory database, with registered accounts.

Telegram and the two language models are replaced by small stand-ins; everything else is real.
"""

import re
import time
from collections.abc import Sequence
from datetime import UTC, datetime

import numpy as np
from fastapi.testclient import TestClient

from app.core.dependencies import (
    get_analysis_runner,
    get_auth_service,
    get_directory_runner,
    get_telegram_client,
)
from app.core.security import LoginRateLimiter, PasswordHasher, TokenManager
from app.db.database import DatabaseManager, get_database_manager
from app.dtos.collector_dto import RawTelegramPostDto
from app.main import create_app
from app.repositories.email_code_repository import SqliteEmailCodeRepository
from app.repositories.message_repository import SqliteMessageRepository
from app.repositories.user_repository import SqliteUserRepository
from app.repositories.watchlist_repository import SqliteWatchlistRepository
from app.services.analysis_service import AnalysisRunner, AnalysisService
from app.services.auth_service import AuthService
from app.services.channel_directory import DirectoryChannel
from app.services.collector_service import TelegramCollectorService
from app.services.directory_service import DirectoryRunner
from app.services.email_code_service import EmailCodeService
from app.services.email_sender import IEmailSender
from app.services.telegram_client import FakeTelegramClientAdapter
from app.services.text_normaliser import TextNormaliser

TEST_SECRET = "test-only-signing-key-that-is-long-enough"
PASSWORD = "Str0ng-pass-phrase"


class Outbox:
    """Keeps emails instead of sending them."""

    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    def send(self, to: str, subject: str, text: str) -> None:
        self.sent.append((to, text))

    def last_code(self) -> str:
        found = re.search(r"\b\d{6}\b", self.sent[-1][1])
        assert found is not None
        return found.group()


def build_auth_service(
    db_manager: DatabaseManager | None = None,
    rate_limiter: LoginRateLimiter | None = None,
    email_sender: IEmailSender | None = None,
) -> AuthService:
    db = db_manager or DatabaseManager(":memory:")
    hasher = PasswordHasher(iterations=1_000)
    tokens = TokenManager(secret_key=TEST_SECRET)
    return AuthService(
        user_repo=SqliteUserRepository(db_manager=db, hasher=hasher),
        hasher=hasher,
        token_manager=tokens,
        rate_limiter=rate_limiter or LoginRateLimiter(),
        email_codes=EmailCodeService(
            SqliteEmailCodeRepository(db), email_sender or Outbox(), tokens
        ),
    )


class FakeNarrativeModel:
    """Flags every text that contains NATO as a narrative about the West."""

    def __init__(self) -> None:
        self.version: str | None = "fake-1"
        self.texts_seen: list[str] = []

    def probabilities(self, texts: Sequence[str]) -> list[dict[str, float]]:
        self.texts_seen += texts
        return [
            {"eu_nato_west": 0.9, "other_narrative": 0.05, "benign": 0.05}
            if "NATO" in text or "НАТО" in text
            else {"eu_nato_west": 0.01, "other_narrative": 0.01, "benign": 0.98}
            for text in texts
        ]


class FakeEmbedder:
    """Texts that contain the same `#topic` word mean the same; every other text is unrelated."""

    name = "fake-embedder"

    def __init__(self, available: bool = True) -> None:
        self.available = available
        self.texts_seen: list[str] = []
        self._position: dict[str, int] = {}

    def is_available(self) -> bool:
        return self.available

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        vectors = np.zeros((len(texts), 512), dtype=np.float32)
        for row, text in enumerate(texts):
            topic = next((w for w in text.split() if w.startswith("#")), None)
            key = topic or f"text-{len(self.texts_seen)}"
            self.texts_seen.append(text)
            vectors[row, self._position.setdefault(key, len(self._position))] = 1.0
        return vectors


def post(channel: str, number: int, text: str, minutes_ago: float = 60) -> RawTelegramPostDto:
    """A Telegram post of `@channel`."""
    channel_id = f"ch-{channel.replace('_', '-')}"
    posted_at = datetime.fromtimestamp(round(time.time() - minutes_ago * 60), UTC).isoformat()
    return RawTelegramPostDto(
        channelId=channel_id,
        telegramMessageId=number,
        rawText=text,
        postedAt=posted_at,
        postLink=f"https://t.me/{channel}/{number}",
    )


class ApiHarness:
    def __init__(self) -> None:
        self.db = DatabaseManager(":memory:")
        self.outbox = Outbox()
        self.auth = build_auth_service(self.db, email_sender=self.outbox)
        self.telegram_posts: dict[str, list[RawTelegramPostDto]] = {}
        self.telegram = FakeTelegramClientAdapter(channel_posts=self.telegram_posts)
        self.model = FakeNarrativeModel()
        self.embedder = FakeEmbedder()
        self.runner = AnalysisRunner(
            lambda: AnalysisService(self.db, self.model, self.embedder, flag_threshold=0.5),
            self.model,
            background=False,
        )
        # The built-in list is empty unless a test puts channels on it.
        self.directory_entries: list[DirectoryChannel] = []
        self.app = create_app()
        self.app.dependency_overrides[get_database_manager] = lambda: self.db
        self.app.dependency_overrides[get_auth_service] = lambda: self.auth
        self.app.dependency_overrides[get_telegram_client] = lambda: self.telegram
        self.app.dependency_overrides[get_analysis_runner] = lambda: self.runner
        self.app.dependency_overrides[get_directory_runner] = self.directory
        self.client = TestClient(self.app)

    def directory(self) -> DirectoryRunner:
        def collector() -> TelegramCollectorService:
            return TelegramCollectorService(
                SqliteWatchlistRepository(self.db),
                SqliteMessageRepository(self.db),
                TextNormaliser(),
                self.telegram,
            )

        return DirectoryRunner(
            collector, self.directory_entries, 14, self.runner.request, background=False
        )

    def register(self, username: str) -> dict[str, str]:
        """Creates an account and returns the headers that log it in."""
        response = self.client.post(
            "/api/v1/auth/register",
            json={"email": f"{username}@example.com", "username": username, "password": PASSWORD},
        )
        assert response.status_code == 202, response.text
        return {"Authorization": f"Bearer {self.enter_code(response.json())['access']}"}

    def enter_code(self, challenge: dict[str, str]) -> dict[str, str]:
        """Finishes a login or registration with the code from the email."""
        response = self.client.post(
            "/api/v1/auth/code/verify",
            json={"challengeId": challenge["challengeId"], "code": self.outbox.last_code()},
        )
        assert response.status_code == 200, response.text
        return {
            "access": response.json()["accessToken"],
            "refresh": response.cookies["scamguard_refresh"],
        }

    def publish(self, *posts: RawTelegramPostDto) -> None:
        """Makes the posts available on the stand-in for Telegram."""
        for item in posts:
            self.telegram_posts.setdefault(item.channel_id, []).append(item)

    def add(self, user: dict[str, str], *channels: str) -> None:
        for channel in channels:
            response = self.client.post(
                "/api/v1/watchlist", json={"handleOrUrl": f"@{channel}"}, headers=user
            )
            assert response.status_code == 201, response.text
