"""Shared helpers: a real app on its own in-memory database, with registered accounts."""

from fastapi.testclient import TestClient

from app.core.dependencies import get_auth_service
from app.core.security import LoginRateLimiter, PasswordHasher, TokenManager
from app.db.database import DatabaseManager, get_database_manager
from app.main import create_app
from app.repositories.user_repository import SqliteUserRepository
from app.services.auth_service import AuthService

TEST_SECRET = "test-only-signing-key-that-is-long-enough"
PASSWORD = "Str0ng-pass-phrase"


def build_auth_service(
    db_manager: DatabaseManager | None = None, rate_limiter: LoginRateLimiter | None = None
) -> AuthService:
    db = db_manager or DatabaseManager(":memory:")
    hasher = PasswordHasher(iterations=1_000)
    return AuthService(
        user_repo=SqliteUserRepository(db_manager=db, hasher=hasher),
        hasher=hasher,
        token_manager=TokenManager(secret_key=TEST_SECRET),
        rate_limiter=rate_limiter or LoginRateLimiter(),
    )


class ApiHarness:
    def __init__(self) -> None:
        self.db = DatabaseManager(":memory:")
        self.auth = build_auth_service(self.db)
        self.app = create_app()
        self.app.dependency_overrides[get_database_manager] = lambda: self.db
        self.app.dependency_overrides[get_auth_service] = lambda: self.auth
        self.client = TestClient(self.app)

    def register(self, username: str) -> dict[str, str]:
        """Creates an account and returns the headers that log it in."""
        response = self.client.post(
            "/api/v1/auth/register",
            json={"email": f"{username}@example.com", "username": username, "password": PASSWORD},
        )
        assert response.status_code == 201, response.text
        return {"Authorization": f"Bearer {response.json()['accessToken']}"}
