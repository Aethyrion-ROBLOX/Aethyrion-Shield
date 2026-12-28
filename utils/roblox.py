"""
utils/roblox.py
=================
Obfuscate every script embedded in a Roblox place/model file, in place,
without disturbing anything else in the file.

Roblox saves games/models in two families of format:

  * **XML**  -- `.rbxlx` (place) and `.rbxmx` (model). Human-readable XML;
    every Script / LocalScript / ModuleScript stores its Lua/Luau source
    in a `<ProtectedString name="Source">...</ProtectedString>` element
    (wrapped in `<![CDATA[ ... ]]>`). This module fully supports these.

  * **binary** -- `.rbxl` (place) and `.rbxm` (model). A proprietary,
    chunked binary format (magic bytes `<roblox!`). Rewriting it safely is
    out of scope for a stdlib-only tool and guessing at it risks corrupting
    the whole place, so this module refuses it with a clear message.

How the XML rewrite preserves everything but the scripts
--------------------------------------------------------
The document is NOT round-tripped through a DOM serializer (that would drop
comments and processing instructions, and can rewrite Roblox's namespaced
root attributes with `ns0:`-style prefixes). Instead:

  1. The text is first parsed with ElementTree purely to VALIDATE that it is
     well-formed XML and to count how many `Source` elements it contains
     (a cross-check against step 2). A parse failure is reported as a
     malformed-XML error, distinct from the binary-format rejection.
  2. The actual rewrite is targeted surgery on each
     `<ProtectedString name="Source">...</ProtectedString>` block in the
     raw text: only the bytes *between* those open/close tags change. The
     XML declaration, any `<!-- comments -->`, `<?processing instructions?>`,
     namespace declarations, attribute order and all whitespace/formatting
     are therefore preserved exactly. A UTF-8 BOM, if present, is detected,
     decoded, and re-emitted.

Scripts are Luau, so each embedded source is obfuscated with `luau=True`
forced on regardless of the caller's options (the one option this module
overrides, and it says so in the report). If an individual script fails to
obfuscate, it is left untouched AND recorded as a failure (scripts_failed),
so a partial result is never reported as a clean success.
"""

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import List, Tuple

from .pipeline import obfuscate, ObfuscateOptions


# Roblox binary place/model files begin with this magic (the XML ones begin
# with "<roblox " or an "<?xml" declaration, never "<roblox!").
_BINARY_MAGIC = b"<roblox!"
_UTF8_BOM_BYTES = b"\xef\xbb\xbf"

# The tag NAME at the start of an open tag. The attributes that follow are
# parsed by a dedicated quote-aware scanner (_match_source_open_tag), NOT a
# regex -- a regex keyed on `>` would stop at a `>` sitting inside a quoted
# attribute value (e.g. `custom="a > b"`), and a regex keyed on quotes still
# can't robustly handle every ordering/spacing. The matching close tag is
# then found by a CDATA/comment/PI-aware scan (see _find_source_spans), so a
# `</ProtectedString>` inside the Lua source is never mistaken for it.
_TAGNAME_RE = re.compile(r"(?:ProtectedString|string)\b")

_WS = " \t\r\n"


def _skip_bracketed_decl(text: str, i: int) -> int:
    """`text[i:]` starts with a `<!...>` markup declaration that is NOT a
    comment or CDATA (in practice a `<!DOCTYPE ...>`). Return the index just
    past its closing top-level `>`, correctly honouring quoted strings
    (which may contain `>`), an internal subset `[ ... ]` (which may itself
    contain declarations and comments), and comments inside that subset."""
    n = len(text)
    j = i + 2
    depth = 0
    while j < n:
        c = text[j]
        if c in ("'", '"'):
            q = c
            j += 1
            while j < n and text[j] != q:
                j += 1
            j += 1
            continue
        if text.startswith("<!--", j):
            e = text.find("-->", j + 4)
            j = (e + 3) if e != -1 else n
            continue
        if c == "[":
            depth += 1
        elif c == "]":
            depth = max(0, depth - 1)
        elif c == ">" and depth == 0:
            return j + 1
        j += 1
    return n


