"""Wait for today's FOMC statement on federalreserve.gov and print it beside the previous one.

Stdlib only, so it runs with any python3: `python3 poll.py [--date YYYYMMDD] [--out DIR]`.
"""

import argparse
import difflib
import html
import json
import random
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

FED = "https://www.federalreserve.gov"
CALENDAR = f"{FED}/monetarypolicy/fomccalendars.htm"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) Safari/537.36"


def get(url: str, timeout: float = 5.0) -> tuple[int, bytes]:
    # Cloudflare ignores the query string here, so the buster only helps when a cache in between does not.
    busted = f"{url}{'&' if '?' in url else '?'}_={time.time_ns()}"
    req = urllib.request.Request(busted, headers={"User-Agent": UA, "Cache-Control": "no-cache", "Pragma": "no-cache"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b""
    except Exception:
        return 0, b""


class _Paragraphs(HTMLParser):
    """The <p> texts inside <div id="article">, from the vote line to before "For media inquiries"."""

    def __init__(self) -> None:
        super().__init__()
        self.in_article = False
        self.depth = 0
        self.in_p = False
        self.buf: list[str] = []
        self.paragraphs: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "div":
            if self.in_article:
                self.depth += 1
            elif dict(attrs).get("id") == "article":
                self.in_article, self.depth = True, 1
        elif tag == "p" and self.in_article:
            self.in_p, self.buf = True, []

    def handle_endtag(self, tag):
        if tag == "div" and self.in_article:
            self.depth -= 1
            if self.depth == 0:
                self.in_article = False
        elif tag == "p" and self.in_p:
            self.in_p = False
            text = re.sub(r"\s+", " ", "".join(self.buf)).strip()
            if text:
                self.paragraphs.append(text)

    def handle_data(self, data):
        if self.in_p:
            self.buf.append(data)


def statement_text(page: bytes) -> str:
    parser = _Paragraphs()
    parser.feed(page.decode("utf-8", "replace"))
    body = []
    for p in parser.paragraphs:
        if p.startswith("For media inquiries") or p.startswith("Implementation Note"):
            break
        if p.startswith("For release at") or re.fullmatch(r"\w+ \d{1,2}, \d{4}", p):
            continue
        body.append(html.unescape(p))
    return "\n\n".join(body)


def previous_meeting(date: str) -> str | None:
    status, page = get(CALENDAR, timeout=15)
    if status != 200:
        return None
    dates = sorted(set(re.findall(r"monetary(\d{8})a\.htm", page.decode("utf-8", "replace"))))
    earlier = [d for d in dates if d < date]
    return earlier[-1] if earlier else None


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.;:])(?<!\s[A-Z]\.)\s+", text) if s.strip()]


def wait_for_release(date: str, deadline: float, interval: float) -> tuple[str, str]:
    """Poll four doors at once; whichever shows the release first wins. Returns (source, when)."""
    marker = f"monetary{date}a"
    doors = {
        "html": (f"{FED}/newsevents/pressreleases/{marker}.htm", lambda s, b: s == 200),
        "pdf": (f"{FED}/monetarypolicy/files/{marker}1.pdf", lambda s, b: s == 200),
        "rss": (f"{FED}/feeds/press_monetary.xml", lambda s, b: marker.encode() in b),
        "json": (f"{FED}/json/ne-press.json", lambda s, b: marker.encode() in b),
    }
    found = threading.Event()
    winner: list[str] = []
    attempts = {name: 0 for name in doors}

    def watch(name, url, hit):
        while not found.is_set() and time.time() < deadline:
            status, body = get(url)
            attempts[name] += 1
            if hit(status, body) and not found.is_set():
                winner.append(name)
                found.set()
                return
            time.sleep(interval * random.uniform(0.8, 1.2))

    threads = [threading.Thread(target=watch, args=(n, u, h), daemon=True) for n, (u, h) in doors.items()]
    for t in threads:
        t.start()
    last_report = time.time()
    while not found.wait(1):
        if time.time() >= deadline:
            print(f"TIMEOUT: no release by {datetime.fromtimestamp(deadline).isoformat()} (attempts {attempts})", flush=True)
            sys.exit(2)
        if time.time() - last_report > 60:
            print(f"{datetime.now().strftime('%H:%M:%S')} still waiting, attempts {attempts}", flush=True)
            last_report = time.time()
    return winner[0], datetime.now().strftime("%H:%M:%S.%f")[:-3]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=datetime.now(timezone.utc).strftime("%Y%m%d"))
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--minutes", type=float, default=40, help="give up after this long")
    ap.add_argument("--interval", type=float, default=1.5, help="seconds between requests per door")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    prev = previous_meeting(args.date)
    prev_text = ""
    if prev:
        status, page = get(f"{FED}/newsevents/pressreleases/monetary{prev}a.htm", timeout=15)
        prev_text = statement_text(page) if status == 200 else ""
        (args.out / f"statement-{prev}.txt").write_text(prev_text)
    print(f"previous statement: {prev or 'unknown'} ({len(prev_text)} chars); polling for {args.date}", flush=True)

    source, when = wait_for_release(args.date, time.time() + args.minutes * 60, args.interval)
    print(f"RELEASE SEEN via {source} at {when}", flush=True)

    url = f"{FED}/newsevents/pressreleases/monetary{args.date}a.htm"
    text = ""
    for _ in range(60):
        status, page = get(url)
        if status == 200 and (text := statement_text(page)):
            (args.out / f"statement-{args.date}.html").write_bytes(page)
            break
        time.sleep(0.5)
    if not text:
        print(f"HTML not readable yet; the PDF is {FED}/monetarypolicy/files/monetary{args.date}a1.pdf", flush=True)
        sys.exit(3)
    (args.out / f"statement-{args.date}.txt").write_text(text)

    diff = [
        line
        for line in difflib.unified_diff(sentences(prev_text), sentences(text), lineterm="", n=0)
        if line[:1] in "+-" and not line.startswith(("+++", "---"))
    ]
    (args.out / "diff.txt").write_text("\n".join(diff))
    (args.out / "meta.json").write_text(json.dumps({"date": args.date, "previous": prev, "source": source, "seen_at": when, "url": url}))

    print(f"\n===== STATEMENT {args.date} ({url}) =====\n{text}")
    print(f"\n===== CHANGES AGAINST {prev} (sentence level; - removed, + added) =====")
    print("\n".join(diff) or "(no previous statement to compare)")
    print(f"\nfiles in {args.out}")


if __name__ == "__main__":
    main()
