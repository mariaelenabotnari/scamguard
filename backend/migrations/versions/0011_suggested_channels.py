"""Channels of the built-in list are collected for comparison without being on anyone's list."""

REVISION_ID = "0011_suggested_channels"
DOWN_REVISION: str | None = "0010_channels_per_account_and_post_groups"

UPGRADE_SQL: tuple[str, ...] = (
    "ALTER TABLE watchlist_channels ADD COLUMN in_directory INTEGER NOT NULL DEFAULT 0;",
)
