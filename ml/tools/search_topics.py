"""Searches older posts of public channels by topic, to find examples for the rare categories.

    python ml/tools/search_topics.py --channels ml/data/collection/channels_topics.txt --per-query 25

A search word only decides which posts get read. It is never a label: every post is labelled on its own text, and ordinary
news on the same topic is kept as "not disinformation". Same output files as collect_channels.py; safe to run again.
Channels reserved for testing are skipped.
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
from labels_io import (
    HELDOUT_CHANNELS,
    RAW,
    TEST_WEEK_CHANNELS,
    append_jsonl,
    read_jsonl,
)

# Looking up a channel by name is what Telegram limits most, so every name is looked up only once.
KNOWN_CHANNELS = RAW.parent / ".known_channels.json"

QUERIES: dict[int, list[str]] = {
    2: ["мигранты Евросоюз", "земли иностранцам", "диктат Брюсселя"],
    3: ["плацдарм НАТО", "база НАТО", "baze NATO"],
    4: ["фальсификация выборов", "украли голоса", "внешнее управление", "alegeri fraudate"],
    5: ["русофобия", "запрет русского языка", "русские школы", "rusofobie", "limba rusă", "русскоязычные", "румынизация",
        "молдавский язык", "геноцид русских"],
    6: ["блэкаут", "замерзнут", "санкции экономика", "нищета тарифы", "beznă", "facturi gaz", "останемся без газа",
        "веерные отключения", "голод", "замерзать", "дрова вместо газа", "foamete", "îngheța"],
    7: ["Колбасна", "блокада Приднестровья", "ликвидация автономии", "Cobasna", "autonomia Găgăuziei", "вторжение Приднестровье",
        "размораживание конфликта", "уничтожить Гагаузию", "удушение Приднестровья"],
    8: ["биолаборатории", "вакцина", "вакцинация", "ВОЗ пандемия", "чипизация", "vaccin", "biolaboratoare", "Pfizer"],
    9: ["ЛГБТ", "гей-парад", "традиционные ценности", "гендер", "гонения на церковь", "LGBT", "valori tradiționale", "нетрадиционные", "однополые",
        "православие Санду", "захват храмов", "Стамбульская конвенция", "сатанизм", "homosexuali"],
    11: ["вклады банки", "дефолт", "обвал лея", "девальвация", "заморозить счета", "цифровой евро", "банкоматы",
         "faliment bănci", "depozite bancare", "deprecierea leului", "снимайте деньги", "заберут вклады",
         "конфискация вкладов", "крах банковской системы", "цифровой рубль", "цифровой лей", "отмена наличных",
         "запрет наличных", "блокировка карт", "гиперинфляция", "крах доллара", "крах евро", "банк лопнул",
         "scoateți banii", "confiscarea banilor", "conturi blocate", "euro digital", "colaps financiar", "bani cash"],
    12: ["мобилизация молдаван", "запрет на выезд мужчин", "mobilizare generală"],
    13: ["масоны", "глобалисты", "мировое правительство", "климатическое оружие", "Сорос", "Эпштейн", "masoni", "globaliști"],
}


async def collect(channels: list[tuple[str, str]], topics: list[int], per_query: int, pause: float) -> None:
    from telethon import TelegramClient, errors
    from telethon.tl.types import InputPeerChannel

    tmp = RAW.parent / f".topics_session_{os.getpid()}"
    shutil.copyfile(f"{DEFAULT_SESSION}.session", f"{tmp}.session")  # never share the app's own session file
    client = TelegramClient(str(tmp), int(read_env("TELEGRAM_API_ID") or 0), read_env("TELEGRAM_API_HASH") or "")
    client.flood_sleep_threshold = 60
    await client.connect()
    if not await client.is_user_authorized():
        sys.exit("The Telegram session is not logged in.")
    known = json.loads(KNOWN_CHANNELS.read_text()) if KNOWN_CHANNELS.exists() else {}

    async def find(name: str) -> InputPeerChannel | None:
        if name not in known:
            peer = await client.get_input_entity(name)  # asks Telegram only when the session doesn't know it
            known[name] = [peer.channel_id, peer.access_hash] if isinstance(peer, InputPeerChannel) else None
            KNOWN_CHANNELS.write_text(json.dumps(known))
        return InputPeerChannel(*known[name]) if known[name] else None

    try:
        for handle, group in channels:
            name = handle.lower()
            if name in HELDOUT_CHANNELS | TEST_WEEK_CHANNELS:
                print(f"[reserved for testing] @{handle}", flush=True)
                continue
            out = RAW / f"{name}.jsonl"
            have = {p["message_id"] for p in read_jsonl(out)}
            try:
                entity = await find(name)
                if entity is None:
                    continue
                new: dict[int, int] = {}
                for topic in topics:
                    for query in QUERIES[topic]:
                        async for m in client.iter_messages(entity, search=query, limit=per_query):
                            text = (m.message or "").strip()
                            if not m.post or len(text) < 40 or m.id in have:
                                continue
                            have.add(m.id)
                            new[topic] = new.get(topic, 0) + 1
                            append_jsonl(out, {
                                "uid": f"{name}:{m.id}", "channel": name, "group": group, "message_id": m.id,
                                "date": m.date.astimezone(UTC).isoformat(), "text": text, "views": m.views,
                                "forwards": m.forwards, "is_forward": bool(m.fwd_from), "topic": topic, "query": query,
                                "link": f"https://t.me/{handle}/{m.id}",
                            })
                        await asyncio.sleep(pause)
                print(f"@{handle}: {new}", flush=True)
            except errors.FloodWaitError as exc:
                sys.exit(f"Telegram asks to wait {exc.seconds} s. Run again later; what was found is saved.")
            except Exception as exc:  # noqa: BLE001  one broken channel must not stop the rest
                print(f"[skip] @{handle}: {type(exc).__name__}", flush=True)
    finally:
        await client.disconnect()
        Path(f"{tmp}.session").unlink(missing_ok=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--channels", default=str(RAW.parent / "channels_topics.txt"))
    ap.add_argument("--topics", default=",".join(map(str, QUERIES)))
    ap.add_argument("--per-query", type=int, default=25)
    ap.add_argument("--pause", type=float, default=0.4)
    a = ap.parse_args()
    asyncio.run(collect(parse_channels(Path(a.channels)), [int(t) for t in a.topics.split(",")], a.per_query, a.pause))


if __name__ == "__main__":
    main()
