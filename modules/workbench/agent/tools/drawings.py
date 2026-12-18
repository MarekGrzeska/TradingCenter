"""The two tools that put objects on the operator's chart and read them back, under everything `chart.py` says about
checking first. `draw_on_chart` is *incremental*: a declarative one would let a forgetful call wipe weeks of supports."""

from __future__ import annotations

import json
import math
import time
from collections.abc import Callable
from datetime import datetime
from itertools import combinations
from typing import Any

import asyncpg
from tc_runtime.db import Conn

from .. import store
from ..models import (
    ChartDrawing,
    ChartDrawingGeometry,
    ChartLevel,
    ChartSpan,
    ChartTrendline,
    ChartTrendlinePoint,
    ChartZone,
)
from ..store import MAX_DRAWING_ID, MAX_DRAWINGS_PER_SYMBOL, MAX_NOTE_CHARS
from .chart import DRAWING_COLORS, ChartRefusal, read_json
from .client import ToolDescriptor, ToolOutcome, ToolOutcomeKind, ToolServer

DRAW_TOOL_NAME = "draw_on_chart"
LIST_DRAWINGS_TOOL_NAME = "list_chart_drawings"

# The drawing palette, not the indicator one: a drawing has no reason to wear an indicator's colour.
# Objects already standing with an indicator token keep drawing in it, but nothing new is offered one.
_COLOR_SCHEMA = {
    "type": "string",
    "description": "one of " + ", ".join(DRAWING_COLORS) + "; omit to let the chart choose",
    "enum": list(DRAWING_COLORS),
}
_LABEL_SCHEMA = {
    "type": "string",
    "description": "short caption drawn next to the object, e.g. 'weekly high'",
}
_NOTE_SCHEMA = {
    "type": "string",
    "description": f"optional Markdown, up to {MAX_NOTE_CHARS} characters, saying why the drawing stands "
    "there — e.g. the reading against the consensus; the operator opens it by clicking the drawing",
}

# Four shapes, discriminated by `kind`, each with its own field names. A model handed `price_a`/`price_b`
# confuses them; one handed `top`/`bottom` cannot.
_LEVEL_SCHEMA = {
    "type": "object",
    "description": "a single price: a support, a resistance, a level worth watching",
    "properties": {
        "kind": {"const": "level"},
        "price": {"type": "number", "description": "the price the level sits at"},
        "at": {
            "type": "string",
            "description": "optional moment the level starts from, ISO 8601 with a UTC "
            "offset; omit for a level that has always been there",
        },
        "label": _LABEL_SCHEMA,
        "color": _COLOR_SCHEMA,
        "note": _NOTE_SCHEMA,
    },
    "required": ["kind", "price"],
    "additionalProperties": False,
}
_ZONE_SCHEMA = {
    "type": "object",
    "description": "a band between two prices: supply, demand, an imbalance",
    "properties": {
        "kind": {"const": "zone"},
        "top": {"type": "number", "description": "upper price; must be above `bottom`"},
        "bottom": {"type": "number", "description": "lower price"},
        "from": {
            "type": "string",
            "description": "optional start of the band in time, ISO 8601 with a UTC offset",
        },
        "to": {
            "type": "string",
            "description": "optional end of the band in time, ISO 8601 with a UTC offset",
        },
        "label": _LABEL_SCHEMA,
        "color": _COLOR_SCHEMA,
        "note": _NOTE_SCHEMA,
    },
    "required": ["kind", "top", "bottom"],
    "additionalProperties": False,
}
_POINT_SCHEMA = {
    "type": "object",
    "properties": {
        "time": {"type": "string", "description": "ISO 8601 with a UTC offset"},
        "price": {"type": "number"},
    },
    "required": ["time", "price"],
    "additionalProperties": False,
}
_TRENDLINE_SCHEMA = {
    "type": "object",
    "description": "a line between two points, each a moment and a price",
    "properties": {
        "kind": {"const": "trendline"},
        "a": {**_POINT_SCHEMA, "description": "the earlier point"},
        "b": {**_POINT_SCHEMA, "description": "the later point; its time must be after a's"},
        "label": _LABEL_SCHEMA,
        "color": _COLOR_SCHEMA,
        "note": _NOTE_SCHEMA,
    },
    "required": ["kind", "a", "b"],
    "additionalProperties": False,
}

