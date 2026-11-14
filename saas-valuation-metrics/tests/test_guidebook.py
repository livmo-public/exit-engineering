"""Tests for the guidebook and the SOP: structure, worked examples, data tables, content rules, HTML and PDF."""
import json
import re
from pathlib import Path

import pdfplumber
import pytest

import build_guidebook
import metrics_from_files as mff
from helpers import long_sentences

ROOT = Path(__file__).resolve().parent.parent
GUIDEBOOK_MD = ROOT / "guidebook" / "saas-valuation-metrics-guidebook.md"
GUIDEBOOK_HTML = ROOT / "guidebook" / "saas-valuation-metrics-guidebook.html"
GUIDEBOOK_PDF = ROOT / "guidebook" / "saas-valuation-metrics-guidebook.pdf"
SOP_MD = ROOT / "sop" / "saas-valuation-metrics-sop.md"
DATA = ROOT / "skill" / "data"

LIABILITY = "Designed by LIVMO. LIVMO is not responsible for the output."
VALUATION_LABEL = "Owner-prepared estimate, not an appraisal or a fairness opinion."
DATABASE = "a database of private software company sales, 2015 to 2025, software publishers only"
SUBHEADINGS = ["What it is", "Why buyers care", "Formula", "Worked example", "File that calculates it",
               "Benchmark by stage", "Common mistakes"]
PARTS = ["Part 1 How a buyer values a SaaS company", "Part 2 The inputs",
         "Part 3 How the score becomes a value", "Part 4 What to do next"]
PHASES = ["Phase 1 File gathering", "Phase 2 Skill run", "Phase 3 Sheet review", "Phase 4 Website entry",
          "Phase 5 Quarterly repeat"]
ADDBACKS = [
    {"label": "One-time legal settlement", "amount": 30000, "reason": "Single event, closed"},
    {"label": "Owner personal vehicle", "amount": 12000, "reason": "Personal cost in the books"},
]
FTE = 6


# ---- helpers ------------------------------------------------------------------

def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def load(name: str):
    return json.loads(read(DATA / name))


def split_headings(text: str, prefix: str) -> dict[str, str]:
    """Map heading text to the body below it, for headings that start with the given prefix."""
    parts = re.split(rf"^{re.escape(prefix)} (.+)$", text, flags=re.M)
    return {parts[i].strip(): parts[i + 1] for i in range(1, len(parts), 2)}


def prose(text: str) -> str:
    """Text without table lines, for the sentence test. Table cells are tested apart."""
    return "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("|"))


def table_cells(text: str) -> list[str]:
    cells = []
    for line in text.splitlines():
        if line.lstrip().startswith("|") and not re.match(r"^\s*\|[\s:|-]+\|\s*$", line):
            cells += [c.strip() for c in line.strip().strip("|").split("|")]
    return cells


def first_number(text: str) -> float:
    match = re.search(r"-?\d[\d,]*\.?\d*", text)
    assert match, f"no number in {text!r}"
    return float(match.group(0).replace(",", ""))


def table_rows(text: str) -> list[list[str]]:
    rows = [[c.strip() for c in line.strip().strip("|").split("|")]
            for line in text.splitlines() if line.lstrip().startswith("|")]
    return [r for r in rows if not re.match(r"^[\s:-]+$", "".join(r))][1:]


# ---- fixtures -----------------------------------------------------------------

@pytest.fixture(scope="module")
def guidebook() -> str:
    return read(GUIDEBOOK_MD)


@pytest.fixture(scope="module")
def sop() -> str:
    return read(SOP_MD)


@pytest.fixture(scope="module")
def part2(guidebook) -> dict[str, str]:
    body = guidebook.split("## Part 2 ")[1].split("\n## Part 3 ")[0]
    return split_headings(body, "###")


@pytest.fixture(scope="module")
def script_metrics() -> dict[str, mff.Metric]:
    files = ROOT / "tests" / "fixtures" / "files"
    mrr_rows = mff.load_table(files / "mrr_37m.csv", "generic", "mrr")
    mrr = {m.key: m for m in mff.compute_from_mrr(mrr_rows)}
    pnl = {m.key: m for m in mff.compute_from_pnl(mff.load_table(files / "pnl_24m.csv", "generic", "pnl"), ADDBACKS)}
    out = {**mrr, **pnl}
    for m in mff._derive_unit_economics(mrr, pnl):
        out[m.key] = m
    coverage = mff.compute_contract_coverage(
        mff.load_table(files / "customers.csv", "generic", "customers"), mrr_rows)
    out[coverage.key] = coverage
    out["arrPerEmployee"] = mff.compute_arr_per_employee(mrr["arr"].value, FTE)
    return out


