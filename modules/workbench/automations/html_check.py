"""Whether a document is self-contained and inert: no script, no event handler, no `javascript:`, no frame, no form, and
nothing fetched from anywhere when it is opened. The preview is the wall (a sandboxed frame, a WebView without
JavaScript); this refusal is what keeps a picture with a URL from reporting the moment the operator opens it.

Parsed with the standard library's HTML tokenizer rather than matched with expressions: an attribute split across lines,
upper case or an entity is still one attribute to the parser, and the same to a browser."""

from __future__ import annotations

import re
from dataclasses import dataclass
from html.parser import HTMLParser

# Elements that run code, embed another document, submit somewhere or redirect the document's own links.
FORBIDDEN_ELEMENTS = {
    "script": "a script",
    "iframe": "a frame",
    "frame": "a frame",
    "frameset": "a frame",
    "object": "an embedded object",
    "embed": "an embedded object",
    "applet": "an embedded object",
    "portal": "a frame",
    "form": "a form",
    "base": "a <base>, which redirects every link of the document",
    "link": "a <link>, which loads a resource",
}
# Attributes whose value is fetched when the document is shown: only `data:` may be there (and `#…` where it names a
# part of this document, as an SVG `<use>` does).
FETCHED = {"src", "poster", "background", "data", "codebase", "lowsrc", "dynsrc", "manifest", "longdesc", "srcset"}
LINK_ELEMENTS = {"a", "area"}
# Opened by the reader only, never by the document: the schemes a link may carry.
LINK_SCHEMES = ("http://", "https://", "mailto:")
SCRIPT_SCHEMES = ("javascript:", "vbscript:")
ANIMATED_URL_ATTRIBUTES = {"href", "xlink:href", "src"}

_CSS_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
_CSS_HEX_ESCAPE = re.compile(r"\\([0-9a-fA-F]{1,6})\s?")
_CSS_ESCAPE = re.compile(r"\\(.)", re.DOTALL)
_CSS_URL = re.compile(r"url\(\s*(['\"]?)(.*?)\1\s*\)", re.IGNORECASE | re.DOTALL)
# What a browser strips before reading a scheme: `java\tscript:` is `javascript:` to it.
_URL_NOISE = re.compile(r"[\x00-\x20]")


@dataclass(frozen=True)
class Finding:
    line: int
    column: int
    reason: str

    def __str__(self) -> str:
        return f"line {self.line}, column {self.column}: {self.reason}"


def _scheme_text(value: str) -> str:
    return _URL_NOISE.sub("", value).lower()


def _css_plain(css: str) -> str:
    """CSS as a browser reads it once comments and escapes are gone, so `u\\72 l(` cannot hide a `url(`."""
    text = _CSS_COMMENT.sub("", css)
    text = _CSS_HEX_ESCAPE.sub(lambda m: chr(int(m.group(1), 16)) if int(m.group(1), 16) < 0x110000 else "", text)
    return _CSS_ESCAPE.sub(lambda m: m.group(1), text)


def css_problems(css: str) -> list[str]:
    """What in a stylesheet or a `style` attribute loads something: `@import` always, `url()` unless it is `data:` or a
    reference into this document."""
    plain = _css_plain(css)
    problems = []
    if "@import" in plain.lower():
        problems.append("an @import in CSS loads a stylesheet from outside the document")
    for match in _CSS_URL.finditer(plain):
        target = _scheme_text(match.group(2))
        if not target.startswith(("data:", "#")):
            problems.append(f"url({match.group(2)[:80]}) in CSS loads a resource from outside the document")
    if "expression(" in plain.lower():
        problems.append("expression() in CSS runs code")
    return problems


class _Checker(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.findings: list[Finding] = []
        self._in_style = False

    def _add(self, reason: str) -> None:
        line, offset = self.getpos()
        self.findings.append(Finding(line, offset + 1, reason))

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._element(tag, attrs)
        if tag == "style":
            self._in_style = True

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._element(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if tag == "style":
            self._in_style = False

    def handle_data(self, data: str) -> None:
        if self._in_style:
            for problem in css_problems(data):
                self._add(problem)

    def _element(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in FORBIDDEN_ELEMENTS:
            self._add(f"<{tag}> is {FORBIDDEN_ELEMENTS[tag]}, which an artifact may not hold")
        values = {name: value or "" for name, value in attrs}
        if tag == "meta" and values.get("http-equiv", "").strip().lower() == "refresh":
            self._add("<meta http-equiv=refresh> navigates the document away")
        if tag in {"set", "animate"} and values.get("attributename", "").strip().lower() in ANIMATED_URL_ATTRIBUTES:
            self._add(f"<{tag}> rewrites an address of the document while it is shown")
        for name, value in values.items():
            self._attribute(tag, name, value)

    def _attribute(self, tag: str, name: str, value: str) -> None:
        scheme = _scheme_text(value)
        if name.startswith("on"):
            self._add(f"{name}= on <{tag}> is an event handler")
            return
        if scheme.startswith(SCRIPT_SCHEMES):
            self._add(f"{name}= on <{tag}> is a javascript: address")
            return
        if name == "style":
            for problem in css_problems(value):
                self._add(f"{problem} (style= on <{tag}>)")
            return
        if name in {"action", "formaction", "ping", "srcdoc"}:
            self._add(f"{name}= on <{tag}> sends or loads something when the document is used")
            return
        if name in {"href", "xlink:href"}:
            if tag in LINK_ELEMENTS:
                if not (scheme.startswith((*LINK_SCHEMES, "#")) or scheme == ""):
                    self._add(f"{name}= on <{tag}> may only be an http(s) or mailto: link or a #fragment")
            elif not scheme.startswith(("#", "data:")):
                self._add(f"{name}= on <{tag}> loads a resource from outside the document; use data: or #id")
            return
        if name in FETCHED and not scheme.startswith("data:"):
            self._add(f"{name}= on <{tag}> loads a resource from outside the document; embed it as data:")


def html_problems(document: str) -> list[Finding]:
    """Every reason the document is refused, in document order; empty when it may be saved."""
    checker = _Checker()
    checker.feed(document)
    checker.close()
    return checker.findings


_MARKDOWN_IMAGE = re.compile(r"!\[[^\]]*\]\(\s*<?([^)\s>]+)")


def markdown_problems(text: str) -> list[Finding]:
    """Markdown carries HTML through untouched and an image is fetched when shown, so both are held to the same rule."""
    findings = html_problems(text)
    for match in _MARKDOWN_IMAGE.finditer(text):
        if not _scheme_text(match.group(1)).startswith("data:"):
            line = text.count("\n", 0, match.start()) + 1
            column = match.start() - (text.rfind("\n", 0, match.start()) + 1) + 1
            findings.append(Finding(line, column, f"the image {match.group(1)[:80]} is fetched from outside the document"))
    return sorted(findings, key=lambda f: (f.line, f.column))
