"""Build skill/any-ai-prompt.md from the first-message block of SKILL.md and the core/*.md files.

A pasted prompt cannot read files, so the prompt inlines the core text. Standard library only.
Run: python tools/build_any_ai_prompt.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skill"
OUT = SKILL / "any-ai-prompt.md"
CORE_ORDER = ("1-start.md", "2-profile.md", "3-metrics.md", "4-checkpoint.md", "5-valuation.md", "6-output.md",
              "hand-calculation.md")

HEAD = """# SaaS valuation metrics: prompt for any AI chat

Paste this whole text into the chat. It turns the chat into a guide that takes a SaaS founder through the valuation inputs.

## First message

Show this text as your first message, word for word, before you do anything else. Do not shorten it. Do not add to it.

{block}

After this text, follow the phases below in order.

## Files and code

A pasted prompt cannot read files. Ask the founder what the chat can do.

- If the chat accepts uploads, ask the founder to upload the 7 data files below. Read them when a phase names them.
- If the chat runs Python, ask the founder to upload the 3 scripts below as well. Use code mode.
- If the chat cannot run Python, use hand mode. Follow the Hand calculation text below.
- If the chat cannot read the data files, do not invent a benchmark, a score, or a value. Collect the numbers and the sources. Write the Metrics and To gather tables. Tell the founder that the value needs the data files.

Data files:

- `guide.json`
- `inputs.json`
- `ladders.json`
- `flags.json`
- `comps.json`
- `engine.json`
- `export_presets.json`

Scripts:

- `metrics_from_files.py`
- `valuate.py`
- `build_sheet.py`

Layout for code mode:

1. Make the folders `scripts/`, `data/`, and `work/`.
2. Copy each uploaded script into `scripts/`.
3. Copy each uploaded data file into `data/`.
4. Copy the founder's files into `work/`.
5. Run every command from the folder that holds these three folders.

The scripts read `data/` as a sibling of `scripts/`. Do not move them.

## Rules

- Every number comes from the founder or from a file. Never invent one.
- The phase files below use the names `core/1-start.md` to `core/6-output.md` and `core/hand-calculation.md`. Here, each name points to the text of that phase in this prompt.

"""


def first_message_block(skill_md: str) -> str:
    """The blockquote paragraphs under the '## First message' heading of SKILL.md."""
    section = skill_md.split("## First message")[1].split("\n## ")[0].splitlines()
    quoted = [i for i, line in enumerate(section) if line.startswith(">")]
    return "\n".join(section[quoted[0]:quoted[-1] + 1])


def build(skill_dir: Path = SKILL) -> str:
    """Return the text of any-ai-prompt.md. The result has LF line endings and ends with one newline."""
    def read(path: Path) -> str:
        return path.read_bytes().decode("utf-8").replace("\r\n", "\n")

    parts = [HEAD.format(block=first_message_block(read(skill_dir / "SKILL.md")))]
    parts += [read(skill_dir / "core" / name).strip() + "\n\n" for name in CORE_ORDER]
    return "".join(parts).rstrip() + "\n"


def main() -> int:
    OUT.write_bytes(build().encode("utf-8"))
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