_SPAN_SCHEMA = {
    "type": "object",
    "description": "a stretch of time with no price, across the whole height of the chart: a decision "
    "day, a data release, an earnings week; without `end` it is a single moment, drawn as a vertical line",
    "properties": {
        "kind": {"const": "span"},
        "start": {"type": "string", "description": "when it begins, ISO 8601 with a UTC offset"},
        "end": {
            "type": "string",
            "description": "optional end, ISO 8601 with a UTC offset; must be after `start`",
        },
        "label": _LABEL_SCHEMA,
        "color": _COLOR_SCHEMA,
        "note": _NOTE_SCHEMA,
    },
    "required": ["kind", "start"],
    "additionalProperties": False,
}

DRAW_TOOL = ToolDescriptor(
    name=DRAW_TOOL_NAME,
    description=(
        "Draw objects on an instrument's chart and take existing ones off, in one call. "
        "Drawings belong to the instrument, not to the interval or to what is on screen: "
        "they stay visible on every chart of that symbol and survive the conversation. "
        "This tool is incremental, not declarative — unlike set_chart, `add` only adds "
        "and only an id you name is touched, so a drawing you do not mention stays where "
        "it is. Moving a level means removing the old id and adding the new one in the "
        "same call. `hide` takes a drawing off the chart without deleting it and `show` "
        "puts it back exactly as it was: prefer `hide` when the operator wants a cleaner "
        "chart rather than the drawing gone, because hiding is undoable and removing is "
        "not — a removed drawing takes its id, its caption and the moment it was made "
        "with it. `annotate` writes or replaces the note of a drawing that already stands, "
        "keeping its id. Use it when the operator asks to mark, note or keep a "
        "price or a moment; call list_chart_drawings first when you need the ids of what is already "
        "there. A drawing is something the operator wanted kept — it is not the output "
        "of levels_near_price, which recomputes support and resistance from the archive "
        "on every call."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "symbol": {
                "type": "string",
                "description": "instrument to draw on, e.g. US100; must be one market-data collects",
            },
            "add": {
                "type": "array",
                "description": "drawings to put on the chart; omit or [] to only remove",
                "items": {"oneOf": [_LEVEL_SCHEMA, _ZONE_SCHEMA, _TRENDLINE_SCHEMA, _SPAN_SCHEMA]},
            },
            "remove": {
                "type": "array",
                "description": "ids of drawings to delete for good, as given by "
                "list_chart_drawings; use `hide` instead unless the drawing is really "
                "meant to be gone",
                "items": {"type": "integer"},
            },
            "hide": {
                "type": "array",
                "description": "ids of drawings to take off the chart without deleting "
                "them; they keep their id, caption and everything else, and `show` puts "
                "them back",
                "items": {"type": "integer"},
            },
            "show": {
                "type": "array",
                "description": "ids of hidden drawings to put back on the chart",
                "items": {"type": "integer"},
            },
            "recolor": {
                "type": "array",
                "description": "new colours for drawings that already stand; the drawing keeps its id, "
                "shape, caption and note",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "integer", "description": "as given by list_chart_drawings"},
                        "color": _COLOR_SCHEMA,
                    },
                    "required": ["id", "color"],
                    "additionalProperties": False,
                },
            },
            "annotate": {
                "type": "array",
                "description": "notes to write on drawings that already stand; an empty `note` "
                "takes the note away. The drawing keeps its id, shape and everything else",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "integer", "description": "as given by list_chart_drawings"},
                        "note": _NOTE_SCHEMA,
                    },
                    "required": ["id", "note"],
                    "additionalProperties": False,
                },
            },
        },
        "required": ["symbol"],
        "additionalProperties": False,
    },
)

LIST_DRAWINGS_TOOL = ToolDescriptor(
    name=LIST_DRAWINGS_TOOL_NAME,
    description=(
        "Read the objects drawn on an instrument's chart, with the ids draw_on_chart "
        "needs to remove them. Works for any symbol, including one no chart is showing "
        "right now, and reads this module's own record rather than the archive — so it "
        "answers even when the archive does not. It changes nothing: call it whenever "
        "the operator asks what is marked on an instrument, and before removing "
        "anything."
    ),
    input_schema={
        "type": "object",
        "properties": {
            "symbol": {
                "type": "string",
                "description": "instrument whose drawings to read, e.g. US100",
            }
        },
        "required": ["symbol"],
        "additionalProperties": False,
    },
)


