"""Downloads the older posts of public channels, page by page back in time, to find examples for the rare categories.

    python ml/tools/collect_history.py --channels ml/data/collection/channels_history.txt --pages 100

A page is 100 posts and every channel gets `--pages` pages per run. Each run goes on where the last one stopped. Posts are
kept apart in ml/data/collection/history/ (git-ignored); only the ones chosen for reading move to raw/. Coming from a
channel is never a label. Channels reserved for testing are skipped.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import shutil
import sys
from datetime import UTC
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from collect_channels import DEFAULT_SESSION, parse_channels, read_env
from labels_io import COLLECTION, HELDOUT_CHANNELS, TEST_WEEK_CHANNELS, append_jsonl
from search_topics import KNOWN_CHANNELS

HISTORY = COLLECTION / "history"
POSITIONS = HISTORY / ".positions.json"
PAGE = 100
MIN_CHARS = 60


async def collect(channels: list[tuple[str, str]], pages: int, pause: float, stop_after: float) -> None:
    from telethon import TelegramClient, errors
    from telethon.tl.types import InputPeerChannel

    HISTORY.mkdir(parents=True, exist_ok=True)
    known = json.loads(KNOWN_CHANNELS.read_text()) if KNOWN_CHANNELS.exists() else {}
    # The id of the oldest post seen per channel; 0 once the first post was reached.
    positions = json.loads(POSITIONS.read_text()) if POSITIONS.exists() else {}
    tmp = COLLECTION / f".topics_session_{os.getpid()}"
    shutil.copyfile(f"{DEFAULT_SESSION}.session", f"{tmp}.session")  # never share the app's own session file
    client = TelegramClient(str(tmp), int(read_env("TELEGRAM_API_ID") or 0), read_env("TELEGRAM_API_HASH") or "")
    client.flood_sleep_threshold = 60
    end = asyncio.get_running_loop().time() + stop_after * 60
    await client.connect()
    if not await client.is_user_authorized():
        sys.exit("The Telegram session is not logged in.")
    try:
        for handle, group in channels:
            name = handle.lower()
            if name in HELDOUT_CHANNELS | TEST_WEEK_CHANNELS or positions.get(name) == 0:
                continue
            kept, oldest = 0, ""
            try:
                if name not in known:
                    peer = await client.get_input_entity(name)
                    known[name] = [peer.channel_id, peer.access_hash] if isinstance(peer, InputPeerChannel) else None
                    KNOWN_CHANNELS.write_text(json.dumps(known))
                if known[name] is None:
                    continue
                for _ in range(pages):
                    if asyncio.get_running_loop().time() > end:
                        print("Time is up; the next run goes on from here.", flush=True)
                        return
                    page = await client.get_messages(InputPeerChannel(*known[name]), limit=PAGE, offset_id=positions.get(name, 0))
                    for m in page:
                        text = (m.message or "").strip()
                        if m.post and len(text) >= MIN_CHARS:
                            kept += 1
                            oldest = m.date.astimezone(UTC).isoformat()
                            append_jsonl(HISTORY / f"{name}.jsonl", {
                                "uid": f"{name}:{m.id}", "channel": name, "group": group, "message_id": m.id, "date": oldest,
                                "text": text, "views": m.views, "forwards": m.forwards, "is_forward": bool(m.fwd_from),
                                "link": f"https://t.me/{handle}/{m.id}",
                            })
                    positions[name] = page[-1].id if len(page) == PAGE else 0
                    POSITIONS.write_text(json.dumps(positions))
                    if positions[name] == 0:
                        break
                    await asyncio.sleep(pause)
                print(f"@{handle}: +{kept}, back to {oldest[:10]}{' (first post)' if positions[name] == 0 else ''}", flush=True)
            except errors.FloodWaitError as exc:
                print(f"[limit] @{handle}: {kept} kept, {type(exc).__name__} {exc.seconds} s", flush=True)
                if name in known:  # reading is limited too, so nothing else will work now
                    return
            except Exception as exc:  # noqa: BLE001  one broken channel must not stop the rest
                print(f"[skip] @{handle}: {type(exc).__name__}", flush=True)
    finally:
        await client.disconnect()
        Path(f"{tmp}.session").unlink(missing_ok=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--channels", default=str(COLLECTION / "channels_history.txt"))
    ap.add_argument("--pages", type=int, default=100)
    ap.add_argument("--pause", type=float, default=1.0)
    ap.add_argument("--minutes", type=float, default=60, help="stop after this long")
    a = ap.parse_args()
    asyncio.run(collect(parse_channels(Path(a.channels)), a.pages, a.pause, a.minutes))


if __name__ == "__main__":
    main()
