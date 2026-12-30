"""Accounts, password rules, JWT sessions and which routes need a login."""

import importlib.util
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import jwt
import pytest

from app.core.config import Settings, resolve_secret_key
from app.core.errors import AppError
from app.core.security import (
    LoginRateLimiter,
    PasswordHasher,
    TokenManager,
    normalise_email,
    password_problem,
)
from app.db.database import MIGRATIONS_DIR, DatabaseManager
from app.dtos.auth_dto import LoginInputDto, VerifyCodeInputDto
from app.repositories.user_repository import SqliteUserRepository
from tests.support import PASSWORD, TEST_SECRET, ApiHarness, Outbox, build_auth_service

GOOD = {"email": "maria@example.com", "username": "maria_e", "password": PASSWORD}


def _register(api: ApiHarness) -> dict[str, str]:
    return api.enter_code(api.client.post("/api/v1/auth/register", json=GOOD).json())


def test_registering_needs_only_email_username_password_and_the_code() -> None:
    api = ApiHarness()
    asked = api.client.post("/api/v1/auth/register", json=GOOD)
    assert asked.status_code == 202
    res = api.client.post(
        "/api/v1/auth/code/verify",
        json={"challengeId": asked.json()["challengeId"], "code": api.outbox.last_code()},
    )
    assert res.status_code == 200
    body = res.json()
    assert set(body) == {"accessToken", "user"}
    assert set(body["user"]) == {"id", "email", "username", "createdAt"}
    assert PASSWORD not in res.text and "hash" not in res.text.lower()

    me = api.client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {body['accessToken']}"}
    )
    assert me.status_code == 200
    assert me.json()["username"] == "maria_e"


@pytest.mark.parametrize(
    "email",
    ["", "plain", "a@b", "a@@example.com", "a b@example.com", "a@example..com", "@example.com"],
)
def test_bad_email_format_is_rejected(email: str) -> None:
    assert normalise_email(email) is None
    res = ApiHarness().client.post("/api/v1/auth/register", json={**GOOD, "email": email})
    assert res.status_code == 422
    assert set(res.json()["error"]["details"]["fields"]) == {"email"}


@pytest.mark.parametrize("username", ["", "ab", "a" * 31, "has space", "dot.name", "a@b", "имя_ру"])
def test_bad_username_format_is_rejected(username: str) -> None:
    res = ApiHarness().client.post("/api/v1/auth/register", json={**GOOD, "username": username})
    assert res.status_code == 422
    assert set(res.json()["error"]["details"]["fields"]) == {"username"}


def test_password_rules() -> None:
    assert password_problem("Sh0rt") is not None
    assert password_problem("onlyletters") is not None
    assert password_problem("1234567890") is not None
    assert password_problem("Password123") is not None  # common, whatever the case
    assert password_problem("maria2026", username="Maria2026") is not None
    assert password_problem("a1" * 65) is not None
    assert password_problem(PASSWORD, "maria_e", "maria@example.com") is None


def test_every_wrong_field_is_reported_at_once() -> None:
    res = ApiHarness().client.post(
        "/api/v1/auth/register", json={"email": "x", "username": "!", "password": "1"}
    )
    assert res.status_code == 422
    assert set(res.json()["error"]["details"]["fields"]) == {"email", "username", "password"}


def test_email_and_username_are_unique_whatever_the_letter_case() -> None:
    api = ApiHarness()
    _register(api)
    res = api.client.post(
        "/api/v1/auth/register",
        json={**GOOD, "email": "MARIA@Example.com", "username": "Maria_E"},
    )
    assert res.status_code == 409
    assert set(res.json()["error"]["details"]["fields"]) == {"email", "username"}

    only_name = api.client.post(
        "/api/v1/auth/register", json={**GOOD, "email": "other@example.com"}
    )
    assert only_name.status_code == 409
    assert set(only_name.json()["error"]["details"]["fields"]) == {"username"}


def test_database_itself_refuses_a_duplicate_account() -> None:
    db = DatabaseManager(":memory:")
    repo = SqliteUserRepository(db, PasswordHasher(iterations=1_000))
    assert repo.create_user("u1", "a@example.com", "Ana", "h") is not None
    assert repo.create_user("u2", "b@example.com", "ana", "h") is None
    assert repo.create_user("u3", "A@example.com", "other", "h") is None


