"""Tests for the folder README, the root README row and FAQ, and the licenses."""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent
README = ROOT / "README.md"
ROOT_README = REPO / "README.md"
GPT_MD = ROOT / "skill" / "gpt-instructions.md"
LINK = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)\)")
MAX_WORDS = 25
START_TEXT = (
    "This skill was designed by LIVMO. LIVMO is not responsible for its output. "
    "You supply the offer and the files and approve every number, and the results are yours. "
    "The skill estimates your take-home cash from an offer. "
    "It gives no tax, legal, or accounting advice."
)
SECTIONS = ["Start text", "Files", "Install", "Sample company", "Before you rely on it", "Next step",
            "License"]
ROUTES = ["Claude.ai", "Claude Code", "ChatGPT custom GPT"]
ROOT_ROW = ("| [Take-Home Cash](take-home-cash/) | Owners with an offer or a sale in view | If I accept "
            "this offer, how much cash do I take home, on closing day and in total? | Skill for "
            "Claude and ChatGPT, Excel workbook |")
FAQ_HEADING = "### How much of my sale price do I take home?"
ISSUES = "https://github.com/livmo-public/exit-engineering/issues"
CALENDLY = "https://calendly.com/khaledazar/exit-builder"
MIT = "Copyright (c) 2026 LIVMO"


def _text(path: Path = README) -> str:
    return path.read_text(encoding="utf-8")


def _flat(path: Path = README) -> str:
    return " ".join(_text(path).split())


def _section(name: str, text: str | None = None) -> str:
    body = text if text is not None else _text()
    return body.split(f"\n## {name}\n", 1)[1].split("\n## ", 1)[0]


def _links(path: Path) -> list[str]:
    targets = [t.split("#")[0] for t in LINK.findall(_text(path))
               if not t.startswith(("http://", "https://", "mailto:"))]
    return [t for t in targets if t]


def _sentences(text: str) -> list[str]:
    """Split markdown into sentences. A list item or a table cell is its own unit."""
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"https?://\S+", "URL", text)
    units: list[str] = []
    for block in re.split(r"\n\s*\n", text):
        current: list[str] = []
        for line in block.splitlines():
            line = line.strip()
            if not line or line.startswith("#") or re.fullmatch(r"\|[-| ]+\|", line):
                continue
            if line.startswith("|"):
                units.extend(cell.strip() for cell in line.strip("|").split("|"))
                continue
            if re.match(r"^([-*]|\d+\.)\s", line):
                if current:
                    units.append(" ".join(current))
                    current = []
                line = re.sub(r"^([-*]|\d+\.)\s+", "", line)
            current.append(line.lstrip("> "))
        if current:
            units.append(" ".join(current))
    out: list[str] = []
    for unit in units:
        out.extend(s for s in re.split(r"(?<=[.!?])\"?\s+(?=[A-Z0-9\"(`$])", unit) if s.strip())
    return out


def _gpt_files() -> list[str]:
    section = _text(GPT_MD).split("## Knowledge files", 1)[1].split("\n## ", 1)[0]
    return re.findall(r"`(?:core/|data/)?([\w.-]+\.(?:md|json|zip))`", section)


def test_readme_sections_and_links():
    text = _text()
    assert re.findall(r"^## (.+)$", text, flags=re.M) == SECTIONS
    assert re.findall(r"^### (.+)$", _section("Install"), flags=re.M) == ROUTES
    links = _links(README)
    assert links
    for link in links:
        assert (ROOT / link).exists(), link
    for target in ("dist/take-home-cash-skill.zip", "dist/take-home-cash-gpt-scripts.zip",
                   "examples/sample-co/take-home-cash-workbook.xlsx"):
        assert target in links, target


def test_readme_intro_and_status():
    intro = _text().split("\n## ", 1)[0]
    assert intro.startswith("# Take-Home Cash\n")
    assert "Status: untested. We are looking for feedback." in intro
    assert "Last updated: December 8, 2026." in intro
    assert "If I accept this offer, how much cash do I take home, on closing day and in total?" in intro
    assert "in progress" not in _flat().lower()


def test_readme_has_the_start_text_verbatim():
    assert START_TEXT in _flat()
    assert START_TEXT in " ".join(_section("Start text").replace(">", " ").split())


def test_readme_sample_section():
    sample = _section("Sample company")
    flat = " ".join(sample.split())
    assert "Sample Co." in flat and "synthetic" in flat
    assert "python tools/make_sample.py" in sample
    assert (ROOT / "tools" / "make_sample.py").is_file()
    rows = [ln for ln in sample.splitlines() if re.match(r"^\| (Headline price|Holdback|Earnout|Deferred|"
                                                        r"Working capital|Fees|Tax estimate|Cash on)", ln)]
    assert len(rows) == 8
    assert "| Step | Amount |" in sample
    assert sample.rstrip().count("| Cash on closing day | $2,300,000 |") == 1
    assert "QSBS exclusion" in flat and "Confirm every tax number with a tax advisor." in flat
    assert "supports owners outside the US only with 3 override rates" in flat
    assert "It cannot estimate a non-US C corp asset sale." in flat


