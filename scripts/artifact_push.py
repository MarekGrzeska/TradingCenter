# /// script
# requires-python = ">=3.12"
# dependencies = ["httpx>=0.27", "pyyaml>=6"]
# ///
"""Saves a file from this computer as a new artifact in production's store (`automations-artifact-import`).

    uv run --script scripts/artifact_push.py docs/strategie/analiza-us100-psv-2026-12-07.html [--collection psv-us100]

The file goes to the store as it is, never through a model's context. The kind comes from the extension (.html, .htm,
.md), the title from <title> or the first `# ` heading unless --title is given, the collection is `import` unless named.
Links and @import rules that load Google Fonts are taken out and listed, because the store refuses anything loaded from
the network and every page in docs/ carries them; the page then falls back to its other fonts. Nothing else is changed:
any other refusal is printed with its line and column, and no artifact is made. Address and token as skill_push.py.
`--house`: the .html file is only the inside of <body>, sent as `body_html` for the store to wrap in the house style."""

from __future__ import annotations

import argparse
import html
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from skill_push import Refused, call_tool, registration, token_headers

KINDS = {".html": "html", ".htm": "html", ".md": "markdown"}
DEFAULT_COLLECTION = "import"
GOOGLE_FONTS = r"(?:https?:)?//fonts\.(?:googleapis|gstatic)\.com"
_FONT_LINK = re.compile(rf"<link\b[^>]*\bhref\s*=\s*[\"']?{GOOGLE_FONTS}[^>]*>", re.IGNORECASE)
# The address is taken whole, quoted or inside url(): a Google Fonts address carries `;` itself (`wght@400;600`).
_FONT_IMPORT = re.compile(
    rf"@import\s+(?:url\(\s*)?([\"']?){GOOGLE_FONTS}[^\"')\s]*\1\s*\)?[^;]*;", re.IGNORECASE
)
_TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
_HEADING = re.compile(r"^#\s+(.+?)\s*#*\s*$", re.MULTILINE)


@dataclass(frozen=True)
class Prepared:
    kind: str
    title: str
    body: str
    removed: list[str]


def kind_of(path: Path) -> str:
    kind = KINDS.get(path.suffix.lower())
    if kind is None:
        raise Refused(f"{path.name}: only {', '.join(sorted(KINDS))} files become artifacts")
    return kind


def without_google_fonts(body: str) -> tuple[str, list[str]]:
    """`body` without the elements that load Google Fonts, and each one removed with its line. Newlines inside a removed
    element are kept, so a refusal's line still points at the same line of the file."""
    removed: list[str] = []

    def drop(match: re.Match[str]) -> str:
        line = body.count("\n", 0, match.start()) + 1
        removed.append(f"line {line}: {' '.join(match.group(0).split())}")
        return "\n" * match.group(0).count("\n")

    for pattern in (_FONT_LINK, _FONT_IMPORT):
        body = pattern.sub(drop, body)
    removed.sort(key=lambda entry: int(entry.split(":", 1)[0].removeprefix("line ")))
    return body, removed


def title_of(body: str, kind: str, path: Path) -> str:
    found = _TITLE.search(body) if kind == "html" else _HEADING.search(body)
    if found is None and kind == "html":
        found = re.search(r"<h1[^>]*>(.*?)</h1>", body, re.IGNORECASE | re.DOTALL)
    if found is None:
        return path.stem
    text = html.unescape(re.sub(r"<[^>]+>", "", found.group(1)))
    return " ".join(text.split()) or path.stem


def prepare(path: Path, title: str | None = None) -> Prepared:
    kind = kind_of(path)
    try:
        body = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise Refused(f"{path.name} is not UTF-8 text") from None
    removed: list[str] = []
    if kind == "html":
        body, removed = without_google_fonts(body)
    return Prepared(kind=kind, title=title or title_of(body, kind, path), body=body, removed=removed)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file", type=Path)
    parser.add_argument("--title")
    parser.add_argument("--collection", default=DEFAULT_COLLECTION)
    parser.add_argument("--summary", default="")
    parser.add_argument("--house", action="store_true", help="the .html file is the inside of <body>; wear the house style")
    parser.add_argument("--server", default="tc-automations", help="the registration in ~/.claude.json to use")
    args = parser.parse_args(argv)
    try:
        prepared = prepare(args.file, args.title)
        for line in prepared.removed:
            print(f"removed Google Fonts, {line}", file=sys.stderr)
        if args.house and prepared.kind != "html":
            raise Refused("--house wraps the inside of <body>: only an .html file takes it")
        url, helper = registration(args.server)
        saved = call_tool(
            url,
            token_headers(helper),
            "save_artifact",
            {
                "title": prepared.title,
                "kind": prepared.kind,
                "collection": args.collection,
                ("body_html" if args.house else "body"): prepared.body,
                "summary": args.summary,
            },
            f"{args.file.name}",
        )
    except (Refused, subprocess.CalledProcessError, OSError) as err:
        detail = err.stderr if isinstance(err, subprocess.CalledProcessError) else err
        print(f"artifact_push: {detail}", file=sys.stderr)
        return 1
    print(f"artifact {saved['id']}: {saved['title']} ({saved['size_bytes']} bytes, collection {args.collection})")
    print(f"tradingcenter://artifacts/{saved['id']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