@pytest.mark.parametrize("identifier", ["maria@example.com", "MARIA@EXAMPLE.COM", "maria_e", "Maria_E"])
def test_login_with_email_or_username(identifier: str) -> None:
    api = ApiHarness()
    _register(api)
    res = api.client.post(
        "/api/v1/auth/login", json={"identifier": identifier, "password": PASSWORD}
    )
    assert res.status_code == 202
    assert _me(api, api.enter_code(res.json())["access"]) == 200


def test_unknown_account_and_wrong_password_look_the_same() -> None:
    api = ApiHarness()
    _register(api)
    wrong = api.client.post(
        "/api/v1/auth/login", json={"identifier": "maria_e", "password": "Wrong-pass-1"}
    )
    unknown = api.client.post(
        "/api/v1/auth/login", json={"identifier": "nobody", "password": "Wrong-pass-1"}
    )
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_failed_logins_are_limited_per_account_and_the_block_expires() -> None:
    now = [1000.0]
    auth = build_auth_service(
        rate_limiter=LoginRateLimiter(max_attempts=3, window_seconds=60, clock=lambda: now[0])
    )
    # Mixing email and username doesn't buy extra attempts.
    for identifier in ("ion_rusu", "ion.rusu@scamguard.md", "ion_rusu"):
        with pytest.raises(AppError) as bad:
            auth.login(LoginInputDto(identifier=identifier, password="wrong-pass-1"))
        assert bad.value.status_code == 401
    with pytest.raises(AppError) as limited:
        auth.login(LoginInputDto(identifier="ion_rusu", password="journalist2026"))
    assert limited.value.status_code == 429

    now[0] += 61
    challenge = auth.login(LoginInputDto(identifier="ion_rusu", password="journalist2026"))
    assert challenge.email == "i***@scamguard.md"


def _refresh(api: ApiHarness, token: str) -> tuple[int, dict[str, str]]:
    api.client.cookies.clear()
    res = api.client.post(
        "/api/v1/auth/refresh", headers={"Cookie": f"scamguard_refresh={token}"}
    )
    if res.status_code != 200:
        return res.status_code, {}
    return 200, {"access": res.json()["accessToken"], "refresh": res.cookies["scamguard_refresh"]}


def _me(api: ApiHarness, token: str) -> int:
    return api.client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
    ).status_code


def test_refresh_rotates_and_two_tabs_at_once_both_survive() -> None:
    api = ApiHarness()
    first = _register(api)
    status, second = _refresh(api, first["refresh"])
    assert status == 200 and second["refresh"] != first["refresh"]

    # The other tab still held the old token a moment ago: it gets the current session.
    status, other_tab = _refresh(api, first["refresh"])
    assert status == 200
    assert _refresh(api, other_tab["refresh"])[0] == 200


def test_reusing_an_old_refresh_token_later_ends_the_session() -> None:
    api = ApiHarness()
    first = _register(api)
    _, second = _refresh(api, first["refresh"])
    api.db.connection.execute("UPDATE auth_sessions SET rotated_at = rotated_at - 60")
    assert _refresh(api, first["refresh"])[0] == 401
    assert _refresh(api, second["refresh"])[0] == 401
    assert _me(api, second["access"]) == 401


def test_logout_ends_both_tokens_even_after_a_restart() -> None:
    api = ApiHarness()
    tokens = _register(api)
    api.client.post(
        "/api/v1/auth/logout", headers={"Authorization": f"Bearer {tokens['access']}"}
    )
    api.auth = build_auth_service(api.db)  # a new process with the same database
    assert _me(api, tokens["access"]) == 401
    assert _refresh(api, tokens["refresh"])[0] == 401


def test_logging_out_one_device_keeps_the_other() -> None:
    api = ApiHarness()
    phone = _register(api)
    laptop = api.enter_code(
        api.client.post(
            "/api/v1/auth/login", json={"identifier": "maria_e", "password": PASSWORD}
        ).json()
    )
    api.client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {phone['access']}"})
    assert _me(api, phone["access"]) == 401
    assert _me(api, laptop["access"]) == 200


def test_forged_expired_and_wrong_type_tokens_are_rejected() -> None:
    api = ApiHarness()
    tokens = _register(api)
    claims = jwt.decode(tokens["access"], options={"verify_signature": False})
    forged = jwt.encode(claims, "another-key-that-is-also-long-enough-123", algorithm="HS256")
    unsigned = jwt.encode(claims, None, algorithm="none")
    expired = jwt.encode({**claims, "exp": int(time.time()) - 1}, TEST_SECRET, algorithm="HS256")
    for bad in (forged, unsigned, expired, tokens["refresh"], "junk", ""):
        assert _me(api, bad) == 401
    assert _refresh(api, tokens["access"])[0] == 401