def _as_symbol(arguments: dict[str, Any]) -> str:
    symbol = arguments.get("symbol")
    if not isinstance(symbol, str) or not symbol.strip():
        raise ChartRefusal("`symbol` is required: name the instrument to draw on.")
    return symbol.strip()


def _as_price(raw: Any, field: str) -> float:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise ChartRefusal(f"`{field}` must be a number.")
    value = float(raw)
    if not math.isfinite(value):
        raise ChartRefusal(f"`{field}` must be a finite number.")
    if value <= 0:
        raise ChartRefusal(
            f"`{field}`={value:g} is not a price this instrument could trade at; "
            "a drawing needs a price above zero."
        )
    return value


def _as_time(raw: Any, field: str) -> datetime:
    if not isinstance(raw, str):
        raise ChartRefusal(f"`{field}` must be an ISO 8601 timestamp string.")
    try:
        parsed = datetime.fromisoformat(raw)
    except ValueError as err:
        raise ChartRefusal(f"`{field}` is not a valid ISO 8601 timestamp: {raw!r}.") from err
    if parsed.tzinfo is None:
        raise ChartRefusal(
            f"`{field}` must carry a UTC offset, e.g. '2026-01-03T09:00:00Z'."
        )
    return parsed


def _optional_time(item: dict[str, Any], key: str, field: str) -> datetime | None:
    return None if item.get(key) is None else _as_time(item[key], field)


def _as_text(raw: Any, field: str) -> str | None:
    if raw is None:
        return None
    if not isinstance(raw, str):
        raise ChartRefusal(f"`{field}` must be text.")
    collapsed = " ".join(raw.split())
    return collapsed or None


def _as_note(raw: Any, field: str) -> str | None:
    """Unlike a label, a note keeps its line breaks: it is Markdown, and paragraphs are most of what that means."""
    if raw is None:
        return None
    if not isinstance(raw, str):
        raise ChartRefusal(f"`{field}` must be text.")
    note = raw.strip()
    if len(note) > MAX_NOTE_CHARS:
        raise ChartRefusal(
            f"`{field}` is {len(note)} characters and a note holds at most {MAX_NOTE_CHARS}. "
            "Shorten it; nothing was changed."
        )
    return note or None


def _as_color(raw: Any) -> str | None:
    if raw is None:
        return None
    if raw not in DRAWING_COLORS:
        raise ChartRefusal(
            f"{raw!r} is not a colour the chart draws drawings in. "
            f"Use one of: {', '.join(DRAWING_COLORS)}."
        )
    return raw


def _as_point(raw: Any, field: str) -> ChartTrendlinePoint:
    if not isinstance(raw, dict):
        raise ChartRefusal(f"`{field}` must be an object with a `time` and a `price`.")
    return ChartTrendlinePoint(
        time=_as_time(raw.get("time"), f"{field}.time"),
        price=_as_price(raw.get("price"), f"{field}.price"),
    )