def test_readme_install_chatgpt_lists_the_14_knowledge_files():
    names = _gpt_files()
    assert len(names) == 14
    install = _section("Install")
    for name in names:
        assert f"`{name}`" in install, name
    assert "take-home-cash-gpt-scripts.zip" in install and "Code Interpreter" in install
    assert "skill/gpt-instructions.md" in install
    assert "~/.claude/skills/" in install and "Settings" in install


def test_readme_before_you_rely_on_it():
    flat = " ".join(_section("Before you rely on it").split())
    for item in ("real offer", "live session", "Google Sheets"):
        assert item in flat, item
    assert ISSUES in _text() and CALENDLY in _section("Next step")


def test_readme_license_section():
    flat = " ".join(_section("License").split())
    assert "MIT License" in flat and "skill/LICENSE" in flat and "tools/LICENSE" in flat


def test_readme_sentences_at_most_25_words():
    long = [s for s in _sentences(_text()) if len(s.split()) > MAX_WORDS]
    assert long == []


def test_readme_has_no_dashes_or_other_brands():
    text = _text()
    assert "—" not in text and "–" not in text
    for brand in ("Gusto", "QuickBooks", "Xero", "Stripe"):
        assert brand not in text, brand


def test_readme_headings_are_bare_noun_phrases():
    for heading in re.findall(r"^#{2,3} (.+)$", _text(), flags=re.M):
        assert ":" not in heading and heading[0].isupper(), heading


def test_root_readme_row_and_faq():
    text = _text(ROOT_README)
    assert ROOT_ROW in text
    assert "[QoE Readiness](qoe-readiness/)" in text and "LIVMO is a tech-focused M&A advisory" in text
    assert FAQ_HEADING in text
    answer = text.split(FAQ_HEADING, 1)[1].split("\n###", 1)[0].split("\n## ", 1)[0]
    assert "(take-home-cash/)" in answer
    assert 2 <= len(_sentences(answer)) <= 4
    assert all(len(s.split()) <= MAX_WORDS for s in _sentences(answer))
    assert "Last updated: December 8, 2026." in text
    for link in _links(ROOT_README):
        assert (REPO / link).exists(), link


@pytest.mark.parametrize("folder", ["skill", "tools"])
def test_mit_license_files(folder):
    text = _text(ROOT / folder / "LICENSE")
    assert text.startswith("MIT License") and MIT in text
    assert "Permission is hereby granted, free of charge" in text
    assert 'THE SOFTWARE IS PROVIDED "AS IS"' in text


def test_license_scope_names_take_home_cash():
    flat = _flat(REPO / "LICENSE")
    assert "Creative Commons Attribution-NonCommercial-NoDerivatives 4.0" in flat
    assert "qoe-readiness/skill/" in flat and "saas-valuation-metrics/skill/" in flat
    for name in ("take-home-cash/skill/", "take-home-cash/tools/", "take-home-cash/tests/",
                 "take-home-cash/examples/", "take-home-cash/skill/LICENSE",
                 "take-home-cash/tools/LICENSE"):
        assert name in flat, name
    assert "licensed under the MIT License" in flat


def test_readme_claude_code_install_names_openpyxl():
    """M10: Claude Code runs the scripts on the owner's computer, so it needs openpyxl."""
    install = _section("Install")
    claude_code = install.split("### Claude Code", 1)[1].split("\n### ", 1)[0]
    assert "pip install openpyxl" in claude_code


def test_readme_chatgpt_uploads_the_zip_once():
    install = _section("Install")
    chatgpt = install.split("### ChatGPT custom GPT", 1)[1].split("| Knowledge file", 1)[0]
    steps = [line for line in chatgpt.splitlines() if re.match(r"\d+\. ", line)]
    uploads = [step for step in steps if "Upload" in step or "upload" in step]
    assert len(uploads) == 1, uploads
    assert "take-home-cash-gpt-scripts.zip" in uploads[0] and "Do not unzip it" in uploads[0]


def test_root_faq_first_sentence_has_a_verb():
    text = _text(ROOT_README)
    answer = text.split(FAQ_HEADING, 1)[1].split("\n###", 1)[0].strip()
    first = _sentences(answer)[0]
    assert first != "Usually less than the headline price."
    assert re.search(r"\b(is|are)\b", first), first
