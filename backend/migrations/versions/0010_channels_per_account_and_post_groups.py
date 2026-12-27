"""Channels belong to accounts, and shared messages are stored as groups with a narrative label."""

REVISION_ID = "0010_channels_per_account_and_post_groups"
DOWN_REVISION: str | None = "0009_simple_accounts_and_sessions"

UPGRADE_SQL: tuple[str, ...] = (
    # A channel and its posts are stored once; each account has its own list of channels.
    """
    CREATE TABLE user_channels (
        user_id TEXT NOT NULL,
        channel_id TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'active',
        added_at TEXT NOT NULL,
        PRIMARY KEY (user_id, channel_id),
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
        FOREIGN KEY (channel_id) REFERENCES watchlist_channels(id) ON DELETE CASCADE
    );
    """,
    "CREATE INDEX idx_user_channels_channel ON user_channels(channel_id);",
    # Until now every account saw every channel, so nobody loses one.
    """
    INSERT INTO user_channels (user_id, channel_id, status, added_at)
    SELECT u.id, w.id, w.status, w.added_at FROM users u CROSS JOIN watchlist_channels w;
    """,
    "ALTER TABLE watchlist_channels DROP COLUMN added_by;",
    "ALTER TABLE watchlist_channels DROP COLUMN status;",
    """
    CREATE TABLE post_groups (
        id TEXT PRIMARY KEY,
        match_kind TEXT NOT NULL,
        average_similarity REAL NOT NULL,
        channels_count INTEGER NOT NULL,
        posts_count INTEGER NOT NULL,
        first_posted_at INTEGER NOT NULL,
        last_posted_at INTEGER NOT NULL,
        is_flagged INTEGER,
        flag_score REAL,
        narrative TEXT
    );
    """,
    "CREATE INDEX idx_post_groups_last ON post_groups(last_posted_at DESC);",
    """
    CREATE TABLE post_group_posts (
        group_id TEXT NOT NULL,
        message_id TEXT NOT NULL PRIMARY KEY,
        channel_id TEXT NOT NULL,
        posted_at INTEGER NOT NULL,
        similarity REAL NOT NULL,
        match_kind TEXT,
        FOREIGN KEY (group_id) REFERENCES post_groups(id) ON DELETE CASCADE
    );
    """,
    "CREATE INDEX idx_post_group_posts_group ON post_group_posts(group_id);",
    "CREATE INDEX idx_post_group_posts_channel ON post_group_posts(channel_id);",
    # One row per channel and day, so the history on the channel page is measured, not invented.
    """
    CREATE TABLE channel_risk (
        channel_id TEXT NOT NULL,
        day TEXT NOT NULL,
        score INTEGER NOT NULL,
        details TEXT NOT NULL,
        PRIMARY KEY (channel_id, day)
    );
    """,
    # Results of the slow models, reused as long as the text and the model stay the same.
    """
    CREATE TABLE text_embeddings (
        text_hash TEXT NOT NULL,
        model TEXT NOT NULL,
        vector BLOB NOT NULL,
        PRIMARY KEY (text_hash, model)
    );
    """,
    """
    CREATE TABLE text_labels (
        text_hash TEXT NOT NULL,
        model TEXT NOT NULL,
        probabilities TEXT NOT NULL,
        PRIMARY KEY (text_hash, model)
    );
    """,
    "DROP TABLE alerts;",
    """
    CREATE TABLE alerts (
        id TEXT PRIMARY KEY,
        group_id TEXT NOT NULL UNIQUE,
        severity TEXT NOT NULL,
        created_at TEXT NOT NULL
    );
    """,
    """
    CREATE TABLE dismissed_alerts (
        user_id TEXT NOT NULL,
        alert_id TEXT NOT NULL,
        PRIMARY KEY (user_id, alert_id),
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    );
    """,
    """
    CREATE TABLE analysis_runs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        engine TEXT NOT NULL,
        finished_at TEXT NOT NULL,
        posts_count INTEGER NOT NULL,
        groups_count INTEGER NOT NULL,
        flagged_count INTEGER NOT NULL
    );
    """,
    # Results of the first engine: everything is computed again by the new one.
    "DELETE FROM similarity_edges;",
    "DELETE FROM cluster_messages;",
    "DELETE FROM clusters;",
    "DELETE FROM narrative_predictions;",
    "DELETE FROM channel_scores;",
)