def _match_source_open_tag(text: str, i: int):
    """If `text[i:]` is the open tag of a `<ProtectedString name="Source">`
    or `<string name="Source">` element, return `(tag, body_start)` where
    `body_start` is the index just past the tag's `>`. Otherwise None.

    This is a small, quote-aware tag parser: after the tag name it reads
    `attr = "value"` / `attr = 'value'` pairs (any order, any whitespace,
    either quote style) and finds the tag's real `>` -- a `>` inside a
    quoted value never terminates it. A self-closing `/>` tag has no body
    and is not a Source we rewrite, so it returns None."""
    m = _TAGNAME_RE.match(text, i + 1)
    if not m:
        return None
    tag = m.group(0)
    j = m.end()
    n = len(text)
    attrs = {}
    while j < n:
        c = text[j]
        if c in _WS:
            j += 1
            continue
        if c == ">":
            return (tag, j + 1) if attrs.get("name") == "Source" else None
        if c == "/":
            return None  # self-closing: no body to rewrite
        if c == "<":
            return None  # malformed open tag
        name_start = j
        while j < n and text[j] not in _WS and text[j] not in "=/>":
            j += 1
        attr_name = text[name_start:j]
        while j < n and text[j] in _WS:
            j += 1
        if j < n and text[j] == "=":
            j += 1
            while j < n and text[j] in _WS:
                j += 1
            if j < n and text[j] in ("'", '"'):
                q = text[j]
                j += 1
                v0 = j
                while j < n and text[j] != q:
                    j += 1
                attrs[attr_name] = text[v0:j]
                j += 1
            else:  # unquoted value (not valid XML, but handle leniently)
                v0 = j
                while j < n and text[j] not in _WS and text[j] != ">":
                    j += 1
                attrs[attr_name] = text[v0:j]
        else:
            attrs[attr_name] = None  # valueless attribute
    return None

_XML_UNESCAPE = (
    ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&apos;", "'"), ("&amp;", "&"),
)


class RobloxFormatError(Exception):
    """The input isn't a Roblox XML file this module can safely rewrite
    (binary .rbxl/.rbxm, malformed XML, or not a Roblox file at all). The
    message explains what to do instead."""


@dataclass
class RobloxReport:
    scripts_found: int = 0
    scripts_obfuscated: int = 0
    scripts_skipped_empty: int = 0
    scripts_failed: int = 0
    per_script: List[dict] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """True only if nothing failed. main.py uses this to avoid ever
        reporting a clean success when a script was left unobfuscated."""
        return self.scripts_failed == 0 and not self.errors


def detect_format(raw: bytes) -> str:
    """Return 'binary', 'xml', or 'unknown' from the file's leading bytes,
    tolerating a leading UTF-8 BOM, leading whitespace, and any valid XML
    prolog content (an `<?xml?>` declaration, `<!-- comments -->`, and
    `<?processing instructions?>`) before the `<roblox>` root."""
    b = raw[len(_UTF8_BOM_BYTES):] if raw.startswith(_UTF8_BOM_BYTES) else raw
    b = b.lstrip()
    if b.startswith(_BINARY_MAGIC):
        return "binary"
    # Decode a head (prologs are tiny) and skip whitespace / comments /
    # processing instructions / DOCTYPE declarations before the root, so a
    # `<!-- -->`, `<?pi?>`, `<?xml?>` or `<!DOCTYPE ...>` prolog is accepted.
    head = b[:65536].decode("utf-8", "replace")
    j = _skip_prolog(head)
    rest = head[j:]
    while rest[:1] in (" ", "\t", "\r", "\n"):
        rest = rest[1:]
    if rest.startswith("<roblox"):
        return "xml"
    return "unknown"