def _as_geometry(item: Any, index: int) -> ChartDrawingGeometry:
    """One entry of `add`, as the model wrote it. Every invariant the database also holds is checked here
    first: a refusal is only useful if it reaches the model as a sentence in the same turn."""
    where = f"`add[{index}]`"
    if not isinstance(item, dict):
        raise ChartRefusal(f"{where} must be an object with a `kind`.")
    kind = item.get("kind")
    label = _as_text(item.get("label"), f"{where}.label")
    color = _as_color(item.get("color"))
    note = _as_note(item.get("note"), f"{where}.note")

    if kind == "level":
        return ChartLevel(
            price=_as_price(item.get("price"), f"{where}.price"),
            at=_optional_time(item, "at", f"{where}.at"),
            label=label,
            color=color,
            note=note,
        )
    if kind == "zone":
        top = _as_price(item.get("top"), f"{where}.top")
        bottom = _as_price(item.get("bottom"), f"{where}.bottom")
        if top <= bottom:
            raise ChartRefusal(
                f"{where} is not a zone: `top`={top:g} must be above `bottom`={bottom:g}. "
                "Swap them if you had them the other way round."
            )
        start = _optional_time(item, "from", f"{where}.from")
        end = _optional_time(item, "to", f"{where}.to")
        # A band that ends before it starts is not a band. Refused here and nowhere else: a zone's two
        # moments are both optional, so there is no `CHECK` pinning their order.
        if start is not None and end is not None and start >= end:
            raise ChartRefusal(
                f"{where} ends before it starts: `to` ({end.isoformat()}) is not after "
                f"`from` ({start.isoformat()}). Leave `to` out for a band with no end."
            )
        return ChartZone(
            top=top,
            bottom=bottom,
            from_=start,
            to=end,
            label=label,
            color=color,
            note=note,
        )
    if kind == "trendline":
        a = _as_point(item.get("a"), f"{where}.a")
        b = _as_point(item.get("b"), f"{where}.b")
        if a.time >= b.time:
            raise ChartRefusal(
                f"{where} is not a trend line: its points must be apart in time, and "
                f"`b.time` ({b.time.isoformat()}) is not after `a.time` "
                f"({a.time.isoformat()})."
            )
        return ChartTrendline(a=a, b=b, label=label, color=color, note=note)
    if kind == "span":
        priced = sorted(key for key in ("price", "top", "bottom", "a", "b") if key in item)
        if priced:
            raise ChartRefusal(
                f"{where} is a span, which carries no price, but it was given "
                + ", ".join(f"`{key}`" for key in priced)
                + ". Leave the price out, or use a 'level' or a 'zone'."
            )
        if item.get("start") is None:
            raise ChartRefusal(f"{where} is a span without a `start`: say when it begins.")
        start = _as_time(item["start"], f"{where}.start")
        end = _optional_time(item, "end", f"{where}.end")
        if end is not None and end <= start:
            raise ChartRefusal(
                f"{where} ends before it starts: `end` ({end.isoformat()}) is not after "
                f"`start` ({start.isoformat()}). Leave `end` out for a single moment."
            )
        return ChartSpan(start=start, end=end, label=label, color=color, note=note)

    raise ChartRefusal(
        f"{where} has no recognised `kind`: use 'level' (a `price`), 'zone' (a `top` and "
        "a `bottom`), 'trendline' (two points `a` and `b`) or 'span' (a `start` and an "
        "optional `end`, no price)."
    )


def _as_additions(raw: Any) -> list[ChartDrawingGeometry]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ChartRefusal("`add` must be a list of drawings.")
    return [_as_geometry(item, index) for index, item in enumerate(raw)]


def _as_annotations(raw: Any) -> dict[int, str | None]:
    if raw is None:
        return {}
    if not isinstance(raw, list):
        raise ChartRefusal("`annotate` must be a list of objects with an `id` and a `note`.")
    notes: dict[int, str | None] = {}
    for index, item in enumerate(raw):
        where = f"`annotate[{index}]`"
        if not isinstance(item, dict) or "id" not in item or "note" not in item:
            raise ChartRefusal(f"{where} must be an object with an `id` and a `note`.")
        [drawing_id] = _as_ids([item["id"]], f"{where}.id")
        if drawing_id in notes:
            raise ChartRefusal(f"#{drawing_id} is annotated twice in one call; send one note for it.")
        notes[drawing_id] = _as_note(item["note"], f"{where}.note")
    return notes


def _as_recolors(raw: Any) -> dict[int, str]:
    if raw is None:
        return {}
    if not isinstance(raw, list):
        raise ChartRefusal("`recolor` must be a list of objects with an `id` and a `color`.")
    colors: dict[int, str] = {}
    for index, item in enumerate(raw):
        where = f"`recolor[{index}]`"
        if not isinstance(item, dict) or "id" not in item or item.get("color") is None:
            raise ChartRefusal(f"{where} must be an object with an `id` and a `color`.")
        [drawing_id] = _as_ids([item["id"]], f"{where}.id")
        if drawing_id in colors:
            raise ChartRefusal(f"#{drawing_id} is recoloured twice in one call; send one colour for it.")
        colors[drawing_id] = _as_color(item["color"]) or ""
    return colors


def _as_ids(raw: Any, field: str) -> list[int]:
    """One parser for `remove`, `hide` and `show` — three lists of the same thing, and
    three copies of this would be three places for the id checks to drift apart."""
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ChartRefusal(f"`{field}` must be a list of drawing ids.")
    ids: list[int] = []
    for item in raw:
        if isinstance(item, bool) or not isinstance(item, int):
            raise ChartRefusal(
                f"`{field}` takes ids as whole numbers; {item!r} is not one. "
                "Call list_chart_drawings for the ids."
            )
        # Bounded here, not left to the driver: an id past `bigint` makes asyncpg raise, and a raised
        # exception is a dead turn where this is a sentence the model can act on.
        if not 0 < item <= MAX_DRAWING_ID:
            raise ChartRefusal(
                f"there is no drawing with id {item}. Call list_chart_drawings for the "
                "ids that exist."
            )
        ids.append(item)
    return ids


