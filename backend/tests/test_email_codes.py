"""The code sent by email, the refresh cookie, and the SMTP sender."""

import smtplib
from email.message import EmailMessage
from typing import Any

import pytest

from app.core.errors import AppError
from app.services.email_code_service import MAX_ATTEMPTS, MAX_EMAILS
from app.services.email_sender import SmtpEmailSender
from tests.support import PASSWORD, ApiHarness, build_auth_service

GOOD = {"email": "maria@example.com", "username": "maria_e", "password": PASSWORD}
LOGIN = {"identifier": "maria_e", "password": PASSWORD}


def _post(api: ApiHarness, path: str, body: dict[str, str]) -> Any:
    return api.client.post(f"/api/v1/auth/{path}", json=body)


def _verify(api: ApiHarness, challenge: Any, code: str) -> Any:
    return _post(api, "code/verify", {"challengeId": challenge.json()["challengeId"], "code": code})


def _wrong(code: str) -> str:
    return f"{(int(code) + 1) % 1_000_000:06d}"


def _code(res: Any) -> str:
    return str(res.json()["error"]["code"])


def _make_older(api: ApiHarness, seconds: int) -> None:
    api.db.connection.execute(
        "UPDATE email_codes SET last_sent_at = last_sent_at - ?, expires_at = expires_at - ?",
        (seconds, seconds),
    )


def test_the_password_alone_never_opens_a_session() -> None:
    api = ApiHarness()
    api.register("maria_e")
    api.client.cookies.clear()
    res = _post(api, "login", LOGIN)
    assert res.status_code == 202
    assert set(res.json()) == {"challengeId", "email", "expiresInSeconds", "resendInSeconds"}
    assert res.json()["email"] == "m***@example.com"
    assert "set-cookie" not in res.headers
    assert api.outbox.sent[-1][0] == "maria_e@example.com"
    assert api.outbox.last_code() not in res.text


def test_an_account_exists_only_after_its_email_is_confirmed() -> None:
    api = ApiHarness()
    # Someone types an address that is not theirs, and never gets the code.
    _post(api, "register", {**GOOD, "username": "stranger"})
    assert _post(api, "login", {**LOGIN, "identifier": "stranger"}).status_code == 401
    # The owner can still register with it.
    mine = _post(api, "register", GOOD)
    assert mine.status_code == 202
    assert _verify(api, mine, api.outbox.last_code()).json()["user"]["username"] == "maria_e"


def test_a_name_taken_while_the_code_was_on_its_way_is_reported() -> None:
    api = ApiHarness()
    slow = _post(api, "register", GOOD)
    slow_code = api.outbox.last_code()
    fast = _post(api, "register", {**GOOD, "email": "other@example.com"})
    assert _verify(api, fast, api.outbox.last_code()).status_code == 200
    res = _verify(api, slow, slow_code)
    assert res.status_code == 409
    assert set(res.json()["error"]["details"]["fields"]) == {"username"}


def test_a_code_works_once_and_spaces_are_fine() -> None:
    api = ApiHarness()
    challenge = _post(api, "register", GOOD)
    code = api.outbox.last_code()
    assert _verify(api, challenge, f" {code[:3]} {code[3:]} ").status_code == 200
    again = _verify(api, challenge, code)
    assert again.status_code == 400 and _code(again) == "CODE_EXPIRED"


def test_a_code_only_fits_its_own_login() -> None:
    api = ApiHarness()
    _post(api, "register", GOOD)
    first_code = api.outbox.last_code()
    other = _post(api, "register", {**GOOD, "email": "other@example.com", "username": "other"})
    if first_code != api.outbox.last_code():
        assert _code(_verify(api, other, first_code)) == "INVALID_CODE"


def test_after_five_wrong_tries_even_the_right_code_is_refused() -> None:
    api = ApiHarness()
    challenge = _post(api, "register", GOOD)
    code = api.outbox.last_code()
    answers = [_verify(api, challenge, _wrong(code)) for _ in range(MAX_ATTEMPTS)]
    assert [_code(a) for a in answers] == ["INVALID_CODE"] * (MAX_ATTEMPTS - 1) + ["CODE_EXPIRED"]
    assert "1 try left" in answers[-2].json()["error"]["message"]
    assert _code(_verify(api, challenge, code)) == "CODE_EXPIRED"
    # A new email doesn't buy more tries either.
    _make_older(api, 61)
    res = _post(api, "code/resend", {"challengeId": challenge.json()["challengeId"]})
    assert _code(res) == "CODE_EXPIRED"


def test_an_old_code_is_refused() -> None:
    api = ApiHarness()
    challenge = _post(api, "register", GOOD)
    _make_older(api, 10 * 60 + 1)
    assert _code(_verify(api, challenge, api.outbox.last_code())) == "CODE_EXPIRED"