def _skip_prolog(s: str) -> int:
    """Return the index of the first non-prolog character in `s`, skipping
    leading whitespace, comments, processing instructions (including the
    `<?xml?>` declaration) and DOCTYPE declarations."""
    n = len(s)
    j = 0
    while j < n:
        while j < n and s[j] in _WS:
            j += 1
        if s.startswith("<!--", j):
            e = s.find("-->", j + 4)
            if e == -1:
                return j
            j = e + 3
            continue
        if s.startswith("<![CDATA[", j):   # not valid in a prolog; stop
            break
        if s.startswith("<!", j):          # DOCTYPE / other markup decl
            j = _skip_bracketed_decl(s, j)
            continue
        if s.startswith("<?", j):          # PI or <?xml?> declaration
            e = s.find("?>", j + 2)
            if e == -1:
                return j
            j = e + 2
            continue
        break
    return j


def is_roblox_path(path: str) -> bool:
    low = path.lower()
    return low.endswith((".rbxlx", ".rbxmx", ".rbxl", ".rbxm"))


def _xml_unescape(s: str) -> str:
    # '&amp;' must be undone LAST so an escaped '&lt;' written as '&amp;lt;'
    # survives; the table ends with &amp; for exactly that reason.
    for ent, ch in _XML_UNESCAPE:
        s = s.replace(ent, ch)
    return s


def _decode_source_body(body: str) -> str:
    """Turn the raw characters between a Source element's tags into the
    actual Lua text, with correct XML semantics:

      * CDATA section content is taken verbatim,
      * ordinary text is XML-unescaped,
      * **comments (`<!-- -->`) and processing instructions (`<? ?>`) are
        skipped entirely** -- they are NOT character data and must never
        be injected into the Lua source,
      * and all of the above are kept in document order, so a body split
        across several CDATA sections (what _cdata_wrap emits for a literal
        `]]>`), or text mixed with CDATA, reassembles exactly.

    This matches what a real XML parser reports as the element's character
    data. (The main pipeline uses ElementTree's own decoding as the
    authoritative source; this mirrors it and is used as a helper/check.)"""
    out = []
    i, n = 0, len(body)
    while i < n:
        if body.startswith("<![CDATA[", i):
            end = body.find("]]>", i + 9)
            if end == -1:
                out.append(body[i + 9:])
                break
            out.append(body[i + 9:end])
            i = end + 3
        elif body.startswith("<!--", i):
            end = body.find("-->", i + 4)
            i = (end + 3) if end != -1 else n          # drop the comment
        elif body.startswith("<?", i):
            end = body.find("?>", i + 2)
            i = (end + 2) if end != -1 else n          # drop the PI
        else:
            nxt = n
            for marker in ("<![CDATA[", "<!--", "<?"):
                p = body.find(marker, i)
                if p != -1 and p < nxt:
                    nxt = p
            out.append(_xml_unescape(body[i:nxt]))
            i = nxt
    return "".join(out)


def _cdata_wrap(text: str) -> str:
    """Wrap `text` in a CDATA section, correctly splitting any literal
    `]]>` sequence (the one sequence a CDATA body may not contain) across
    two CDATA sections -- the standard, loss-free way to do it."""
    safe = text.replace("]]>", "]]]]><![CDATA[>")
    return "<![CDATA[" + safe + "]]>"


