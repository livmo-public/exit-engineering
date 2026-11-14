"""Tests for the guidebook and the SOP: structure, worked examples, data tables, content rules, HTML and PDF."""
import json
import re
from pathlib import Path

import pdfplumber
import pytest

import build_guidebook
import make_sample
import metrics_from_files as mff
import valuate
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
SAMPLE = ROOT / "examples" / "sample-saas-co"
FTE = json.loads(SAMPLE.joinpath("answers-questions.json").read_text(encoding="utf-8"))["fte"]
MAX_PHASE_WORDS = 300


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
def part2_by_heading(guidebook) -> dict[str, str]:
    body = guidebook.split("## Part 2 ")[1].split("\n## Part 3 ")[0]
    return split_headings(body, "###")


@pytest.fixture(scope="module")
def part2(part2_by_heading) -> dict[str, str]:
    """Part 2 sections keyed by the website label that each section names on its 'On the website' line."""
    out = {}
    for heading, body in part2_by_heading.items():
        match = re.search(r"^On the website: (.+)$", body, flags=re.M)
        out[match.group(1).strip() if match else heading] = body
    return out


@pytest.fixture(scope="module")
def script_metrics() -> dict[str, mff.Metric]:
    """The metrics of the sample company in examples/sample-saas-co."""
    mrr_rows = mff.load_table(SAMPLE / "mrr-by-customer.csv", "generic", "mrr")
    mrr = {m.key: m for m in mff.compute_from_mrr(mrr_rows)}
    pnl = {m.key: m for m in mff.compute_from_pnl(mff.load_table(SAMPLE / "pnl.csv", "generic", "pnl"), ADDBACKS)}
    out = {**mrr, **pnl}
    for m in mff._derive_unit_economics(mrr, pnl):
        out[m.key] = m
    coverage = mff.compute_contract_coverage(
        mff.load_table(SAMPLE / "customers.csv", "generic", "customers"), mrr_rows)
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
        if not name.startswith("Phase"):
            continue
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


# ---- fix round 1: Part 3 rules, STE text, headings, SOP length ------------------------

def test_part_3_method_rules_match_the_engine(guidebook):
    part3 = split_headings(guidebook.split("## Part 3 ")[1].split("\n## Part 4 ")[0], "###")
    text = re.sub(r"\s+", " ", part3["Method and blend"])
    order = [text.index(s) for s in (
        "The founder independence level is 0 or 1, and the SDE base is above 0. Use SDE.",
        "and the SDE base is 0 or less. Use Revenue.",
        "In every other case, read the EBITDA margin.")]
    assert order == sorted(order)
    assert "The first rule that applies wins." in text
    assert "A margin of 0 or less, or a blank, gives Revenue." in text
    assert "A margin of 25 percent or more gives EBITDA." in text
    assert "weighted" in text or "margin divided by 25" in text
    assert "no SDE rows at $5M and above" in text and "the skill uses the EBITDA row" in text
    assert "applies to every EBITDA row and to both parts of a blend" in text
    assert "A pure Revenue value keeps the 75th percentile" in text
    assert "2.18x" in text and "2.91x" in text


def test_part_3_worked_example_equals_evaluate(guidebook):
    run = make_sample.run_pipeline(SAMPLE)
    result = run["result"]
    part3 = split_headings(guidebook.split("## Part 3 ")[1].split("\n## Part 4 ")[0], "###")
    text = part3["Worked example"]
    assert f"${result['entered']['arr']:,.0f}" in text
    assert f"The score is {result['rank']}." in text
    assert f"{result['multiple']:.2f}x" in text
    assert f"${result['valuation']:,.0f}" in text
    assert f"${result['low']:,.0f} to ${result['high']:,.0f}" in text
    assert result["method"] == "Revenue" and "the method is Revenue" in text
    assert [g["kind"] for g in result["binding_gates"]] == ["grr-80-89"]
    assert f"GRR is {result['entered']['grr']:.0f} percent" in text


