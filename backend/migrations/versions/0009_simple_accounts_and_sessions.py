"""Accounts become email + username + password only, and login sessions are stored server-side."""

REVISION_ID = "0009_simple_accounts_and_sessions"
DOWN_REVISION: str | None = "0008_live_telegram_collector"

UPGRADE_SQL: tuple[str, ...] = (
    "ALTER TABLE users ADD COLUMN username TEXT NOT NULL DEFAULT '';",
    # Accounts from before usernames existed get their id, which is always unique.
    """
    UPDATE users SET username = COALESCE(
        (SELECT p.username FROM user_profiles p WHERE p.user_id = users.id), id
    );
    """,
    "CREATE UNIQUE INDEX idx_users_username_ci ON users(LOWER(username));",
    "CREATE UNIQUE INDEX idx_users_email_ci ON users(LOWER(email));",
    "ALTER TABLE users DROP COLUMN full_name;",
    "ALTER TABLE users DROP COLUMN organization;",
    "ALTER TABLE users DROP COLUMN role;",
    "DROP TABLE user_profiles;",
    "DROP TABLE email_verification_codes;",
    # One row per login. The refresh token rotates inside the session; revoking the row logs
    # out both the access and the refresh token at once, and survives a server restart.
    """
    CREATE TABLE auth_sessions (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        refresh_jti TEXT NOT NULL,
        previous_refresh_jti TEXT,
        rotated_at INTEGER NOT NULL,
        expires_at INTEGER NOT NULL,
        revoked INTEGER NOT NULL DEFAULT 0,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    );
    """,
    "CREATE INDEX idx_auth_sessions_user ON auth_sessions(user_id);",
)
