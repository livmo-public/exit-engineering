import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skill"
CORE = SKILL / "core"
SKILL_MD = SKILL / "SKILL.md"
GPT_MD = SKILL / "gpt-instructions.md"
SITE = "saasvaluation.livmo.com"
TAX_LABEL = "Estimate. Confirm with a tax advisor."
START_TEXT = (
    "This skill was designed by LIVMO. LIVMO is not responsible for its output. "
    "You supply the offer and the files and approve every number, and the results are yours. "
    "The skill estimates your take-home cash from an offer. "
    "It gives no tax, legal, or accounting advice."
)
STAGE_FILES = (
    "stage-1-start.md", "stage-2-facts.md", "stage-3-files.md", "stage-4-price.md",
    "stage-5-estimates.md", "stage-6-results.md", "stage-7-workbook.md",
)
TERMS = (
    "headline price", "cash at close", "holdback", "escrow", "seller note", "earnout",
    "rollover equity", "retention pay", "working capital", "peg", "deferred revenue",
    "cash free debt free", "basis", "capital gain", "ordinary income", "NIIT", "QSBS",
    "asset sale", "stock sale", "TTM", "EBITDA",
)
MAX_WORDS = 25
GPT_LIMIT = 8000


def _text(path):
    return path.read_text(encoding="utf-8")


GPT_ARCHIVE = "take-home-cash-gpt-scripts.zip"
GPT_FILE_LIMIT = 20


def _gpt_knowledge_files():
    """The core and data files plus the scripts archive: what the GPT uploads."""
    out = []
    for folder in ("core", "data"):
        for path in sorted((SKILL / folder).iterdir()):
            if path.is_file() and path.suffix in (".md", ".json"):
                out.append(f"{folder}/{path.name}")
    return out + [GPT_ARCHIVE]


def _gpt_listed_files():
    """The backticked names in the Knowledge files section of gpt-instructions.md."""
    section = _text(GPT_MD).split("## Knowledge files", 1)[1].split("\n## ", 1)[0]
    return set(re.findall(r"`([\w./-]+\.(?:md|json|zip))`", section))


def test_stage_files_exist():
    for name in STAGE_FILES + ("terms.md",):
        assert (CORE / name).is_file(), name


@pytest.mark.parametrize("path", [SKILL_MD, GPT_MD], ids=["SKILL", "gpt"])
def test_start_text_word_for_word(path):
    assert START_TEXT in _text(path)


@pytest.mark.parametrize("path", [SKILL_MD, GPT_MD] + [CORE / n for n in STAGE_FILES],
                         ids=lambda p: p.name)
def test_every_referenced_file_exists(path):
    refs = set(re.findall(r"\b((?:core|data|scripts)/[\w.-]+\.(?:md|json|py))\b", _text(path)))
    assert refs, path.name
    for ref in refs:
        assert (SKILL / ref).is_file(), (path.name, ref)


def test_no_em_dash():
    for path in ROOT.rglob("*"):
        if path.is_file() and path.suffix in (".md", ".json"):
            assert "—" not in _text(path), str(path)


def test_tax_label_in_stage_5():
    assert TAX_LABEL in _text(CORE / "stage-5-estimates.md")


def test_frontmatter():
    text = _text(SKILL_MD)
    match = re.match(r"---\nname: (.+)\ndescription: (.+)\n---\n", text)
    assert match, "SKILL.md must start with name and description frontmatter"
    assert match.group(1) == "take-home-cash"
    description = match.group(2).lower()
    for word in ("offers", "letters of intent", "earnouts", "holdbacks", "working capital",
                 "qsbs", "take-home cash"):
        assert word in description, word


def test_gpt_lists_all_knowledge_files():
    files = _gpt_knowledge_files()
    assert len(files) == 14
    assert _gpt_listed_files() == set(files)
    text = _text(GPT_MD)
    for ref in files[:-1]:
        assert f'"{ref.split("/")[1]}"' in text, f"{ref} is missing from the setup code"


def test_gpt_knowledge_file_count():
    assert len(_gpt_listed_files()) <= GPT_FILE_LIMIT


def test_gpt_setup_unzips_the_scripts():
    text = _text(GPT_MD)
    assert GPT_ARCHIVE in text.split("```python", 1)[1]
    for path in sorted((SKILL / "scripts").glob("*.py")):
        assert f"`scripts/{path.name}`" in text, path.name


def test_gpt_turns_on_code_interpreter():
    assert "Code Interpreter" in _text(GPT_MD)


def test_gpt_instructions_length():
    assert len(_text(GPT_MD)) < GPT_LIMIT


def test_site_mentions():
    counts = {path.name: _text(path).count(SITE)
              for path in [SKILL_MD, GPT_MD] + sorted(CORE.glob("*.md"))}
    assert counts.pop("stage-4-price.md") == 1
    assert counts.pop("stage-7-workbook.md") == 1
    assert all(count == 0 for count in counts.values()), counts


def test_stage_4_says_the_structure_label():
    structure = json.loads(_text(SKILL / "data" / "structure.json"))
    assert structure["label"] in _text(CORE / "stage-4-price.md")


def test_terms_defined():
    text = _text(CORE / "terms.md")
    headings = {line[4:].strip().lower() for line in text.splitlines() if line.startswith("### ")}
    for term in TERMS:
        assert term.lower() in headings, term


def _prose_units(text):
    """Lines of prose: no front matter, code blocks, tables, headings, or the start text."""
    text = text.replace(START_TEXT, "")
    text = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith(("|", "#")):
            continue
        yield re.sub(r"^(?:[-*>]|\d+\.)\s+", "", line)


