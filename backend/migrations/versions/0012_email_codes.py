"""Every login and every new account is confirmed with a code sent by email."""

REVISION_ID = "0012_email_codes"
DOWN_REVISION: str | None = "0011_suggested_channels"

UPGRADE_SQL: tuple[str, ...] = (
    # One row per login or registration that waits for its code. A registration has no user_id:
    # the account is only created, from the username and password_hash here, once the code is right.
    """
    CREATE TABLE email_codes (
        id TEXT PRIMARY KEY,
        user_id TEXT,
        email TEXT NOT NULL,
        username TEXT,
        password_hash TEXT,
        code_hash TEXT NOT NULL,
        attempts INTEGER NOT NULL DEFAULT 0,
        sends INTEGER NOT NULL DEFAULT 1,
        last_sent_at INTEGER NOT NULL,
        expires_at INTEGER NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    );
    """,
    "CREATE INDEX idx_email_codes_email ON email_codes(email);",
)
