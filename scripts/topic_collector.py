"""READ-ONLY collector for the Fredtrading VIP forum topics. Logs what people post so we can measure it later.
It never trades and never touches the copy trader: it logs in as its own separate Telegram session.

  python scripts/topic_collector.py          list the forum groups/topics, then start logging the chosen ones
  python scripts/topic_collector.py --list   only list them and exit
  python scripts/topic_collector.py --backfill   read each chosen topic's whole history (oldest to newest) into data/topics_history.jsonl, then keep logging live
Chosen topics: any whose title contains one of WANT (below). Everything is appended to data/topics_log.jsonl.
"""
import asyncio
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOT = Path.home() / "Downloads" / "tg_bridge.py"
OUT = ROOT / "data" / "topics_log.jsonl"
GROUP_HINT = "fred"                                  # forum groups whose title contains this
WANT = ()                                            # topic titles containing these are logged (lower-case); empty = ALL topics
HIST = ROOT / "data" / "topics_history.jsonl"        # full back-history written by --backfill


def creds():
    src = BOT.read_text()
    return int(re.search(r"^API_ID\s*=\s*['\"]?(\d+)", src, re.M).group(1)), re.search(r"^API_HASH\s*=\s*['\"]([0-9a-fA-F]+)", src, re.M).group(1)


def topic_of(msg) -> int:
    rt = getattr(msg, "reply_to", None)
    if rt is not None and getattr(rt, "forum_topic", False):
        return rt.reply_to_top_id or rt.reply_to_msg_id or 1
    return 1                                           # the General topic


async def main(list_only: bool, backfill: bool = False):
    from telethon import TelegramClient, events
    from telethon.tl import functions
    api_id, api_hash = creds()
    (ROOT / "data").mkdir(exist_ok=True)
    client = TelegramClient(str(ROOT / "data" / "collector_session"), api_id, api_hash)
    await client.start()
    chosen: dict[int, dict[int, str]] = {}
    ents = {}
    print("\nForum groups this account can see:")
    async for d in client.iter_dialogs():
        ent = d.entity
        if not getattr(ent, "forum", False):
            continue
        res = await client(functions.channels.GetForumTopicsRequest(channel=ent, offset_date=0, offset_id=0, offset_topic=0, limit=100))
        topics = {t.id: t.title for t in res.topics}
        mine = GROUP_HINT in (d.name or "").lower()
        print(f"\n  {d.name}  (id {d.id}){'   <- watching matching topics' if mine else ''}")
        for tid, title in topics.items():
            pick = mine and (not WANT or any(w in title.lower() for w in WANT))
            print(f"     topic {tid}: {title}{'   [LOGGING]' if pick else ''}")
            if pick:
                chosen.setdefault(d.id, {})[tid] = title
                ents[d.id] = ent
    if list_only:
        return
    if not chosen:
        sys.exit("\nNo matching topics found. Run with --list and tell Claude what it shows.")
    ids = list(chosen)

    if backfill:
        seen = set()
        if HIST.exists():
            for ln in HIST.read_text().splitlines():
                try:
                    r = json.loads(ln)
                    seen.add((r["topic_id"], r["msg_id"]))
                except ValueError:
                    pass
        total = 0
        for cid, topics in chosen.items():
            for tid, title in topics.items():
                n = 0
                try:
                    async for m in client.iter_messages(ents[cid], reply_to=tid, reverse=True, wait_time=1):
                        if (tid, m.id) in seen or not (m.raw_text or "").strip():
                            continue
                        snd = m.sender
                        name = " ".join(x for x in (getattr(snd, "first_name", None), getattr(snd, "last_name", None)) if x) or getattr(snd, "title", "") or "?"
                        rec = {"time": m.date.isoformat(), "topic": title, "topic_id": tid, "msg_id": m.id, "reply_to": m.reply_to_msg_id,
                               "from_id": m.sender_id, "from": name, "text": m.raw_text or "", "has_media": bool(m.media)}
                        with open(HIST, "a") as f:
                            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                        n += 1
                        if n % 500 == 0:
                            print(f"   [{title}] {n} messages so far...", flush=True)
                except Exception as e:                 # a topic that can't be read must not stop the others
                    print(f"   [{title}] stopped early: {e!r}", flush=True)
                total += n
                print(f"  done: [{title}] {n} messages saved", flush=True)
        print(f"\nBackfill finished: {total} messages -> {HIST}", flush=True)

    @client.on(events.NewMessage(chats=ids))
    async def on_msg(ev):
        tid = topic_of(ev.message)
        titles = chosen.get(ev.chat_id) or chosen.get(-1000000000000 - ev.chat_id) or next(iter(chosen.values()))
        if tid not in titles:
            return
        sender = await ev.get_sender()
        name = " ".join(x for x in (getattr(sender, "first_name", None), getattr(sender, "last_name", None)) if x) or getattr(sender, "title", "") or "?"
        rec = {"time": ev.message.date.isoformat(), "topic": titles[tid], "topic_id": tid, "msg_id": ev.id, "reply_to": ev.message.reply_to_msg_id,
               "from_id": ev.sender_id, "from": name, "text": ev.raw_text or "", "has_media": bool(ev.message.media)}
        with open(OUT, "a") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(time.strftime("%H:%M:%S"), f"[{titles[tid]}] {name}: {(ev.raw_text or '')[:90]!r}", flush=True)

    print("\nLogging started (read-only). Ctrl+C to stop. File:", OUT, flush=True)
    await client.run_until_disconnected()


if __name__ == "__main__":
    try:
        asyncio.run(main("--list" in sys.argv, "--backfill" in sys.argv))
    except KeyboardInterrupt:
        print("stopped")
