#!/usr/bin/env python3
"""
semgrep_asciidoc.py — Convert semgrep output to an AsciiDoc summary table.

Usage:
    python3 semgrep_asciidoc.py semgrep_output.txt
    semgrep ... | python3 semgrep_asciidoc.py

Each finding block in semgrep output contains:
  - A source file path line  (e.g.  sources/com/example/Foo.java)
  - A "Details: https://sg.run/XXXX" line

The script extracts those two fields, looks up the URL in a built-in
description table, and emits an AsciiDoc table.

If a URL is not in the lookup table the short code (e.g. "W8zA") is used
as a fallback description so the table is always complete.
"""

import re
import sys

# ---------------------------------------------------------------------------
# URL → short description lookup table
# Add new entries here as you encounter new Semgrep rule URLs.
# Keep descriptions ≤8 words.
# ---------------------------------------------------------------------------
URL_DESCRIPTIONS: dict[str, str] = {
    "https://sg.run/W8zA": "Unencrypted socket",
    "https://sg.run/NwBp": "Cryptographically weak random number generation",
    "https://sg.run/Ek0A": "Object deserialization",
    "https://sg.run/GePy": "Empty Trust Manager",
    "https://sg.run/ryJn": "Use of insecure MD5 hashing algorithm",
    "https://sg.run/bXNp": "Use of insecure SHA1 hashing algorithm",
    "https://sg.run/1Z7D": "Bad hex conversion",
    "https://sg.run/4x7E": "Insecure SSL Context",
    "https://sg.run/PJ0p": "Custom Message Digest",
    "https://sg.run/nd2O": "LDAP Injection",
    "https://sg.run/BkB5": "Static Initialization Vectors",
}

# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------

# A source file path: starts at column 0 (possibly with leading whitespace
# that we strip) and matches a path beginning with "sources/".
RE_SOURCE = re.compile(r"^\s*(sources/\S+\.(?:java|kt|py|js|ts|rb|go|cs|cpp|c|h))\s*$")

# The Details URL line.
RE_DETAILS = re.compile(r"^\s*Details:\s*(https://sg\.run/\S+?)\s*$")


def parse(text: str) -> list[tuple[str, str]]:
    """
    Return a list of (source_path, details_url) pairs, in order of appearance.
    A source path is associated with the Details URL that follows it before the
    next source path (or end of input).
    """
    findings: list[tuple[str, str]] = []
    current_source: str | None = None

    for line in text.splitlines():
        m_src = RE_SOURCE.match(line)
        if m_src:
            current_source = m_src.group(1)
            continue

        if current_source is not None:
            m_det = RE_DETAILS.match(line)
            if m_det:
                findings.append((current_source, m_det.group(1)))
                # Keep current_source — same file can have multiple findings.
                # It will be replaced when the next source line is seen.
                current_source = current_source  # explicit no-op for clarity

    return findings


# ---------------------------------------------------------------------------
# Table rendering
# ---------------------------------------------------------------------------

HEADER_PREAMBLE = """\
.Issues Identified by Semgrep
[[mobile-methodology-static-code-analysis-semgrep-summary]]
[cols="30,20"]
|===="""

HEADER_FOOTER = "|===="


def render_table(findings: list[tuple[str, str]]) -> str:
    if not findings:
        return "(no findings)"

    # Build the decorated file names: _path_
    decorated = [f"_{src}_" for src, _ in findings]

    # Column 1 content width: widest of the decorated paths or "File" header.
    col1 = max(max(len(d) for d in decorated), len("File"))

    lines: list[str] = [HEADER_PREAMBLE]

    # Column header row (blank line separates it from data rows in AsciiDoc)
    lines.append(f"| {'File':<{col1}} | Issue")
    lines.append("")  # blank line = AsciiDoc table header separator

    for (src, url), deco in zip(findings, decorated):
        desc = URL_DESCRIPTIONS.get(url)
        if desc is None:
            # Fallback: extract the short code from the URL
            desc = url.rsplit("/", 1)[-1]
        link = f"{url}[{desc}]"
        lines.append(f"| {deco:<{col1}} | {link}")

    lines.append(HEADER_FOOTER)
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    if len(sys.argv) == 2:
        path = sys.argv[1]
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError as exc:
            sys.exit(f"Error reading {path!r}: {exc}")
    elif not sys.stdin.isatty():
        text = sys.stdin.read()
    else:
        sys.exit(
            "Usage: semgrep_asciidoc.py <file>\n"
            "       semgrep ... | semgrep_asciidoc.py"
        )

    findings = parse(text)
    print(render_table(findings))


if __name__ == "__main__":
    main()