def sentences_of(body: str, start: str) -> str:
    """The lines of a subsection of an input section, from the start line to the next subheading."""
    return body.split(start)[1].split("\n#### ")[0] if start.startswith("#### ") else body


def test_why_and_fix_text_follow_ste(part2):
    forbidden = re.compile(r"[<>%\"*_]|\bHowever\b|\bwill be\b|\bis being\b")
    for label, body in part2.items():
        if "#### Why buyers care" not in body:
            continue
        why = sentences_of(body, "#### Why buyers care\n")
        fixes = [line for line in body.splitlines() if line.startswith("To raise the score:")]
        for text in [why] + fixes:
            assert not forbidden.search(text), (label, text)
        assert long_sentences(why, 25) == [] and long_sentences("\n".join(fixes), 25) == [], label


def test_why_does_not_repeat_what_it_is(part2):
    for label, body in part2.items():
        if "#### Why buyers care" not in body:
            continue
        what = sentences_of(body, "#### What it is\n")
        for sentence in (s.strip() for s in re.split(r"(?<=[.])\s+", sentences_of(body, "#### Why buyers care\n"))):
            if sentence:
                assert sentence not in what, (label, sentence)


def test_no_literal_asterisk_in_guidebook_html():
    text = re.sub(r"<style>.*?</style>", "", read(GUIDEBOOK_HTML), flags=re.S)
    assert "*" not in re.sub(r"<[^>]+>", "", text)


PROPER = {"SaaS", "QuickBooks", "Stripe", "Xero", "LIVMO", "Online", "Desktop"}


def sentence_case_problems(heading: str) -> list[str]:
    heading = re.sub(r"^(Part|Phase) \d+ ", "", heading)
    words = heading.split()
    return [w for w in words[1:] if w[0].isupper() and not (w in PROPER or re.search(r"[A-Z]{2,}|\d", w))]


@pytest.mark.parametrize("name", ["guidebook", "sop"])
def test_headings_are_sentence_case_with_no_colon_or_dash(name, guidebook, sop):
    text = guidebook if name == "guidebook" else sop
    for heading in re.findall(r"^#{1,4} (.+)$", text, flags=re.M):
        assert ":" not in heading and " - " not in heading and "–" not in heading, heading
        assert sentence_case_problems(heading) == [], heading


def test_sop_phase_length_fits_one_page(sop):
    """A printed page holds about 450 words at 11 pt. Each phase stays at 300 words or fewer."""
    phases = {k: v for k, v in split_headings(sop, "##").items() if k.startswith("Phase")}
    assert len(phases) == 5
    for name, body in phases.items():
        assert len(body.split()) <= MAX_PHASE_WORDS, (name, len(body.split()))


def test_sop_appendix_holds_the_export_steps(sop):
    appendix = split_headings(sop, "##")["Export steps by system"]
    for system in ("Stripe", "QuickBooks Online", "QuickBooks Desktop", "Xero"):
        assert f"### {system}" in appendix
    assert "Export steps by system" in split_headings(sop, "##")["Phase 1 File gathering"] or "appendix" in \
        split_headings(sop, "##")["Phase 1 File gathering"]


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


def test_final_review_text_fixes(guidebook, sop):
    """T6-120, T6-121, and T6-123."""
    assert "more than any other input" not in guidebook
    assert "main driver of the multiple" not in guidebook
    assert guidebook.count("more points than any other input except GRR") == 2
    assert "1 years" not in guidebook
    assert "| 300000 or more |" not in guidebook and "| $300,000 or more | 4 |" in guidebook
    assert "| $150,000 or more | 2 |" in guidebook
    assert "If ARR is more than 25 percent above TTM revenue" in sop
    phase5 = sop.split("## Phase 5")[1].split("\n## ")[0]
    assert "Reuse your sheet" not in phase5 and "`answers.json`" in phase5
    assert "`answers.json`" in sop.split("## Phase 2")[1].split("\n## ")[0]
