"""The sample company end to end, and the skill package."""
import re
import zipfile
from pathlib import Path

import pytest
from openpyxl import load_workbook

import make_sample
import package_skill
import valuate

CRLF, LF = bytes([13, 10]), bytes([10])
ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "examples" / "sample-saas-co"
SAMPLE_FILES = ("mrr-by-customer.csv", "pnl.csv", "customers.csv", "addbacks.json", "answers-questions.json",
                "sample-saas-valuation-metrics.xlsx")
CALCULATED = ["arr", "growthRate", "cagr3y", "grr", "nrr", "logoChurn", "expansionArrPercent",
              "customerConcentration", "recurringRevenuePercent", "grossMargin", "ebitdaMargin",
              "salesMarketingPercent", "yearsProfitable", "contractCoverage", "newCacRatio", "ltvCacRatio",
              "cacPaybackPeriod", "arrPerEmployee"]


@pytest.fixture(scope="module")
def run():
    return make_sample.run_pipeline(SAMPLE)


def rows(ws):
    return [[c.value for c in row] for row in ws.iter_rows()]


def test_sample_files_exist():
    for name in SAMPLE_FILES:
        assert (SAMPLE / name).is_file(), name


def test_sample_end_to_end(run, tmp_path):
    out = make_sample.build_sample(SAMPLE, tmp_path / "sheet.xlsx")
    expected = valuate.evaluate(run["answers"], valuate.load_engine(ROOT / "skill" / "data"))
    summary = {r[0]: r[1] for r in rows(load_workbook(out)["Summary"]) if r[0]}
    assert summary["Valuation"] == f"${expected['valuation']:,.0f}"
    assert summary["Range"] == f"${expected['low']:,.0f} to ${expected['high']:,.0f}"
    assert summary["Method"] == expected["method"]
    assert run["result"]["valuation"] == expected["valuation"]
    assert any(g["source"] == "grr" for g in run["result"]["binding_gates"]), "a GRR cap must bind"
    metrics = rows(load_workbook(out)["Metrics"])
    labels = {i["key"]: i["label"] for i in valuate.load_engine(ROOT / "skill" / "data").inputs["inputs"]}
    labels["arr"] = "Total Revenue (ARR)"
    by_label = {r[0]: r for r in metrics}
    for key in CALCULATED:
        assert run["metrics"][key]["value"] is not None, key
        assert by_label[labels[key]][3].startswith("calculated"), key


def test_sample_numbers_are_plausible(run):
    m = {k: v["value"] for k, v in run["metrics"].items()}
    assert 80 <= m["grr"] < 90
    assert run["ttm"] <= m["arr"] <= run["ttm"] * 1.25, "the TTM check stays quiet"
    assert 3 <= m["ltvCacRatio"] <= 8 and m["cacPaybackPeriod"] < 24
    assert run["result"]["method"] == "Revenue"
    assert run["result"]["coverage"] == 1
    sheet = load_workbook(SAMPLE / "sample-saas-valuation-metrics.xlsx")
    summary = {r[0]: r[1] for r in rows(sheet["Summary"]) if r[0]}
    assert summary["TTM check"] in ("", None) or "reconcile" not in str(summary["TTM check"])


def test_sample_names_no_real_company():
    text = (SAMPLE / "customers.csv").read_text(encoding="utf-8")
    assert re.findall(r"^(Customer \d{3}),", text, flags=re.M)
    assert make_sample.COMPANY == "Sample SaaS Co."


def test_committed_files_match_the_generator(tmp_path):
    make_sample.write_files(tmp_path)
    for name in ("mrr-by-customer.csv", "pnl.csv", "customers.csv", "addbacks.json"):
        # git may check text files out with CRLF endings, so compare with LF endings
        assert (tmp_path / name).read_bytes() == (SAMPLE / name).read_bytes().replace(CRLF, LF), name


def test_committed_sheet_matches_the_files(tmp_path):
    out = make_sample.build_sample(SAMPLE, tmp_path / "sheet.xlsx")
    assert out.read_bytes() == (SAMPLE / "sample-saas-valuation-metrics.xlsx").read_bytes()


def test_sample_sheet_has_values_only():
    for ws in load_workbook(SAMPLE / "sample-saas-valuation-metrics.xlsx").worksheets:
        for row in ws.iter_rows():
            for cell in row:
                assert not (isinstance(cell.value, str) and cell.value.startswith("=")), (ws.title, cell.coordinate)


# ---- package ------------------------------------------------------------------

@pytest.fixture(scope="module")
def zip_names(tmp_path_factory):
    out = package_skill.package(ROOT / "skill", tmp_path_factory.mktemp("zip") / "skill.zip")
    with zipfile.ZipFile(out) as archive:
        return archive.namelist(), out


def test_package_contents(zip_names):
    names, _ = zip_names
    root = "saas-valuation-metrics/"
    assert root + "SKILL.md" in names and root + "LICENSE" in names
    for folder in ("core", "data", "scripts"):
        assert any(n.startswith(f"{root}{folder}/") for n in names), folder
    assert not [n for n in names if "__pycache__" in n or n.endswith(".pyc")]
    assert not [n for n in names if n.endswith(("gpt-instructions.md", "any-ai-prompt.md"))]
    assert all(n.startswith(root) for n in names)


def test_package_holds_the_template_the_skill_text_names(zip_names):
    names, out = zip_names
    named = set()
    for path in (ROOT / "skill" / "SKILL.md", ROOT / "skill" / "core" / "6-output.md"):
        named |= set(re.findall(r"`(templates/[\w.-]+\.xlsx)`", path.read_text(encoding="utf-8")))
    assert named == {"templates/saas-valuation-metrics-template.xlsx"}
    for rel in named:
        assert f"saas-valuation-metrics/{rel}" in names
    with zipfile.ZipFile(out) as archive:
        packed = archive.read(f"saas-valuation-metrics/{package_skill.TEMPLATE_ARCHIVE_PATH}")
    assert packed == (ROOT / "templates" / "saas-valuation-metrics-template.xlsx").read_bytes()


def test_package_is_stable(tmp_path):
    first = package_skill.package(ROOT / "skill", tmp_path / "a.zip").read_bytes()
    second = package_skill.package(ROOT / "skill", tmp_path / "b.zip").read_bytes()
    assert first == second


def test_committed_zip_matches_the_skill(tmp_path):
    committed = ROOT / "dist" / "saas-valuation-metrics-skill.zip"
    assert committed.is_file()
    fresh = package_skill.package(ROOT / "skill", tmp_path / "fresh.zip")
    assert committed.read_bytes() == fresh.read_bytes()


def test_zip_carries_the_skill_license(zip_names):
    _, out = zip_names
    with zipfile.ZipFile(out) as archive:
        assert "Copyright (c) 2026 LIVMO" in archive.read("saas-valuation-metrics/LICENSE").decode("utf-8")
