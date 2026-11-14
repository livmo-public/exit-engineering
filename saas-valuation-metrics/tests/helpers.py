"""Shared helpers for the content tests.

The sentence splitter is a copy of the one in qoe-readiness/tests/helpers.py. Each tool folder stays
self-contained, so this folder does not import across folders.
"""
import re

MAX_WORDS = 25


def sentences(text: str, skip_quotes: bool = False) -> list[str]:
    """Split markdown into sentences. A list item is its own unit. Code fences and headings are dropped."""
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    units: list[str] = []
    for block in re.split(r"\n\s*\n", text):
        current: list[str] = []
        for line in block.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            if skip_quotes and stripped.startswith(">"):
                continue
            if re.match(r"^([-*]|\d+\.)\s", stripped):
                if current:
                    units.append(" ".join(current))
                    current = []
                stripped = re.sub(r"^([-*]|\d+\.)\s+(\[[ x]\]\s+)?", "", stripped)
            current.append(stripped)
        if current:
            units.append(" ".join(current))
    out: list[str] = []
    for unit in units:
        unit = re.sub(r"https?://\S+", "URL", unit)
        out.extend(s for s in re.split(r"(?<=[.!?])\"?\s+(?=[A-Z0-9\"(`$])", unit) if s.strip())
    return out


def long_sentences(text: str, limit: int = MAX_WORDS, skip_quotes: bool = False) -> list[str]:
    return [s for s in sentences(text, skip_quotes) if len(s.split()) > limit]