async def _check_symbol(tool_server: ToolServer, symbol: str) -> None:
    """The same road, the same sentence and the same refusal `set_chart` uses — a symbol
    the archive does not collect is a chart with no candles to draw on."""
    pairs = await read_json(tool_server, "list_tracked_pairs", {})
    if isinstance(pairs, dict):  # a structured-content envelope, if one ever arrives
        pairs = pairs.get("result", pairs.get("pairs", []))
    tracked = {pair["symbol"] for pair in pairs}
    if symbol not in tracked:
        known = ", ".join(sorted(tracked)) or "none"
        raise ChartRefusal(
            f"{symbol!r} is not collected by the archive, so there is no chart to draw "
            f"on. Collected symbols: {known}."
        )


def _geometry_text(geometry: ChartDrawingGeometry) -> str:
    if isinstance(geometry, ChartLevel):
        body = f"level at {geometry.price:g}"
    elif isinstance(geometry, ChartZone):
        body = f"zone {geometry.bottom:g}-{geometry.top:g}"
    elif isinstance(geometry, ChartSpan):
        body = f"span from {geometry.start.isoformat()}" + (
            f" to {geometry.end.isoformat()}" if geometry.end is not None else ""
        )
    else:
        body = f"trend line {geometry.a.price:g} to {geometry.b.price:g}"
    return body + (f" ({geometry.label})" if geometry.label else "")


async def _switch(conn: Conn, symbol: str, ids: list[int], *, hidden: bool) -> list[int]:
    """Hide or show, refusing the whole call over an id that is not on this instrument — the same contract
    `remove` has: a model told "two of the three were hidden" has to work out which."""
    if not ids:
        return []
    switched = await store.set_drawings_hidden(conn, symbol=symbol, ids=ids, hidden=hidden)
    missing = sorted(set(ids) - set(switched))
    if missing:
        verb = "hide" if hidden else "show"
        raise ChartRefusal(
            f"cannot {verb} — no drawing on {symbol} with "
            f"{'id' if len(missing) == 1 else 'ids'} "
            + ", ".join(f"#{drawing_id}" for drawing_id in missing)
            + ". Call list_chart_drawings to see what is there now; nothing was changed."
        )
    return switched


def _confirmation(
    added: list[ChartDrawing],
    removed: list[int],
    hidden: list[int],
    shown: list[int],
    annotated: dict[int, str | None],
    symbol: str,
    total: int,
    recolors: dict[int, str] | None = None,
) -> str:
    parts: list[str] = []
    if added:
        drawn = ", ".join(f"#{d.id} {_geometry_text(d.geometry)}" for d in added)
        parts.append(f"drew {drawn}")
    if removed:
        parts.append("removed " + ", ".join(f"#{drawing_id}" for drawing_id in sorted(removed)))
    # Said apart from "removed" in as many words: the operator reads this back through the
    # model, and one of the two is undoable.
    if hidden:
        parts.append("hid " + ", ".join(f"#{drawing_id}" for drawing_id in sorted(hidden)))
    if shown:
        parts.append("showed " + ", ".join(f"#{drawing_id}" for drawing_id in sorted(shown)))
    # Apart, as hiding is from removing: the model tells the operator which of the two happened.
    written = sorted(drawing_id for drawing_id, note in annotated.items() if note is not None)
    cleared = sorted(drawing_id for drawing_id, note in annotated.items() if note is None)
    if written:
        parts.append("wrote the note of " + ", ".join(f"#{drawing_id}" for drawing_id in written))
    if cleared:
        parts.append("took the note off " + ", ".join(f"#{drawing_id}" for drawing_id in cleared))
    if recolors:
        parts.append("recoloured " + ", ".join(f"#{i} to {c}" for i, c in sorted(recolors.items())))
    return (
        f"{'; '.join(parts)} on {symbol}. It now carries {total} "
        f"{'drawing' if total == 1 else 'drawings'}."
    )


