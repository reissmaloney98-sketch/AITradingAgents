"""Reads public Telegram channels through their public web page (https://t.me/s/<channel>).
No Telegram login, no session file, works 24/7. Only public channels can be read this way."""
import html
import json
import re
import ssl
import time
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15"


@dataclass
class NewsItem:
    id: str            # "<channel>/<post number>"
    channel: str
    posted: float      # unix time
    text: str

    @property
    def age_min(self) -> float:
        return (time.time() - self.posted) / 60


_BLOCK = re.compile(r'<div class="tgme_widget_message[^"]*"[^>]*data-post="([^"]+)"(.*?)(?=<div class="tgme_widget_message_wrap|\Z)', re.S)
_TEXT = re.compile(r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', re.S)
_TIME = re.compile(r'<time[^>]*datetime="([^"]+)"')


def clean(fragment: str) -> str:
    t = re.sub(r"<br\s*/?>", "\n", fragment)
    t = re.sub(r"<[^>]+>", "", t)
    return re.sub(r"[ \t]+", " ", html.unescape(t)).strip()


def parse_page(page: str) -> list[NewsItem]:
    out = []
    for post, body in _BLOCK.findall(page):
        tm, tx = _TIME.search(body), _TEXT.search(body)
        if not tm or not tx:
            continue                                    # photo/video without caption, service message
        text = clean(tx.group(1))
        if len(text) < 12:
            continue
        try:
            ts = datetime.fromisoformat(tm.group(1)).timestamp()
        except ValueError:
            continue
        out.append(NewsItem(post, post.split("/")[0], ts, text[:2000]))
    return out


def _ssl_context():
    """Certificates that work on a Mac: the Mac's own keychain (truststore) first, then certifi, then Python's default."""
    try:
        import truststore
        return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except Exception:
        pass
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


_CTX = None


def fetch(channel: str, timeout: float = 15.0) -> list[NewsItem]:
    global _CTX
    _CTX = _CTX or _ssl_context()
    req = urllib.request.Request(f"https://t.me/s/{channel}", headers={"User-Agent": UA, "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=timeout, context=_CTX) as r:
        return parse_page(r.read().decode("utf-8", "ignore"))


class SeenStore:
    """Remembers which posts were already handled, so a restart never re-trades old news."""

    def __init__(self, path: Path):
        self.path = path
        try:
            self.ids = set(json.loads(path.read_text()))
        except (OSError, ValueError):
            self.ids = set()
        self.fresh = not path.exists()

    def add(self, item_id: str) -> None:
        self.ids.add(item_id)
        keep = sorted(self.ids, key=lambda x: int(x.rsplit("/", 1)[-1]) if x.rsplit("/", 1)[-1].isdigit() else 0)[-3000:]
        self.ids = set(keep)
        self.path.write_text(json.dumps(keep))
