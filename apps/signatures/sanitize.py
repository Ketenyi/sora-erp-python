"""Conservative HTML sanitiser for stored signature layouts.

Signature markup is authored by workspace administrators, but it is also
rendered into every outbound mail and into web previews. This sanitiser keeps
the inline-email subset (tables, spans, inline styles, links and local images)
and drops scripting, frames, forms, remote CSS and event handlers.
"""

from __future__ import annotations

from html import escape
from html.parser import HTMLParser
from urllib.parse import urlparse

ALLOWED_TAGS = {
    "a",
    "b",
    "blockquote",
    "br",
    "caption",
    "center",
    "col",
    "colgroup",
    "dd",
    "div",
    "dl",
    "dt",
    "em",
    "font",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "hr",
    "i",
    "img",
    "li",
    "ol",
    "p",
    "small",
    "span",
    "strong",
    "table",
    "tbody",
    "td",
    "tfoot",
    "th",
    "thead",
    "tr",
    "u",
    "ul",
}

DROP_CONTENT_TAGS = {
    "applet",
    "base",
    "button",
    "embed",
    "form",
    "frame",
    "frameset",
    "iframe",
    "input",
    "link",
    "math",
    "meta",
    "object",
    "script",
    "select",
    "style",
    "svg",
    "textarea",
}

GLOBAL_ATTRS = {"style", "title", "dir", "lang", "align", "valign", "width", "height"}

TAG_ATTRS = {
    "a": {"href", "target", "rel"},
    "img": {"src", "alt", "border"},
    "font": {"color", "face", "size"},
    "table": {"cellpadding", "cellspacing", "border", "bgcolor"},
    "td": {"colspan", "rowspan", "bgcolor"},
    "th": {"colspan", "rowspan", "bgcolor"},
    "col": {"span"},
    "colgroup": {"span"},
}

SAFE_SCHEMES = {"http", "https", "mailto", "tel"}

STYLE_PROPERTIES = {
    "background",
    "background-color",
    "border",
    "border-bottom",
    "border-bottom-color",
    "border-bottom-style",
    "border-bottom-width",
    "border-collapse",
    "border-color",
    "border-left",
    "border-radius",
    "border-right",
    "border-spacing",
    "border-style",
    "border-top",
    "border-width",
    "color",
    "display",
    "font",
    "font-family",
    "font-size",
    "font-style",
    "font-weight",
    "height",
    "letter-spacing",
    "line-height",
    "margin",
    "margin-bottom",
    "margin-left",
    "margin-right",
    "margin-top",
    "max-width",
    "min-width",
    "mso-line-height-rule",
    "mso-padding-alt",
    "mso-table-lspace",
    "mso-table-rspace",
    "padding",
    "padding-bottom",
    "padding-left",
    "padding-right",
    "padding-top",
    "text-align",
    "text-decoration",
    "text-transform",
    "vertical-align",
    "white-space",
    "width",
    "word-break",
}

BLOCKED_STYLE_TOKENS = (
    "expression(",
    "javascript:",
    "vbscript:",
    "url(",
    "@import",
    "behavior:",
    "-moz-binding",
    "/*",
    "\\",
)


def _clean_style(value: str) -> str:
    kept = []
    for declaration in (value or "").split(";"):
        if ":" not in declaration:
            continue
        prop, raw = declaration.split(":", 1)
        prop = prop.strip().lower()
        raw = raw.strip()
        if prop not in STYLE_PROPERTIES or not raw or len(raw) > 400:
            continue
        lowered = raw.lower().replace(" ", "")
        if any(token in lowered for token in BLOCKED_STYLE_TOKENS):
            continue
        kept.append(f"{prop}: {raw}")
    return "; ".join(kept)


def _safe_url(value: str, *, image: bool = False) -> str:
    candidate = (value or "").strip()
    if not candidate or len(candidate) > 1000:
        return ""
    lowered = candidate.lower()
    if any(token in lowered for token in ("javascript:", "vbscript:", "data:text/html")):
        return ""
    if candidate.startswith("/"):
        if image and not candidate.startswith(("/signature-assets/", "/uploads/")):
            return ""
        return candidate
    parsed = urlparse(candidate)
    if parsed.scheme.lower() in SAFE_SCHEMES and parsed.netloc:
        if image and parsed.scheme.lower() != "https":
            return ""
        return candidate
    return ""


class SignatureSanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip_depth = 0
        self.open_tags: list[str] = []

    def _attrs(self, tag: str, attrs) -> str:
        allowed = GLOBAL_ATTRS | TAG_ATTRS.get(tag, set())
        rendered = []
        for name, value in attrs:
            name = (name or "").lower()
            if name.startswith("on") or name not in allowed or value is None:
                continue
            if name == "style":
                value = _clean_style(value)
                if not value:
                    continue
            elif name == "href":
                value = _safe_url(value)
                if not value:
                    continue
            elif name == "src":
                value = _safe_url(value, image=True)
                if not value:
                    continue
            elif name in {"target", "rel"}:
                continue
            elif name in {"width", "height", "colspan", "rowspan", "span", "size", "border"}:
                value = "".join(char for char in str(value) if char.isdigit() or char == "%")
                if not value:
                    continue
            else:
                value = str(value).replace("<", "").replace(">", "")[:1000]
            rendered.append(f'{name}="{escape(value, quote=True)}"')
        if tag == "a":
            rendered.append('target="_blank"')
            rendered.append('rel="noopener noreferrer nofollow"')
        return (" " + " ".join(rendered)) if rendered else ""

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in DROP_CONTENT_TAGS:
            self.skip_depth += 1
            return
        if self.skip_depth:
            return
        if tag == "br":
            self.parts.append("<br>")
            return
        if tag not in ALLOWED_TAGS:
            return
        self.parts.append(f"<{tag}{self._attrs(tag, attrs)}>")
        if tag not in {"br", "hr", "img", "col"}:
            self.open_tags.append(tag)

    def handle_startendtag(self, tag, attrs):
        tag = tag.lower()
        if self.skip_depth or tag not in ALLOWED_TAGS:
            return
        if tag in {"br", "hr"}:
            self.parts.append(f"<{tag}>")
            return
        self.parts.append(f"<{tag}{self._attrs(tag, attrs)}>")

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in DROP_CONTENT_TAGS:
            if self.skip_depth:
                self.skip_depth -= 1
            return
        if self.skip_depth:
            return
        if tag in self.open_tags:
            while self.open_tags:
                current = self.open_tags.pop()
                self.parts.append(f"</{current}>")
                if current == tag:
                    break

    def handle_data(self, data):
        if self.skip_depth or not data:
            return
        self.parts.append(escape(data, quote=False))

    def handle_comment(self, data):
        return

    def result(self) -> str:
        while self.open_tags:
            self.parts.append(f"</{self.open_tags.pop()}>")
        return "".join(self.parts)


def sanitize_signature_html(markup: str) -> str:
    markup = (markup or "")[:250_000]
    parser = SignatureSanitizer()
    parser.feed(markup)
    parser.close()
    return parser.result()
