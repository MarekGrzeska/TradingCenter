"""A page put together by the store: a named style, the body a model wrote, and each `@@FIGn@@` replaced by its figure
drawn from the archive's candles. What the model sends is the prose and the numbers; the 8 kB of style and the SVG never
pass through its context."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from html import escape
from pathlib import Path

from .artifacts import ArtifactRefused
from .candles import CandleSource, CandlesUnavailable
from .figures import Figure, render

STYLES = {"house": Path(__file__).with_name("house.css")}
PLACEHOLDER = re.compile(r"@@([A-Za-z0-9_-]+)@@")
DOCUMENT_TAGS = re.compile(r"<\s*/?\s*(html|head|body)\b", re.IGNORECASE)
MAX_FIGURES = 8
# More candles than this are thinner than a pixel on the figure: a coarser resolution says the same.
MAX_CANDLES = 1500


@dataclass(frozen=True)
class Composed:
    document: str
    skipped: list[str]


def style_names() -> list[str]:
    return sorted(STYLES)


def document(title: str, style: str, body: str) -> str:
    css = STYLES[style].read_text(encoding="utf-8")
    return (
        '<!DOCTYPE html>\n<html lang="pl">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{escape(title.strip())}</title>\n<style>\n{css}</style>\n</head>\n<body>\n{body.strip()}\n</body>\n</html>\n"
    )


def _shape_reasons(body: str, style: str, figures: list[Figure]) -> list[str]:
    reasons: list[str] = []
    if style not in STYLES:
        reasons.append(f"there is no style {style!r}; the styles are: {', '.join(style_names())}")
    if DOCUMENT_TAGS.search(body):
        reasons.append("body_html is what goes inside <body>; the store writes <html>, <head> and <body> around it")
    if len(figures) > MAX_FIGURES:
        reasons.append(f"an artifact carries at most {MAX_FIGURES} figures")
    ids = [figure.id for figure in figures]
    for duplicate in sorted({i for i in ids if ids.count(i) > 1}):
        reasons.append(f"two figures are called {duplicate}")
    marked = PLACEHOLDER.findall(body)
    for name in sorted(set(marked) - set(ids)):
        reasons.append(f"@@{name}@@ is in the body, but no figure is called {name}")
    for name in sorted(set(ids) - set(marked)):
        reasons.append(f"the figure {name} has no @@{name}@@ in the body to stand in")
    for figure in figures:
        if figure.end is not None and figure.end <= figure.start:
            reasons.append(f"the figure {figure.id} ends before it starts")
    return reasons


async def compose(
    title: str, body: str, style: str, figures: list[Figure], source: CandleSource | None, *, now: datetime
) -> Composed:
    """The whole document and the captions left off a figure, or `ArtifactRefused` with every reason it cannot be."""
    reasons = _shape_reasons(body, style, figures)
    if reasons:
        raise ArtifactRefused(reasons)
    drawn: dict[str, str] = {}
    skipped: list[str] = []
    if figures:
        if source is None:
            raise ArtifactRefused(["figures cannot be drawn: the candle archive is not part of this process"])
        try:
            tracked = await source.tracked_symbols()
            for figure in figures:
                if figure.symbol not in tracked:
                    reasons.append(f"the figure {figure.id}: the archive does not collect {figure.symbol}")
                    continue
                candles = await source.candles(figure.symbol, figure.resolution, figure.start, figure.end or now)
                if not candles:
                    reasons.append(
                        f"the figure {figure.id}: the archive holds no {figure.resolution} candles of {figure.symbol} "
                        f"from {figure.start.isoformat()}"
                    )
                    continue
                if len(candles) > MAX_CANDLES:
                    reasons.append(
                        f"the figure {figure.id} would draw {len(candles)} candles; at most {MAX_CANDLES} — choose a "
                        "coarser resolution or a shorter range"
                    )
                    continue
                rendered = render(figure, candles)
                drawn[figure.id] = rendered.svg
                skipped += [f"{figure.id}: {label}" for label in rendered.skipped]
        except CandlesUnavailable as err:
            raise ArtifactRefused([f"figures cannot be drawn now, the archive did not answer ({err}); try again"]) from err
    if reasons:
        raise ArtifactRefused(reasons)
    filled = PLACEHOLDER.sub(lambda match: drawn[match.group(1)], body)
    return Composed(document=document(title, style, filled), skipped=skipped)
