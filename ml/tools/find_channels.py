"""Searches Telegram's public directory for channels matching names, and writes CANDIDATES for you to confirm.

    python ml/tools/find_channels.py --queries ml/data/collection/queries.txt

Matching a name is not proof of identity: clones and look-alikes are common. The output lists handle, title and
subscriber count so you can check each one (open t.me/<handle>) before copying it to channels.txt. Nothing is auto-added.
"""

from __future__ import annotations

import argparse
import asyncio
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from collect_channels import DEFAULT_SESSION, read_env  # noqa: E402
from labels_io import COLLECTION  # noqa: E402


async def search(queries: list[str], limit: int, session: Path) -> list[str]:
    from telethon import TelegramClient, functions
    from telethon.tl.types import Channel

    tmp = COLLECTION / ".finder_session"
    shutil.copyfile(str(session) + ".session", str(tmp) + ".session")
    client = TelegramClient(str(tmp), int(read_env("TELEGRAM_API_ID")), read_env("TELEGRAM_API_HASH"))
    await client.connect()
    out: list[str] = []
    try:
        for q in queries:
            out.append(f"\n# query: {q}")
            try:
                res = await client(functions.contacts.SearchRequest(q=q, limit=limit))
            except Exception as exc:  # noqa: BLE001
                out.append(f"#   error: {exc}")
                continue
            found = [c for c in res.chats if isinstance(c, Channel) and c.broadcast and c.username]
            if not found:
                out.append("#   (no public channel found)")
            for c in found:
                subs = getattr(c, "participants_count", None)
                out.append(f"# @{c.username:<28} {c.title[:50]!r:<54} subscribers={subs if subs is not None else '?'}")
            await asyncio.sleep(1.5)
    finally:
        await client.disconnect()
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--queries", default=str(COLLECTION / "queries.txt"))
    ap.add_argument("--limit", type=int, default=6)
    ap.add_argument("--out", default=str(COLLECTION / "candidates.txt"))
    a = ap.parse_args()
    qs = [l.split("#")[0].strip() for l in Path(a.queries).read_text(encoding="utf-8").splitlines() if l.split("#")[0].strip()]
    lines = asyncio.run(search(qs, a.limit, DEFAULT_SESSION))
    Path(a.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