def _sentences(text):
    for unit in _prose_units(text):
        unit = re.sub(r"`[^`]*`", "CODE", unit)
        for sentence in re.split(r"(?<=[.!?])\s+", unit):
            if sentence.strip():
                yield sentence


@pytest.mark.parametrize("path", [SKILL_MD] + sorted(CORE.glob("*.md")), ids=lambda p: p.name)
def test_sentence_length(path):
    long = [s for s in _sentences(_text(path)) if len(s.split()) > MAX_WORDS]
    assert not long, long


def test_sentence_check_finds_a_long_sentence():
    long = "word " * 26
    assert [s for s in _sentences(long.strip() + ".") if len(s.split()) > MAX_WORDS]
    assert not [s for s in _sentences("```\n" + long + "\n```") if len(s.split()) > MAX_WORDS]


def test_qsbs_gross_assets_question_gives_each_limit():
    rules = json.loads(_text(SKILL / "data" / "tax_rules.json"))
    questions = json.loads(_text(SKILL / "data" / "questions.json"))
    text = next(q["question"] for q in questions if q["key"] == "qsbs.gross_assets_ok")
    caps = {window["gross_assets_cap"] for window in rules["qsbs"]["windows"]}
    assert len(caps) >= 2
    for cap in caps:
        assert f"${cap / 1000000:g} million" in text, cap
    assert "July 5, 2025" in text


def test_offer_record_asks_if_the_business_is_saas():
    text = _text(CORE / "stage-4-price.md")
    record = text.split("### Offer record", 1)[1].split("\n## ", 1)[0]
    assert "business.is_saas" in record


def test_override_question_names_niit():
    """I4: the owner rate replaces the NIIT too, so the question asks the owner to include it."""
    questions = json.loads(_text(SKILL / "data" / "questions.json"))
    entry = next(q for q in questions if q["key"] == "overrides.federal_cg_rate")
    text = entry["question"] + " " + entry["why"]
    assert "3.8% net investment income tax" in text
    assert "C corp stock sale" in text


@pytest.mark.parametrize("name", ["stage-5-estimates.md", "stage-6-results.md"])
def test_stages_5_and_6_show_the_flags(name):
    """I3 and I4: the owner sees every flag, with the state notes and the QSBS state flag."""
    text = _text(CORE / name)
    assert "`flags`" in text and "word for word" in text
    assert "state note" in text.lower() and "QSBS" in text


def test_stage_5_asks_the_asset_sale_inputs_for_every_sale():
    """I2: the asset-sale term needs both inputs, so stage 5 asks them for every sale type."""
    text = _text(CORE / "stage-5-estimates.md")
    order = text.split("### Estimate order", 1)[1].split("\n### ", 1)[0]
    assert "`ordinary_part` is 0" not in order and "For any other sale, it is 0" not in order
    assert order.count("every sale type") >= 2


PLACEHOLDER_NOTE = "# The model fills each OWNER_ value only from a value the owner confirmed."
LITERAL_APPROVE = re.compile(
    r"progress\.approve\(\s*[^,()]+,\s*[^,()]+,\s*(?:-?\d[\d_.]*|[\"'][A-Z]{2}[\"'])\s*\)")


def _code_blocks(text):
    return re.findall(r"```python\n(.*?)```", text, flags=re.S)


def _literal_problems(block):
    """Approve calls on a literal number or state code, and placeholders without the note."""
    problems = LITERAL_APPROVE.findall(block)
    if "OWNER_" in block.replace(PLACEHOLDER_NOTE, "") and PLACEHOLDER_NOTE not in block:
        problems.append("OWNER_ placeholder without the note")
    return problems


def test_literal_check_finds_a_literal_approve():
    assert _literal_problems('state = progress.approve(state, "facts.state", "TX")')
    assert _literal_problems('state = progress.approve(state, f"offers.{i}.price", 5000000)')
    assert _literal_problems('state = progress.approve(state, "facts.state", OWNER_STATE)')
    good = PLACEHOLDER_NOTE + '\nstate = progress.approve(state, "facts.state", OWNER_STATE)'
    assert not _literal_problems(good)


@pytest.mark.parametrize("path", [SKILL_MD] + [CORE / n for n in STAGE_FILES], ids=lambda p: p.name)
def test_stage_code_has_no_owner_literals(path):
    """I5: code blocks name owner values as placeholders that the owner confirmed."""
    for block in _code_blocks(_text(path)):
        assert not _literal_problems(block), (path.name, _literal_problems(block))
    for literal in ('"TX"', "5000000", "rough_valuation(revenue, True", '"F5", "not_applicable"',
                    'latest, "debt")', 'average_working_capital(bs, "debt")'):
        assert literal not in _text(path), (path.name, literal)


def test_stage_6_marks_results_shown_after_the_results():
    """I5: results_shown is set in its own code block, after the block that shows the results."""
    blocks = _code_blocks(_text(CORE / "stage-6-results.md"))
    shown = [i for i, block in enumerate(blocks) if "results_shown" in block]
    results = [i for i, block in enumerate(blocks) if "engine.cases" in block]
    assert len(shown) == 1 and results and max(results) < shown[0]
    assert not any(call in blocks[shown[0]] for call in ("engine.", "print(results"))


def test_stage_2_asks_both_rates_for_a_short_hold():
    """P-3: a hold of 1 year or less needs the federal and the state override."""
    text = _text(CORE / "stage-2-facts.md")
    rule = text.split("- `acquired`:", 1)[1].split("\n- `basis`", 1)[0]
    assert "`overrides.federal_cg_rate`" in rule and "`overrides.state_rate`" in rule
