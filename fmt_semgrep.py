#!/usr/bin/env python3
"""
Reformat semgrep output to fit in an 80-column terminal.

Transformations applied
  - Source-file paths    → left-aligned (no indent)
  - Rule-ID lines        → left-aligned; "❯❱" replaced with ">>"
  - Body content         → 5-space indent
  - "❰❰ Blocking ❱❱"    → "<< Blocking >>"
  - Prose / description  → fragmented input lines are joined and re-wrapped at 80
  - Code lines           → 5-space indent; continuation lines indented 4 more spaces
  - Details / Autofix /
    separator / hidden   → 5-space indent, passed through as-is

Usage:
    python3 fmt_semgrep.py semgrep_output.txt
    semgrep ... | python3 fmt_semgrep.py
"""

import re
import sys
import textwrap

WIDTH     = 80
INDENT    = "     "       # 5 spaces  – body / prose / code
CODE_CONT = "         "   # 9 spaces  – code-line continuation (5 + 4)


# ── classifiers ────────────────────────────────────────────────────────────────

def raw_indent(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def is_source_path(s: str) -> bool:
    return bool(re.match(r"(?:sources?|src)/\S", s))


def is_rule_id(s: str) -> bool:
    return s.startswith("❯❱ ") or s.startswith(">> ")


def is_blocking(s: str) -> bool:
    return "❰❰ Blocking ❱❱" in s or "<< Blocking >>" in s


def is_code_line(s: str) -> bool:
    """Numbered code line  e.g. '55┆ foo()'"""
    return bool(re.match(r"\d+┆", s))


def is_separator(s: str) -> bool:
    """Semgrep ⋮┆──── separator between code blocks"""
    return s.startswith("⋮┆")


def is_autofix(s: str) -> bool:
    return s.startswith("▶▶┆")


def is_hidden(s: str) -> bool:
    return bool(re.match(r"\[hid \d+", s))


def is_details(s: str) -> bool:
    return s.startswith("Details:")


# ── formatters ─────────────────────────────────────────────────────────────────

def rewrap(text: str, indent: str = INDENT, width: int = WIDTH) -> str:
    """Collapse internal whitespace and re-wrap prose to `width` columns."""
    return textwrap.fill(
        re.sub(r"\s+", " ", text).strip(),
        width=width,
        initial_indent=indent,
        subsequent_indent=indent,
        break_long_words=True,
        break_on_hyphens=False,
    )


def format_code(marker: str, content: str) -> list[str]:
    """
    Produce one or more output lines for a code line.
    First line:  INDENT + marker + ' ' + content (up to WIDTH chars)
    Subsequent:  CODE_CONT + remaining content
    """
    prefix = INDENT + marker + " "
    avail  = WIDTH - len(prefix)
    lines  = []

    if len(content) <= avail:
        lines.append(prefix + content)
    else:
        lines.append(prefix + content[:avail])
        rest    = content[avail:]
        avail_c = WIDTH - len(CODE_CONT)
        while rest:
            lines.append(CODE_CONT + rest[:avail_c])
            rest = rest[avail_c:]

    return lines


# ── main processor ─────────────────────────────────────────────────────────────

def process(raw_lines: list[str]) -> list[str]:
    out = []
    i   = 0
    n   = len(raw_lines)

    while i < n:
        raw = raw_lines[i]
        s   = raw.strip()

        # blank line
        if not s:
            out.append("")
            i += 1
            continue

        # source file path  (no indent in output)
        if is_source_path(s):
            out.append(s)
            i += 1
            continue

        # rule ID  (no indent; replace arrow glyph)
        if is_rule_id(s):
            out.append(re.sub(r"^❯❱ ", ">> ", s))
            i += 1
            continue

        # blocking marker
        if is_blocking(s):
            out.append(INDENT + "<< Blocking >>")
            i += 1
            continue

        # autofix hint  ▶▶┆ Autofix ▶ "..."
        if is_autofix(s):
            out.append(INDENT + s)
            i += 1
            continue

        # code-block separator  ⋮┆──────
        if is_separator(s):
            out.append(INDENT + s)
            i += 1
            continue

        # [hid N additional lines ...]
        if is_hidden(s):
            out.append(INDENT + s)
            i += 1
            continue

        # Details: URL  – always standalone (don't merge into description)
        if is_details(s):
            out.append(INDENT + s)
            i += 1
            continue

        # numbered code line  e.g.  "55┆ foo()"
        m = re.match(r"^(\d+┆)\s*(.*)", s)
        if m:
            marker  = m.group(1)
            content = m.group(2).rstrip()
            base_in = raw_indent(raw)

            # absorb continuation lines (deeper raw indent, not a new code line)
            j = i + 1
            while j < n:
                nxt = raw_lines[j]
                ns  = nxt.strip()
                if not ns:
                    break
                if raw_indent(nxt) <= base_in:
                    break
                if is_code_line(ns) or is_source_path(ns) or is_rule_id(ns):
                    break
                content += " " + ns
                j += 1

            out.extend(format_code(marker, content.strip()))
            i = j
            continue

        # prose / description  – join consecutive same-indent lines, re-wrap
        base_in = raw_indent(raw)
        parts   = [s]
        j       = i + 1
        while j < n:
            nxt = raw_lines[j]
            ns  = nxt.strip()
            if not ns:
                break
            if any(f(ns) for f in (
                is_source_path, is_rule_id, is_blocking,
                is_code_line,   is_separator, is_autofix,
                is_hidden,      is_details,
            )):
                break
            # stop if significantly deeper indent (orphaned code continuation)
            if raw_indent(nxt) > base_in + 4:
                break
            parts.append(ns)
            j += 1

        out.append(rewrap(" ".join(parts)))
        i = j

    return out


# ── entry point ────────────────────────────────────────────────────────────────

def main() -> None:
    if len(sys.argv) > 1:
        with open(sys.argv[1], "r", encoding="utf-8") as fh:
            raw = fh.read().splitlines()
    else:
        raw = sys.stdin.read().splitlines()

    for line in process(raw):
        print(line)


if __name__ == "__main__":
    main()
