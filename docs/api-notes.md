# API notes

All paths start with `/api/v1`. Every request outside `/auth` needs `Authorization: Bearer <access token>`.
Errors look like `{"error": {"code", "message", "details"}}`; `message` can be shown to the user.

## Accounts

| Request | What it does |
|---|---|
| `POST /auth/register` | `email`, `username`, `password`. Both names must be unused, upper and lower case count as the same. Emails a code; the account is created once the code is entered. |
| `POST /auth/login` | `identifier` (email or username) and `password`. Emails a code. |
| `POST /auth/code/verify` | `challengeId` (from register or login) and `code`. Starts the session. |
| `POST /auth/code/resend` | `challengeId`. Emails a new code, at most once a minute; the old one stops working. |
| `POST /auth/refresh` | Swaps the refresh cookie for a new one and returns a new access token. Each refresh token works once; using an old one again ends the session. |
| `POST /auth/logout` | Ends the session and removes the cookie. |
| `GET /auth/me` | The signed-in account. |

A code has 6 digits and works once, for 10 minutes and 5 tries. One address gets at most 5 emails in 15 minutes, not counting codes that were used. Only a keyed hash of the code is stored.

Access tokens last 30 minutes, refresh tokens 7 days (`ACCESS_TOKEN_EXPIRE_MINUTES`, `REFRESH_TOKEN_EXPIRE_DAYS`).
The access token is kept only in the page's memory. The refresh token is in an `HttpOnly`, `SameSite=Strict` cookie that scripts can't read; with `ENVIRONMENT=production` it is also sent only over HTTPS.
The browser tab stays signed in until it is closed. Opening the site again starts at the register page.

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
| `GET /groups` | Messages posted by several channels, at least one of them on your list. Filters: a period (below), `channels` (comma-separated ids), `narrative`, `flagged`, `q`. |
| `GET /groups/{id}` | Every post of one message with the words that differ from the first post. |
| `GET /single-posts` | Posts that no other collected channel repeated, newest first, from your channels and the built-in list. Filters: a period, `channels`, `followed`, `narrative`, `flagged`, `q`; `page` and `perPage` (up to 100). |
| `GET /suggestions` | Channels not on your list that posted at least two of the same messages as yours in the chosen period, and how far the download of the built-in list is. |
| `GET /narratives` | Narrative keys and names. |
| `GET /alerts` | Possible disinformation posted by several channels, newest first. Shown as notifications under the bell. |
| `POST /alerts/{id}/dismiss`, `POST /alerts/dismiss-all` | Deletes one or all notifications, for this account only. |
| `GET /search?q=` | Your channels, their posts and shared messages. |
| `GET /analysis/status` | Whether posts are being compared now, and whether a narrative model is installed. |
| `GET /export/download?scope=groups\|channels&format=csv\|json` | Downloads a file; `GET /export/quota` tells how many are left today. |

A period is either `days` (1 to 365, back from now) or `from` and `to` as dates like `2026-12-01`: whole days in Chisinau time, both included, and either one can be left out. Dates win over `days`; without any of them it is all time. A message belongs to the period when at least one of its posts does.

Single posts are checked after the repeated messages, in small parts: first the channels people follow, then the built-in list. `unchecked` says how many are left and `checking` whether that is happening now. Posts with fewer than 40 characters are left out, because the model guesses on them. Single posts don't change the risk score and don't raise alerts.

A group shows **all** channels that posted the message, including channels only other accounts follow. Those have `followed: false` and cannot be opened.

`label.status` is `possible_narrative`, `no_narrative` or `not_checked` (no model installed). The app shows `possible_narrative` as "Possible disinformation". It never says that a message is false.

The frontend tests use recorded answers in `frontend/src/test/api-responses.json`. A backend test fails when the API no longer matches them. To record again: `RECORD_API_RESPONSES=1 python -m pytest tests/test_frontend_contract.py` in `backend/`.