def _find_source_spans(text):
    """Scan the whole document, honouring XML structure, and return a list
    of (tag, open_start, body_start, close_start, close_end) tuples -- one
    per `<ProtectedString name="Source"> ... </ProtectedString>` element.

    The scan skips over CDATA sections and comments as opaque regions, both
    at the top level (so a Source open tag that only *appears* inside a
    CDATA string is never matched) and while looking for a Source element's
    matching close tag (so a `</ProtectedString>` that appears inside the
    Lua source -- in a string literal, a `--` comment, or a `[[ ]]` long
    string, all of which live inside the CDATA -- is NOT mistaken for the
    real closing tag). This is what makes the rewrite robust where a single
    regex is not."""
    spans = []
    n = len(text)
    i = 0
    while i < n:
        if text.startswith("<![CDATA[", i):
            e = text.find("]]>", i + 9)
            i = (e + 3) if e != -1 else n
            continue
        if text.startswith("<!--", i):
            e = text.find("-->", i + 4)
            i = (e + 3) if e != -1 else n
            continue
        if text.startswith("<?", i):          # processing instruction / <?xml?>
            e = text.find("?>", i + 2)
            i = (e + 2) if e != -1 else n
            continue
        if text.startswith("<!", i):          # DOCTYPE / other markup decl
            i = _skip_bracketed_decl(text, i)
            continue
        if text[i] == "<":
            matched = _match_source_open_tag(text, i)
            if matched:
                tag, body_start = matched
                k = body_start
                close_start = close_end = None
                while k < n:
                    if text.startswith("<![CDATA[", k):
                        e = text.find("]]>", k + 9)
                        k = (e + 3) if e != -1 else n
                        continue
                    if text.startswith("<!--", k):
                        e = text.find("-->", k + 4)
                        k = (e + 3) if e != -1 else n
                        continue
                    if text.startswith("<?", k):   # PI inside the element body
                        e = text.find("?>", k + 2)
                        k = (e + 2) if e != -1 else n
                        continue
                    if text.startswith("</" + tag, k):
                        j = k + 2 + len(tag)
                        while j < n and text[j] in " \t\r\n":
                            j += 1
                        if j < n and text[j] == ">":
                            close_start, close_end = k, j + 1
                            break
                    k += 1
                if close_start is not None:
                    spans.append((tag, i, body_start, close_start, close_end))
                    i = close_end
                    continue
            i += 1
            continue
        i += 1
    return spans