def _drawing_as_json(drawing: ChartDrawing) -> dict[str, Any]:
    """The stored drawing in the same field names `add` takes, so an id read here can be handed straight
    back to `remove` and a shape read here can be redrawn without translation."""
    geometry = drawing.geometry
    body: dict[str, Any]
    if isinstance(geometry, ChartLevel):
        body = {"kind": "level", "price": geometry.price}
        if geometry.at is not None:
            body["at"] = geometry.at.isoformat()
    elif isinstance(geometry, ChartZone):
        body = {"kind": "zone", "top": geometry.top, "bottom": geometry.bottom}
        if geometry.from_ is not None:
            body["from"] = geometry.from_.isoformat()
        if geometry.to is not None:
            body["to"] = geometry.to.isoformat()
    elif isinstance(geometry, ChartSpan):
        body = {"kind": "span", "start": geometry.start.isoformat()}
        if geometry.end is not None:
            body["end"] = geometry.end.isoformat()
    else:
        body = {
            "kind": "trendline",
            "a": {"time": geometry.a.time.isoformat(), "price": geometry.a.price},
            "b": {"time": geometry.b.time.isoformat(), "price": geometry.b.price},
        }
    return {
        "id": drawing.id,
        **body,
        "label": geometry.label,
        "color": geometry.color,
        # Whole, never shortened: a model appending a reading to it sends back what it read.
        "note": geometry.note,
        # Without this the model hides what is already hidden, and cannot answer what the operator is
        # actually looking at.
        "hidden": drawing.hidden,
        "created_at": drawing.created_at.isoformat(),
    }


def _clock() -> Callable[[], int]:
    """Milliseconds since this was called — every `ToolOutcome` carries one, and the two
    tools below measure it the same way `ChartTool` does."""
    started = time.monotonic()
    return lambda: int((time.monotonic() - started) * 1000)


