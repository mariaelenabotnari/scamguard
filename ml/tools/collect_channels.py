"""Collects recent posts from public Telegram channels for ML training data (does not touch the app database).

Usage (use the backend venv, which has Telethon, and an already logged-in session, see docs/ml-data-collection.md):
    python ml/tools/collect_channels.py --channels ml/data/collection/channels.txt --days 180 --max-per-channel 2000

channels.txt: one channel per line:  @handle  group=mainstream|monitored|unknown   # comment
`group` is only a sampling note (where the channel came from). It is NEVER used as a label: every post is labelled on its own text.
Only public broadcast channels are collected. Output: ml/data/collection/raw/<handle>.jsonl (git-ignored), resumable and de-duplicated.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import re
import shutil
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from labels_io import RAW, ROOT, append_jsonl, read_jsonl  # noqa: E402

REPO = ROOT.parent
DEFAULT_SESSION = REPO / "backend" / "sessions" / "scamguard_collector"


def read_env(name: str) -> str | None:
    if os.environ.get(name):
        return os.environ[name]
    for env_file in (REPO / ".env", REPO / "backend" / ".env"):
        if env_file.exists():
            for line in env_file.read_text(encoding="utf-8").splitlines():
                m = re.match(rf"\s*{name}\s*=\s*(.*)\s*$", line)
                if m and m.group(1).strip():
                    return m.group(1).strip().strip("'\"")
    return None


def parse_channels(path: Path) -> list[tuple[str, str]]:
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#")[0].strip()
        if not line:
            continue
        handle = line.split()[0].lstrip("@")
        grp = re.search(r"group=(\w+)", line)
        out.append((handle, grp.group(1) if grp else "unknown"))
    return out


async def collect(handles: list[tuple[str, str]], days: int, max_per: int, session: Path, min_chars: int) -> None:
    from telethon import TelegramClient, errors
    from telethon.tl.types import Channel

    api_id, api_hash = read_env("TELEGRAM_API_ID"), read_env("TELEGRAM_API_HASH")
    if not api_id or not api_hash:
        sys.exit("TELEGRAM_API_ID / TELEGRAM_API_HASH not found in the environment or .env")
    # Copy the session so this tool never fights the running backend over the SQLite session file.
    tmp = RAW.parent / ".collector_session"
    RAW.mkdir(parents=True, exist_ok=True)
    src = Path(str(session) + ".session")
    if not src.exists():
        sys.exit(f"No logged-in session at {src}. Log in first (python -m app.cli telegram-login from backend/).")
    shutil.copyfile(src, str(tmp) + ".session")
    client = TelegramClient(str(tmp), int(api_id), api_hash)
    await client.connect()
    if not await client.is_user_authorized():
        sys.exit("Telegram session is not authorised. Log in again.")
    cutoff = datetime.now(UTC) - timedelta(days=days)
    try:
        for handle, grp in handles:
            out = RAW / f"{handle.lower()}.jsonl"
            have = {p["message_id"] for p in read_jsonl(out)}
            try:
                ent = await client.get_entity(handle)
            except Exception as exc:  # noqa: BLE001
                print(f"[skip] @{handle}: {exc}")
                continue
            if not (isinstance(ent, Channel) and ent.broadcast and getattr(ent, "username", None)):
                print(f"[skip] @{handle}: not a public broadcast channel")
                continue
            n = 0
            try:
                async for m in client.iter_messages(ent, limit=max_per, wait_time=1):
                    if m.date and m.date < cutoff:
                        break
                    text = (m.message or "").strip()
                    if len(text) < min_chars or m.id in have:
                        continue
                    fwd = getattr(m, "fwd_from", None)
                    append_jsonl(out, {
                        "uid": f"{handle.lower()}:{m.id}", "channel": handle.lower(), "group": grp, "message_id": m.id,
                        "date": m.date.astimezone(UTC).isoformat() if m.date else None, "text": text,
                        "views": getattr(m, "views", None), "forwards": getattr(m, "forwards", None),
                        "is_forward": bool(fwd), "link": f"https://t.me/{handle}/{m.id}",
                    })
                    n += 1
            except errors.FloodWaitError as exc:
                print(f"[flood] @{handle}: waiting {exc.seconds}s")
                await asyncio.sleep(exc.seconds + 1)
            print(f"@{handle}: +{n} new posts ({grp})")
    finally:
        await client.disconnect()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--channels", default=str(RAW.parent / "channels.txt"))
    ap.add_argument("--days", type=int, default=180)
    ap.add_argument("--max-per-channel", type=int, default=2000)
    ap.add_argument("--min-chars", type=int, default=25)
    ap.add_argument("--session", default=str(DEFAULT_SESSION))
    a = ap.parse_args()
    ch = Path(a.channels)
    if not ch.exists():
        sys.exit(f"Create {ch} first (copy ml/data/collection/channels.example.txt).")
    asyncio.run(collect(parse_channels(ch), a.days, a.max_per_channel, Path(a.session), a.min_chars))


if __name__ == "__main__":
    main()