def obfuscate_rbxlx(raw_text: str, opts: ObfuscateOptions,
                    had_bom: bool = False) -> "Tuple[str, RobloxReport]":
    """Obfuscate every embedded script Source in a Roblox XML document.
    Returns (new_xml_text, report). Raises RobloxFormatError if the text is
    not well-formed XML.

    Extraction and positioning are kept strictly separate, and must agree:

      * **What the Lua source IS** comes from ElementTree -- a real XML
        parser. `element.text` is the element's character data with correct
        XML semantics: text nodes and CDATA merged in order, comments and
        processing instructions excluded, entities unescaped. This is the
        authoritative source handed to the obfuscator.

      * **WHERE to splice the result** comes from the CDATA/comment/PI-aware
        span scanner, which never matches a Source-looking tag inside a
        CDATA section, comment or PI.

    The parser's Source elements and the scanner's spans are matched up in
    document order and MUST be equal in number. If they disagree (an
    unusual shape one side handles differently), the document is returned
    completely UNMODIFIED with an error recorded -- a partially-rewritten
    document is never returned as success."""
    report = RobloxReport()

    try:
        root = ET.fromstring(raw_text)
    except ET.ParseError as exc:
        raise RobloxFormatError(
            f"This file is not well-formed XML ({exc}). It may be corrupted, "
            f"truncated, or not actually a Roblox XML file. (If it is the "
            f"BINARY .rbxl/.rbxm format, re-save it from Studio as .rbxlx.)"
        )

    et_sources = [el for el in root.iter()
                  if el.tag in ("ProtectedString", "string") and el.get("name") == "Source"]
    spans = _find_source_spans(raw_text)

    # The parser and the scanner must agree on which/how many Source
    # elements exist. If not, do NOT touch the document.
    if len(spans) != len(et_sources):
        report.scripts_found = len(et_sources)
        report.errors.append(
            f"aborted without modifying the file: the XML parser found "
            f"{len(et_sources)} Source element(s) but the text scanner found "
            f"{len(spans)}. This document has a shape the two don't agree on; "
            f"nothing was changed so the file cannot be corrupted."
        )
        out = ("\ufeff" + raw_text) if had_bom else raw_text
        return out, report

    luau_opts_dict = {**opts.__dict__, "luau": True}

    # Rebuild the document, replacing only each Source element's BODY and
    # splicing the untouched surrounding text (declaration, comments, PIs,
    # namespaces, every other element and all formatting) back verbatim.
    parts = []
    pos = 0
    for idx, ((tag, open_start, body_start, close_start, close_end), el) in \
            enumerate(zip(spans, et_sources)):
        report.scripts_found += 1
        parts.append(raw_text[pos:body_start])  # up to and including the open tag
        source = el.text or ""                  # authoritative XML character data
        if not source.strip():
            report.scripts_skipped_empty += 1
            parts.append(raw_text[body_start:close_start])  # leave empty as-is
        else:
            try:
                new_src, sub = obfuscate(source, ObfuscateOptions(**luau_opts_dict))
            except Exception as exc:  # one bad script must never nuke the file
                report.scripts_failed += 1
                report.errors.append(
                    f"script #{idx}: obfuscation failed "
                    f"({type(exc).__name__}: {exc}); left UNCHANGED"
                )
                report.per_script.append({"index": idx, "ok": False, "error": str(exc)})
                parts.append(raw_text[body_start:close_start])
            else:
                report.scripts_obfuscated += 1
                report.per_script.append({
                    "index": idx, "ok": True,
                    "input_bytes": sub.input_bytes, "output_bytes": sub.output_bytes,
                })
                parts.append(_cdata_wrap(new_src))
        parts.append(raw_text[close_start:close_end])  # the close tag
        pos = close_end
    parts.append(raw_text[pos:])
    out = "".join(parts)

    # Validate the REBUILT document: our surgery only ever swaps one valid
    # CDATA body for another, so this should always pass -- but if a bug
    # ever broke well-formedness, fail loudly instead of writing bad XML.
    try:
        ET.fromstring(out)
    except ET.ParseError as exc:
        raise RobloxFormatError(
            f"Internal error: the rewritten Roblox XML is no longer "
            f"well-formed ({exc}). Nothing was written. Please report this "
            f"file so it can be fixed; your original file is untouched."
        )

    if had_bom:
        out = "\ufeff" + out
    return out, report


def process_roblox_file(raw_bytes: bytes, opts: ObfuscateOptions
                        ) -> "Tuple[str, RobloxReport]":
    """Top-level entry: decide the format, decode (BOM-aware) and dispatch.
    Raises RobloxFormatError for the binary format or an unrecognised/
    non-UTF-8 file (each with an actionable message)."""
    fmt = detect_format(raw_bytes)
    if fmt == "binary":
        raise RobloxFormatError(
            "This is a BINARY Roblox file (.rbxl/.rbxm). Aethyrion Shield can "
            "only rewrite the XML format safely. In Roblox Studio, use "
            "File -> Save to File As and choose the '*.rbxlx' / '*.rbxmx' "
            "(Roblox XML) type, then run this tool on that file. (Or obfuscate "
            "the individual .lua/.luau scripts directly.)"
        )
    if fmt == "unknown":
        raise RobloxFormatError(
            "This doesn't look like a Roblox place/model file (no <roblox> "
            "root element). If it's a plain Lua/Luau script, run it directly "
            "without the Roblox path."
        )

    had_bom = raw_bytes.startswith(_UTF8_BOM_BYTES)
    try:
        # utf-8-sig transparently strips a leading BOM if present.
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise RobloxFormatError(
            f"This Roblox XML file is not valid UTF-8 ({exc}). Re-save it as "
            f"UTF-8 and try again."
        )
    return obfuscate_rbxlx(text, opts, had_bom=had_bom)