def test_signing_key_is_never_a_shared_default(tmp_path: Path) -> None:
    key_file = tmp_path / "key"
    dev = Settings(_env_file=None, secret_key="change-me")  # type: ignore[call-arg]
    generated = resolve_secret_key(dev, key_file)
    assert len(generated) == 64
    assert resolve_secret_key(dev, key_file) == generated  # logins survive a restart

    # Requests that arrive together right after the first start all get the same key.
    with ThreadPoolExecutor(8) as pool:
        keys = pool.map(lambda _: resolve_secret_key(dev, tmp_path / "together"), range(40))
    assert len(set(keys)) == 1

    # Kept next to the database, which outlives a rebuilt container.
    on_disk = Settings(_env_file=None, sqlite_path=str(tmp_path / "app.db"))  # type: ignore[call-arg]
    assert resolve_secret_key(on_disk) == (tmp_path / ".secret_key").read_text()

    prod = Settings(_env_file=None, environment="production", secret_key=None)  # type: ignore[call-arg]
    with pytest.raises(RuntimeError):
        resolve_secret_key(prod, tmp_path / "other")
    real = Settings(_env_file=None, environment="production", secret_key="x" * 40)  # type: ignore[call-arg]
    assert resolve_secret_key(real) == "x" * 40
    with pytest.raises(ValueError):
        TokenManager(secret_key="short")


def test_everything_except_auth_and_health_needs_a_login() -> None:
    api = ApiHarness()
    open_paths = {
        "/health", "/api/v1/health", "/api/v1/meta", "/api/v1/auth/register",
        "/api/v1/auth/login", "/api/v1/auth/refresh", "/api/v1/auth/logout",
        "/api/v1/auth/code/verify", "/api/v1/auth/code/resend",
    }  # fmt: skip
    checked = 0
    for path, methods in api.app.openapi()["paths"].items():
        if path in open_paths:
            continue
        for method in methods:
            res = api.client.request(method.upper(), path.replace("{", "").replace("}", ""), json={})
            assert res.status_code == 401, f"{method} {path} answered {res.status_code}"
            checked += 1
    assert checked > 10


def test_demo_users_are_opt_in(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SCAMGUARD_SEED_DEMO_USERS", raising=False)
    repo = SqliteUserRepository(DatabaseManager(":memory:"), PasswordHasher(iterations=1_000))
    assert repo.get_by_email("elena.botnari@scamguard.md") is None


def test_accounts_from_before_keep_working_after_the_migration() -> None:
    db = DatabaseManager(":memory:")
    conn = db.connection
    conn.execute("CREATE TABLE schema_migrations (revision TEXT PRIMARY KEY, applied_at TEXT)")
    for path in sorted(MIGRATIONS_DIR.glob("000[1-8]_*.py")):
        spec = importlib.util.spec_from_file_location(path.stem, path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for statement in module.UPGRADE_SQL:
            conn.execute(statement)
        conn.execute("INSERT INTO schema_migrations VALUES (?, '')", (module.REVISION_ID,))
    hasher = PasswordHasher(iterations=1_000)
    old_hash = hasher.hash_password(PASSWORD).replace("pbkdf2-sha256", "argon2id-compat")
    conn.execute(
        "INSERT INTO users VALUES ('u1', 'old@example.com', 'Old Name', 'Org', 'journalist', ?, '2026-01-01')",
        (old_hash,),
    )
    conn.execute("INSERT INTO user_profiles VALUES ('u1', 'old.name', 'old@example.com', 0, '')")
    conn.execute(
        "INSERT INTO users VALUES ('u2', 'noprofile@example.com', 'N', 'O', 'admin', ?, '2026-01-01')",
        (old_hash,),
    )
    conn.commit()

    outbox = Outbox()
    auth = build_auth_service(db, email_sender=outbox)
    challenge = auth.login(LoginInputDto(identifier="old.name", password=PASSWORD))
    issued = auth.verify_code(
        VerifyCodeInputDto(challengeId=challenge.challenge_id, code=outbox.last_code())
    )
    assert issued.session.user.email == "old@example.com"
    assert auth.login(LoginInputDto(identifier="noprofile@example.com", password=PASSWORD))
    stored = conn.execute("SELECT password_hash FROM users WHERE id = 'u1'").fetchone()[0]
    assert stored.startswith("$pbkdf2-sha256$")  # upgraded on login