class DrawOnChartTool:
    """`draw_on_chart` as the turn sees it. Holds the pool for the same reason `ChartTool` does: a tool
    call happens long after the request that started the turn let go of its connection."""

    name = DRAW_TOOL_NAME
    descriptor = DRAW_TOOL

    def __init__(self, pool: asyncpg.Pool, tool_server: ToolServer | None) -> None:
        self._pool = pool
        self._tool_server = tool_server

    async def call(self, arguments: dict[str, Any], *, session_id: int | None) -> ToolOutcome:
        elapsed = _clock()

        def refuse(sentence: str) -> ToolOutcome:
            return ToolOutcome(ToolOutcomeKind.REFUSED, sentence, elapsed())

        try:
            symbol = _as_symbol(arguments)
            additions = _as_additions(arguments.get("add"))
            removals = _as_ids(arguments.get("remove"), "remove")
            to_hide = _as_ids(arguments.get("hide"), "hide")
            to_show = _as_ids(arguments.get("show"), "show")
            notes = _as_annotations(arguments.get("annotate"))
            recolors = _as_recolors(arguments.get("recolor"))
        except ChartRefusal as err:
            return refuse(str(err))

        if not additions and not removals and not to_hide and not to_show and not notes and not recolors:
            return refuse(
                "nothing to do: send `add` with drawings to make, `remove` with ids to "
                "delete, `hide` or `show` with ids to take off the chart or put back, "
                "`annotate` with notes to write, `recolor` with ids and colours."
            )

        # Two orders about one drawing have no outcome the model could have predicted, so every pair is refused —
        # except a note beside `hide`/`show`: writing on a drawing hidden in the same call has a foreseeable outcome.
        named_in = {"remove": removals, "hide": to_hide, "show": to_show, "annotate": list(notes), "recolor": list(recolors)}
        pairs = [pair for pair in combinations(named_in, 2) if pair not in {("hide", "annotate"), ("show", "annotate"), ("hide", "recolor"), ("show", "recolor"), ("annotate", "recolor")}]
        for first, second in pairs:
            shared = sorted(set(named_in[first]) & set(named_in[second]))
            if not shared:
                continue
            ids = ", ".join(f"#{drawing_id}" for drawing_id in shared)
            return refuse(
                f"{ids} {'is' if len(shared) == 1 else 'are'} in both `{first}` and "
                f"`{second}`, so there is no telling what was meant. Name each drawing in "
                "one list only; nothing was changed."
            )

        if self._tool_server is None or not self._tool_server.configured:
            return refuse(
                "no archive to check the symbol against right now, so nothing was drawn."
            )
        try:
            await _check_symbol(self._tool_server, symbol)
        except ChartRefusal as err:
            return refuse(str(err))

        # One transaction around the whole call, so three drawings of which one does not fit means none is
        # written. Removals run first, so a call at the ceiling that swaps one drawing for another fits.
        try:
            async with self._pool.acquire() as conn, conn.transaction():
                removed = (
                    await store.remove_drawings(conn, symbol=symbol, ids=removals)
                    if removals
                    else []
                )
                missing = sorted(set(removals) - set(removed))
                if missing:
                    raise ChartRefusal(
                        "no drawing on "
                        f"{symbol} with {'id' if len(missing) == 1 else 'ids'} "
                        + ", ".join(f"#{drawing_id}" for drawing_id in missing)
                        + " — it may have been removed by the operator in the meantime. "
                        "Call list_chart_drawings to see what is there now; nothing was "
                        "changed."
                    )
                # Hiding and showing after removals and before the ceiling: neither changes how many
                # drawings the instrument carries, so neither belongs in that count.
                hidden = await _switch(conn, symbol, to_hide, hidden=True)
                shown = await _switch(conn, symbol, to_show, hidden=False)
                annotated = (
                    await store.set_drawing_notes(conn, symbol=symbol, notes=notes) if notes else []
                )
                unannotated = sorted(set(notes) - set(annotated))
                if unannotated:
                    raise ChartRefusal(
                        f"cannot write a note — no drawing on {symbol} with "
                        f"{'id' if len(unannotated) == 1 else 'ids'} "
                        + ", ".join(f"#{drawing_id}" for drawing_id in unannotated)
                        + ". Call list_chart_drawings to see what is there now; nothing was changed."
                    )
                painted = (
                    await store.set_drawing_colors(conn, symbol=symbol, colors=recolors) if recolors else []
                )
                unpainted = sorted(set(recolors) - set(painted))
                if unpainted:
                    raise ChartRefusal(
                        f"cannot recolour — no drawing on {symbol} with "
                        f"{'id' if len(unpainted) == 1 else 'ids'} "
                        + ", ".join(f"#{drawing_id}" for drawing_id in unpainted)
                        + ". Call list_chart_drawings to see what is there now; nothing was changed."
                    )
                standing = await store.count_drawings(conn, symbol=symbol)
                if standing + len(additions) > MAX_DRAWINGS_PER_SYMBOL:
                    raise ChartRefusal(
                        f"{symbol} already carries {standing} drawings and the limit is "
                        f"{MAX_DRAWINGS_PER_SYMBOL}, so these {len(additions)} would not "
                        "fit. Remove some first; nothing was drawn."
                    )
                added = (
                    await store.add_drawings(
                        conn, session_id=session_id, symbol=symbol, geometries=additions
                    )
                    if additions
                    else []
                )
                total = standing + len(added)
        except ChartRefusal as err:
            return refuse(str(err))

        return ToolOutcome(
            ToolOutcomeKind.OK,
            _confirmation(added, removed, hidden, shown, {i: notes[i] for i in annotated}, symbol, total, recolors),
            elapsed(),
        )


class ListChartDrawingsTool:
    """`list_chart_drawings`. No tool server: this reads this module's own table, which is why it answers
    when the archive does not — and why it never checks the symbol."""

    name = LIST_DRAWINGS_TOOL_NAME
    descriptor = LIST_DRAWINGS_TOOL

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def call(self, arguments: dict[str, Any]) -> ToolOutcome:
        elapsed = _clock()
        try:
            symbol = _as_symbol(arguments)
        except ChartRefusal as err:
            return ToolOutcome(ToolOutcomeKind.REFUSED, str(err), elapsed())

        async with self._pool.acquire() as conn:
            drawings = await store.list_drawings(conn, symbol=symbol)

        # JSON, like every market-mcp answer the model already reads: the ids have to survive being read
        # back into a `remove`, and prose is where ids get rounded, reordered or dropped.
        payload = {
            "symbol": symbol,
            "drawings": [_drawing_as_json(drawing) for drawing in drawings],
        }
        return ToolOutcome(ToolOutcomeKind.OK, json.dumps(payload), elapsed())


__all__ = [
    "DRAW_TOOL",
    "DRAW_TOOL_NAME",
    "LIST_DRAWINGS_TOOL",
    "LIST_DRAWINGS_TOOL_NAME",
    "DrawOnChartTool",
    "ListChartDrawingsTool",
]