# ---- structure ----------------------------------------------------------------

def test_parts(guidebook):
    assert re.findall(r"^## (Part \d .+)$", guidebook, flags=re.M) == PARTS


def test_section_per_input(part2):
    inputs = load("inputs.json")
    labels = [i["label"] for i in inputs["inputs"]]
    for label in labels:
        assert label in part2, f"no section for {label}"
        subs = re.findall(r"^#### (.+)$", part2[label], flags=re.M)
        assert subs == SUBHEADINGS, f"{label}: {subs}"
    profile = [p["label"] for p in inputs["profile"]]
    for label in profile:
        assert label in part2, f"no section for profile field {label}"
    assert sum(1 for label in part2 if label in labels) == len(labels) == 36


def test_arr_definitions(part2):
    section = next(v for k, v in part2.items() if "(ARR)" in k)
    formula = re.split(r"^#### Formula\n", section, flags=re.M)[1].split("\n#### ")[0]
    rows = table_rows(formula)
    names = [r[0] for r in rows]
    assert names == ["ARR, contracted", "Run rate, or annualized revenue", "TTM revenue"]
    assert "Public SaaS companies define ARR this way" in rows[0][1]
    assert "Not used" in rows[1][2]
    assert "25 percent" in section
    assert "last day of the last full month" in section


def test_ebitda_definition(part2):
    section = next(v for k, v in part2.items() if k.startswith("EBITDA Margin"))
    assert "adjusted EBITDA" in section
    assert "You do not add back the owner's salary" in section


# ---- worked examples ----------------------------------------------------------

CALCULATED = ["growthRate", "cagr3y", "grr", "nrr", "logoChurn", "expansionArrPercent", "customerConcentration",
              "recurringRevenuePercent", "grossMargin", "ebitdaMargin", "salesMarketingPercent", "yearsProfitable",
              "contractCoverage", "newCacRatio", "ltvCacRatio", "cacPaybackPeriod", "arrPerEmployee"]


def worked(section: str) -> str:
    return re.split(r"^#### Worked example\n", section, flags=re.M)[1].split("\n#### ")[0]


def expected_result(key: str, metrics: dict) -> float:
    if key == "customerConcentration":
        return metrics[key].inputs["top_share_pct"]
    if key == "ruleOf40":
        return metrics["growthRate"].value + metrics["ebitdaMargin"].value
    return metrics[key].value


def test_worked_examples_match_script(part2, script_metrics):
    labels = {i["key"]: i["label"] for i in load("inputs.json")["inputs"]}
    labels["arr"] = next(p["label"] for p in load("inputs.json")["profile"] if p["key"] == "arr")
    for key in ["arr", "ruleOf40"] + CALCULATED:
        block = worked(part2[labels[key]])
        result = re.search(r"^Result: (.+)$", block, flags=re.M)
        assert result, f"{key}: no Result line"
        assert round(first_number(result.group(1)), 1) == pytest.approx(
            round(expected_result(key, script_metrics), 1), abs=0.05), key
        if key != "ruleOf40":
            assert script_metrics[key].formula in block, f"{key}: the script formula is not in the example"


def test_worked_example_of_ebitda_lists_the_addbacks(part2):
    block = worked(next(v for k, v in part2.items() if k.lower().startswith("ebitda")))
    for item in ADDBACKS:
        assert item["label"] in block


# ---- Part 3 data --------------------------------------------------------------

def test_comps_table_matches_data(guidebook):
    comps = load("comps.json")
    part3 = split_headings(guidebook.split("## Part 3 ")[1].split("\n## Part 4 ")[0], "###")
    section = part3["The multiple table"]
    expected = [[r["bracket"], r["method"], f"{r['p25']:.2f}x", f"{r['median']:.2f}x", f"{r['p75']:.2f}x",
                 str(r["count"])] for r in comps["rows"]]
    assert table_rows(section) == expected
    assert comps["source"] == DATABASE
    assert DATABASE in section


def test_database_vendor_not_named(guidebook, sop):
    assert DATABASE in guidebook
    for text in (guidebook, sop):
        assert "database" not in text.replace(DATABASE, "").lower()


