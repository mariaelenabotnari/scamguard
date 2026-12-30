"""Posts that no other channel repeated, each with its own label."""

REVISION_ID = "0013_single_posts"
DOWN_REVISION: str | None = "0012_email_codes"

UPGRADE_SQL: tuple[str, ...] = (
    # Computed by the analysis, like post_groups. is_flagged is empty until the post is checked.
    """
    CREATE TABLE single_posts (
        message_id TEXT PRIMARY KEY,
        channel_id TEXT NOT NULL,
        posted_at INTEGER NOT NULL,
        text_hash TEXT NOT NULL,
        is_flagged INTEGER,
        flag_score REAL,
        narrative TEXT,
        FOREIGN KEY (message_id) REFERENCES messages(id) ON DELETE CASCADE
    );
    """,
    "CREATE INDEX idx_single_posts_time ON single_posts(posted_at);",
    "CREATE INDEX idx_single_posts_hash ON single_posts(text_hash);",
)
