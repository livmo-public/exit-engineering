"""Repo docs and licenses: the folder README, the root README row and FAQ entry, and the root LICENSE."""
import re
from pathlib import Path

import pytest

from helpers import long_sentences

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent
README = ROOT / "README.md"
LINK = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)\)")
LIABILITY = "Designed by LIVMO. LIVMO is not responsible for the output."
ROOT_ROW_LINK = "[SaaS Valuation Metrics](saas-valuation-metrics/)"
FAQ_HEADING = "### How do I calculate my SaaS metrics for a valuation?"
MIT_FOLDERS = ("saas-valuation-metrics/skill/", "saas-valuation-metrics/tools/", "saas-valuation-metrics/tests/",
               "saas-valuation-metrics/templates/")
DATE_LINE = re.compile(r"^Last updated: (January|February|March|April|May|June|July|August|September|October|"
                       r"November|December) \d{1,2}, \d{4}\.$", re.M)


def readme() -> str:
    return README.read_text(encoding="utf-8")


def flat(text: str) -> str:
    """Table cells as separate paragraphs, links as their text, for the sentence test."""
    def cells(match: re.Match) -> str:
        return "\n\n".join(c.strip() for c in match.group(1).split("|"))

    text = re.sub(r"^\|(.*)\|\s*$", cells, text, flags=re.M)
    return re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)


def test_readme_opens_with_the_liability_label():
    paragraphs = [p for p in readme().split("\n\n") if p.strip() and not p.startswith("#")]
    assert paragraphs[0].startswith(LIABILITY)


def test_readme_links_the_website():
    assert "[saasvaluation.livmo.com](https://saasvaluation.livmo.com)" in readme()


def test_readme_has_a_last_updated_line():
    assert DATE_LINE.search(readme())


def test_readme_links_resolve():
    links = [t.split("#")[0] for t in LINK.findall(readme()) if not t.startswith(("http://", "https://"))]
    assert links
    for link in links:
        if link:
            assert (ROOT / link).exists(), link


def test_readme_names_the_deliverables():
    text = readme()
    for needle in ("guidebook/saas-valuation-metrics-guidebook.pdf", "sop/saas-valuation-metrics-sop.md",
                   "dist/saas-valuation-metrics-skill.zip", "templates/saas-valuation-metrics-template.xlsx",
                   "examples/sample-saas-co/", "skill/gpt-instructions.md", "skill/any-ai-prompt.md"):
        assert needle in text, needle


def test_readme_sentences_at_most_25_words():
    assert long_sentences(flat(readme())) == []


def test_readme_has_no_em_or_en_dashes():
    assert "—" not in readme() and "–" not in readme()


def test_readme_license_line():
    text = readme()
    assert "CC BY-NC-ND 4.0" in text and "MIT" in text


def test_readme_names_no_real_company(denylist):
    text = readme().lower()
    assert [t for t in denylist if re.search(rf"\b{re.escape(t)}\b", text)] == []


def test_root_readme_row():
    text = (REPO / "README.md").read_text(encoding="utf-8")
    rows = [ln for ln in text.splitlines() if ln.startswith(f"| {ROOT_ROW_LINK} |")]
    assert len(rows) == 1
    assert len(rows[0].strip().strip("|").split("|")) == 4


def test_root_readme_keeps_the_existing_rows():
    text = (REPO / "README.md").read_text(encoding="utf-8")
    for link in ("[SaaS Sellability Checklist](saas/saas-sellability-checklist/)", "[QoE Readiness](qoe-readiness/)",
                 "[Buyer Debt Capacity Calculator](buyer-debt-capacity/)"):
        assert link in text


def test_root_readme_faq_entry():
    text = (REPO / "README.md").read_text(encoding="utf-8")
    assert FAQ_HEADING in text
    section = text.split(FAQ_HEADING)[1].split("\n### ")[0].split("\n## ")[0]
    assert "(saas-valuation-metrics/)" in section
    assert long_sentences(flat(section)) == []
    assert "—" not in section


def test_root_readme_links_resolve():
    text = (REPO / "README.md").read_text(encoding="utf-8")
    for target in LINK.findall(text):
        if not target.startswith(("http://", "https://")):
            assert (REPO / target).exists(), target


def test_license_scope():
    text = " ".join((REPO / "LICENSE").read_text(encoding="utf-8").split())
    for folder in MIT_FOLDERS:
        assert folder in text, folder
    assert "saas-valuation-metrics/skill/LICENSE" in text and "saas-valuation-metrics/tools/LICENSE" in text
    assert "Creative Commons Attribution-NonCommercial-NoDerivatives 4.0" in text
    assert "qoe-readiness/skill/" in text and "buyer-debt-capacity/tools/LICENSE" in text


@pytest.mark.parametrize("folder", ["skill", "tools"])
def test_mit_license_files(folder):
    text = (ROOT / folder / "LICENSE").read_text(encoding="utf-8")
    assert text.startswith("MIT License") and "Copyright (c) 2026 LIVMO" in text


def test_readme_documents_the_drift_check():
    text = readme()
    section = text.split("\n## Drift check\n")[1].split("\n## ")[0]
    assert "bash tools/export_engine.sh --check --commit origin/main" in section
    assert "afb696d" in section
    assert "`source_commit` line alone means that the rules did not change" in section
    assert "set `COMMIT` in `tools/export_engine.sh` and the pinned commit in `tests/test_engine_data.py`" in section
    assert "git fetch" in section


def test_readme_headings_are_bare_noun_phrases():
    headings = re.findall(r"^## (.+)$", readme(), flags=re.M)
    assert "Installation" in headings and "Test status and feedback" in headings
    assert "Install" not in headings and "Before you rely on it" not in headings


def test_readme_says_untested_and_asks_for_feedback():
    text = readme()
    intro = text.split("\n## ")[0]
    assert "Status: untested. We are looking for feedback." in intro
    section = text.split("## Test status and feedback")[1].split("\n## ")[0]
    assert "untested" in section
    assert "https://github.com/livmo-public/exit-engineering/issues" in section