def test_stage_and_cap_data(guidebook):
    engine, flags = load("engine.json"), load("flags.json")
    for bound in engine["stage_bounds"]:
        assert f"${bound:,}" in guidebook
    for flag in flags:
        assert flag["label"] in guidebook
    assert VALUATION_LABEL in guidebook


# ---- labels and content rules -------------------------------------------------

def test_labels(guidebook, sop):
    assert LIABILITY in guidebook[:600]
    assert LIABILITY in sop[:600]


def test_sop_phases(sop):
    assert re.findall(r"^## (Phase \d .+)$", sop, flags=re.M) == PHASES
    for name, body in split_headings(sop, "##").items():
        assert re.search(r"^Time: .*\d+ (minutes?|hours?|days?|weeks?)", body, flags=re.M), name


@pytest.mark.parametrize("name", ["guidebook", "sop"])
def test_sentence_length(name, guidebook, sop):
    text = guidebook if name == "guidebook" else sop
    assert long_sentences(prose(text), 25) == []
    assert [c for c in table_cells(text) if len(c.split()) > 25] == []


def test_sop_instruction_sentences_at_most_20_words(sop):
    assert long_sentences(prose(sop), 20) == []


@pytest.mark.parametrize("name", ["guidebook", "sop"])
def test_no_em_or_en_dashes(name, guidebook, sop):
    assert not re.search("[–—]", guidebook if name == "guidebook" else sop)


@pytest.mark.parametrize("name", ["guidebook", "sop"])
def test_denylist(name, guidebook, sop, denylist):
    if not denylist:
        pytest.skip("denylist file not found; it lives outside the repo on purpose")
    text = (guidebook if name == "guidebook" else sop).lower()
    assert [w for w in denylist if w in text] == []


@pytest.mark.parametrize("name", ["guidebook", "sop"])
def test_headings_are_bare(name, guidebook, sop):
    text = guidebook if name == "guidebook" else sop
    headings = re.findall(r"^#{1,4} (.+)$", text, flags=re.M)
    assert headings and all(": " not in h and not h.endswith((".", ":")) for h in headings)


def test_part_2_common_mistakes_use_the_call_points(part2):
    text = " ".join(part2.values()).lower()
    assert "new product development" in text and "cogs" in text
    assert "logo churn" in next(v for k, v in part2.items() if k.startswith("Gross Revenue Retention")).lower()
    assert "$50m" in " ".join(v for k, v in part2.items() if k.startswith("Rule of 40")).lower().replace(" ", "")
    assert "red flag" in " ".join(v for k, v in part2.items() if k.startswith("S&M")).lower()


def test_part_4_links(guidebook):
    part4 = guidebook.split("## Part 4 ")[1]
    assert "saasvaluation.livmo.com" in part4
    assert "https://saasvaluation.livmo.com" in part4
    assert "Sellability Checklist" in part4 and "QoE Readiness" in part4


# ---- build --------------------------------------------------------------------

def test_build_reproduces_committed_html(tmp_path):
    out = build_guidebook.build(ROOT.parent, tmp_path / "guidebook.html", GUIDEBOOK_MD)
    assert read(out) == read(GUIDEBOOK_HTML)


def test_html_pdf_built():
    assert GUIDEBOOK_HTML.is_file() and GUIDEBOOK_PDF.is_file()
    with pdfplumber.open(GUIDEBOOK_PDF) as pdf:
        text = re.sub(r"\s+", " ", " ".join(p.extract_text() or "" for p in pdf.pages))
    for heading in PARTS:
        assert heading in text, heading


def test_pdf_liability_on_every_page():
    with pdfplumber.open(GUIDEBOOK_PDF) as pdf:
        texts = [re.sub(r"\s+", " ", p.extract_text() or "") for p in pdf.pages]
    assert all("LIVMO is not responsible" in t for t in texts)


def test_pdf_text_stays_clear_of_the_footer():
    with pdfplumber.open(GUIDEBOOK_PDF) as pdf:
        for number, page in enumerate(pdf.pages, start=1):
            words = page.extract_words(extra_attrs=["size"])
            footer = [w for w in words if w["size"] < 8.5]
            body = [w for w in words if w["size"] >= 8.5 and w["text"] != str(number)]
            assert footer, f"page {number} has no footer"
            top = min(w["top"] for w in footer)
            assert [w["text"] for w in body if w["bottom"] > top - 4] == [], f"page {number} reaches the footer"
            assert all(0 <= w["x0"] and w["x1"] <= page.width + 0.5 and w["bottom"] <= page.height
                       for w in words), f"page {number} has text outside the page"
