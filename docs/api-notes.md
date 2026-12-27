# API notes

All paths start with `/api/v1`. Every request except register, login and refresh needs `Authorization: Bearer <access token>`.
Errors look like `{"error": {"code", "message", "details"}}`; `message` can be shown to the user.

## Accounts

| Request | What it does |
|---|---|
| `POST /auth/register` | `email`, `username`, `password`. Both names must be unused, upper and lower case count as the same. |
| `POST /auth/login` | `identifier` (email or username) and `password`. |
| `POST /auth/refresh` | Swaps a refresh token for a new pair. Each refresh token works once; using an old one again ends the session. |
| `POST /auth/logout` | Ends the session. |

Access tokens last 30 minutes, refresh tokens 7 days (`ACCESS_TOKEN_EXPIRE_MINUTES`, `REFRESH_TOKEN_EXPIRE_DAYS`).
The browser keeps the session until the tab is closed. Opening the site again starts at the register page.
Email addresses are checked for format only: no message is sent, so owning the address is not proven.

## Channels of the signed-in account

| Request | What it does |
|---|---|
| `GET /watchlist` | Channels with their risk score and daily history. |
| `POST /watchlist` | Adds a public channel (`@name` or link) and downloads up to 30 days of posts. |
| `GET /watchlist/{id}` | One channel: where its score comes from, which channels post the same, its shared messages. |
| `POST /watchlist/{id}/toggle` | Pause or resume downloading for this account. |
| `DELETE /watchlist/{id}` | Removes it from this account's list. Other accounts keep it. |
| `POST /collector/run` | Downloads new posts of this account's active channels. |

## Shared messages

| Request | What it does |
|---|---|
| `GET /groups` | Messages posted by several channels, at least one of them on your list. Filters: `days`, `channels` (comma-separated ids), `narrative`, `flagged`, `q`. |
| `GET /groups/{id}` | Every post of one message with the words that differ from the first post. |
| `GET /suggestions?days=` | Channels not on your list that posted at least two of the same messages as yours, and how far the download of the built-in list is. |
| `GET /narratives` | Narrative keys and names. |
| `GET /alerts` | Possible disinformation posted by several channels, newest first. Shown as notifications under the bell. |
| `POST /alerts/{id}/dismiss`, `POST /alerts/dismiss-all` | Deletes one or all notifications, for this account only. |
| `GET /search?q=` | Your channels, their posts and shared messages. |
| `GET /analysis/status` | Whether posts are being compared now, and whether a narrative model is installed. |
| `GET /export/download?scope=groups\|channels&format=csv\|json` | Downloads a file; `GET /export/quota` tells how many are left today. |

A group shows **all** channels that posted the message, including channels only other accounts follow. Those have `followed: false` and cannot be opened.

`label.status` is `possible_narrative`, `no_narrative` or `not_checked` (no model installed). The app shows `possible_narrative` as "Possible disinformation". It never says that a message is false.

The frontend tests use recorded answers in `frontend/src/test/api-responses.json`. A backend test fails when the API no longer matches them. To record again: `RECORD_API_RESPONSES=1 python -m pytest tests/test_frontend_contract.py` in `backend/`.
