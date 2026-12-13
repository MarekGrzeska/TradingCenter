"""Wait for a company's earnings 8-K on SEC EDGAR and print the press release (exhibit 99.1) as text.

Stdlib only: `python3 poll.py --cik 789019 --name MSFT --out DIR`. EDGAR's "current filings" feed lists an 8-K
seconds after acceptance, which is within a minute or two of the company's own release.
"""

import argparse
import html
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

SEC = "https://www.sec.gov"
# EDGAR refuses requests without a declared User-Agent; it asks for a contact, not an account.
UA = "TradingCenter earnings poller research@tradingcenter.invalid"


def get(url: str, timeout: float = 8.0) -> tuple[int, str]:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Cache-Control": "no-cache"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:
        return 0, ""


def feed_url(cik: str, form: str = "8-K") -> str:
    return f"{SEC}/cgi-bin/browse-edgar?action=getcurrent&CIK={cik.zfill(10)}&type={form}&owner=include&count=10&output=atom"


def filing_indexes(feed: str) -> list[str]:
    return re.findall(r'<link[^>]+href="([^"]+-index\.html?)"', feed)


def to_text(page: str) -> str:
    page = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", "", page)
    page = re.sub(r"(?i)<br\s*/?>|</(p|div|tr|li|h\d)>", "\n", page)
    page = re.sub(r"(?i)</t[dh]>", " | ", page)
    text = html.unescape(re.sub(r"<[^>]+>", " ", page)).replace("\xa0", " ")
    lines = [re.sub(r"[ \t]+", " ", line).strip(" |") for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def exhibit(index_url: str) -> tuple[str, str]:
    """The press release document of a filing: exhibit 99.1 when it is labelled, else the largest htm."""
    _, index = get(index_url)
    rows = re.findall(r'(?is)<tr[^>]*>(.*?)</tr>', index)
    best = ""
    for row in rows:
        href = re.search(r'href="(/Archives/[^"]+\.html?)"', row)
        if not href:
            continue
        if re.search(r"EX-99\.?1|99\.1", row):
            best = href.group(1)
            break
        best = best or href.group(1)
    if not best:
        return "", ""
    _, doc = get(SEC + best)
    return SEC + best, to_text(doc)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cik", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--minutes", type=float, default=45)
    ap.add_argument("--interval", type=float, default=2.0)
    # A foreign private issuer (Arm) files its release as a 6-K, not an 8-K.
    ap.add_argument("--form", default="8-K")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    _, feed = get(feed_url(args.cik, args.form))
    seen = set(filing_indexes(feed))
    print(f"{args.name}: {len(seen)} {args.form} already in the current feed, waiting for a new one", flush=True)
    deadline = time.time() + args.minutes * 60
    last = time.time()
    while time.time() < deadline:
        status, feed = get(feed_url(args.cik, args.form))
        new = [i for i in filing_indexes(feed) if i not in seen] if status == 200 else []
        if new:
            when = datetime.now().strftime("%H:%M:%S")
            index = new[0] if new[0].startswith("http") else SEC + new[0]
            print(f"{args.name}: {args.form} SEEN at {when}: {index}", flush=True)
            for _ in range(20):
                url, text = exhibit(index)
                if len(text) > 2000:
                    break
                time.sleep(1)
            (args.out / f"{args.name}-release.txt").write_text(text)
            print(f"\n===== {args.name} PRESS RELEASE ({url}) =====\n{text[:30000]}")
            print(f"\nfull text: {args.out / (args.name + '-release.txt')}")
            return
        if time.time() - last > 60:
            print(f"{datetime.now().strftime('%H:%M:%S')} {args.name}: still waiting (status {status})", flush=True)
            last = time.time()
        time.sleep(args.interval)
    print(f"TIMEOUT: no new {args.form} for {args.name}", flush=True)
    sys.exit(2)


if __name__ == "__main__":
    main()