def test_a_new_code_replaces_the_old_one_after_a_minute() -> None:
    api = ApiHarness()
    challenge = _post(api, "register", GOOD)
    old = api.outbox.last_code()
    body = {"challengeId": challenge.json()["challengeId"]}
    early = _post(api, "code/resend", body)
    assert early.status_code == 429
    assert 0 < early.json()["error"]["details"]["retryAfterSeconds"] <= 60
    assert len(api.outbox.sent) == 1

    _make_older(api, 61)
    assert _post(api, "code/resend", body).status_code == 202
    new = api.outbox.last_code()
    if new != old:
        assert _code(_verify(api, challenge, old)) == "INVALID_CODE"
    assert _verify(api, challenge, new).status_code == 200


def test_one_address_gets_only_a_few_emails() -> None:
    api = ApiHarness()
    for _ in range(MAX_EMAILS):
        assert _post(api, "register", GOOD).status_code == 202
    assert _post(api, "register", GOOD).status_code == 429
    assert len(api.outbox.sent) == MAX_EMAILS
    _make_older(api, 15 * 60 + 1)
    assert _post(api, "register", GOOD).status_code == 202


def test_only_hashes_of_the_code_and_password_are_stored() -> None:
    api = ApiHarness()
    _post(api, "register", GOOD)
    row = tuple(api.db.connection.execute("SELECT * FROM email_codes").fetchone())
    assert api.outbox.last_code() not in row and PASSWORD not in row


def test_a_failed_email_is_reported_and_leaves_nothing_behind() -> None:
    api = ApiHarness()
    api.auth = build_auth_service(api.db, email_sender=SmtpEmailSender(host=None))
    res = _post(api, "register", GOOD)
    assert res.status_code == 503 and _code(res) == "EMAIL_NOT_CONFIGURED"
    assert api.db.connection.execute("SELECT COUNT(*) FROM email_codes").fetchone()[0] == 0


def test_the_refresh_token_is_only_in_a_protected_cookie() -> None:
    api = ApiHarness()
    res = _verify(api, _post(api, "register", GOOD), api.outbox.last_code())
    cookie = res.headers["set-cookie"].lower()
    for part in ("httponly", "samesite=strict", "path=/api/v1/auth"):
        assert part in cookie
    assert "max-age" not in cookie and "expires" not in cookie  # gone when the browser closes
    assert res.cookies["scamguard_refresh"] not in res.text

    renewed = api.client.post("/api/v1/auth/refresh")
    assert renewed.status_code == 200 and set(renewed.json()) == {"accessToken", "user"}


def test_logout_works_with_only_the_cookie_and_removes_it() -> None:
    api = ApiHarness()
    user = api.register("maria_e")
    assert api.client.post("/api/v1/auth/logout").status_code == 200
    assert "scamguard_refresh" not in api.client.cookies
    assert api.client.get("/api/v1/auth/me", headers=user).status_code == 401
    assert api.client.post("/api/v1/auth/refresh").status_code == 401


class _Server:
    """Stands in for smtplib.SMTP and records what the sender did, in order."""

    offers_tls = True
    fails = False
    log: list[str]
    message: EmailMessage

    def __init__(self, host: str, port: int, timeout: float) -> None:
        if self.fails:
            raise ConnectionRefusedError
        type(self).log = [f"connect {host}:{port}"]

    def __enter__(self) -> "_Server":
        return self

    def __exit__(self, *_: object) -> None: ...

    def close(self) -> None:
        self.log.append("close")

    def ehlo(self) -> None: ...

    def has_extn(self, name: str) -> bool:
        return self.offers_tls

    def starttls(self, context: object) -> None:
        self.log.append("tls")

    def login(self, username: str, password: str) -> None:
        self.log.append(f"login {username}")

    def send_message(self, message: EmailMessage) -> None:
        self.log.append("send")
        type(self).message = message


def test_smtp_encrypts_before_logging_in(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(smtplib, "SMTP", _Server)
    SmtpEmailSender("mail.example.com", 587, "app@example.com", "pw").send(
        "maria@example.com", "Hi", "Code 123456"
    )
    assert _Server.log == ["connect mail.example.com:587", "tls", "login app@example.com", "send"]
    assert _Server.message["From"] == "app@example.com"
    assert _Server.message["To"] == "maria@example.com"


def test_smtp_never_sends_a_password_unencrypted(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(smtplib, "SMTP", _Server)
    monkeypatch.setattr(_Server, "offers_tls", False)
    with pytest.raises(AppError) as refused:
        SmtpEmailSender("mail.example.com", 587, "app@example.com", "pw").send("a@b.md", "s", "t")
    assert refused.value.code == "EMAIL_NOT_SENT"
    assert _Server.log == ["connect mail.example.com:587", "close"]

    SmtpEmailSender("mailpit").send("a@b.md", "s", "t")  # a local test inbox has no password
    assert _Server.log == ["connect mailpit:587", "send"]


def test_unreachable_mail_server_gives_a_clear_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(smtplib, "SMTP", _Server)
    monkeypatch.setattr(_Server, "fails", True)
    with pytest.raises(AppError) as failed:
        SmtpEmailSender("mail.example.com").send("a@b.md", "s", "t")
    assert failed.value.status_code == 503
