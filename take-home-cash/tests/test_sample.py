"""Tests for the sample company "Sample Co.": rebuild, newsletter numbers, and inputs."""
import json
from pathlib import Path

import pytest

import build_workbook
import deal
import estimates
import make_sample
import progress
import tax
from helpers import error_cells, recalculate

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "examples" / "sample-co"
FIXTURE = ROOT / "tests" / "fixtures" / "sample_state.json"
DATA = ROOT / "skill" / "data"
INPUT_FILES = ("bs.csv", "pl.csv", "offer.md", "progress.json")
WORKBOOK = "take-home-cash-workbook.xlsx"


def _model_values(path: Path) -> dict:
    """Recalculated value of every Model cell, keyed by cell name, as text."""
    prefix = f"'[{path.name.upper()}]MODEL'!"
    return {key[len(prefix):]: str(value) for key, value in recalculate(path).items()
            if key.startswith(prefix)}


@pytest.fixture(scope="module")
def rules():
    return tax.load_rules(DATA / "tax_rules.json")


@pytest.fixture(scope="module")
def state():
    return deal.load_state(SAMPLE / "progress.json")


@pytest.fixture(scope="module")
def rebuilt(tmp_path_factory):
    out = tmp_path_factory.mktemp("sample") / "sample-co"
    return out, make_sample.main(out)


def test_sample_rebuild_is_byte_stable(rebuilt):
    out, written = rebuilt
    assert sorted(path.name for path in written) == sorted(INPUT_FILES + (WORKBOOK,))
    for name in INPUT_FILES:
        # .gitattributes marks the sample csv, json, and md files -text, so their bytes stay as written.
        assert (out / name).read_bytes() == (SAMPLE / name).read_bytes(), name
    committed, fresh = _model_values(SAMPLE / WORKBOOK), _model_values(out / WORKBOOK)
    assert committed, "the committed workbook has Model cells"
    assert fresh == committed


def test_sample_workbook_has_no_error_cells():
    assert error_cells(recalculate(SAMPLE / WORKBOOK), ["Model", "Waterfall", "Cases", "Keep"]) == []


def test_sample_newsletter_numbers(state, rules):
    result = build_workbook.summary(state, rules)
    assert result["closing_cash"] == 2300000
    case = result["cases"][0]
    assert (case["worst"], case["likely"], case["best"]) == (2300000, 3012500, 3368750)


def test_sample_matches_the_test_fixture(state):
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    for key in ("facts", "offers", "business"):
        assert state[key] == fixture[key], key


def test_sample_files_read_through_estimates(state):
    bs = estimates.read_rows(SAMPLE / "bs.csv")
    pl = estimates.read_rows(SAMPLE / "pl.csv")
    offer = state["offers"][0]
    assert len({row["period"] for row in bs}) == 13
    latest = max(row["period"] for row in bs)
    assert estimates.working_capital(bs, latest, offer["dr_treatment"]) == offer["wc_actual"]
    assert offer["wc_peg"] - offer["wc_actual"] == 100000
    assert estimates.balances(bs, latest)["deferred_revenue"] == offer["dr_balance"] == 200000
    assert estimates.basis_estimate(bs, latest, state["facts"]["formation"]) == state["facts"]["basis"]
    totals = estimates.ttm(pl)
    assert totals["revenue"] == state["business"]["ttm_revenue"]
    assert totals["ebitda"] == state["business"]["ttm_ebitda"] > 0


@pytest.mark.parametrize("stage", progress.STAGES)
def test_sample_every_gate_passes(state, stage):
    checklist = progress.gate_checklist(state, stage, DATA)
    assert all(passed for _, passed in checklist), checklist
    assert progress.gate_passed(state, stage, DATA)


def test_sample_has_no_pending_approvals(state):
    assert progress.pending(state) == []
    assert state["stage"] == 7
    assert state["start_shown"] is True and state["results_shown"] is True


def test_sample_keep_number_is_used(state, rules):
    keep = build_workbook.summary(state, rules)["keep"]
    assert keep is not None and keep["total"] > 0 and keep["exit_value_after_tax"] is not None


def test_offer_letter_has_the_newsletter_terms():
    text = (SAMPLE / "offer.md").read_text(encoding="utf-8")
    for term in ("$5,000,000", "$3,500,000", "$500,000", "$1,000,000", "$600,000", "12 months"):
        assert term in text, term
    assert "Sample Co." in text
    assert b"\r" not in (SAMPLE / "offer.md").read_bytes()
    assert "—" not in text


def test_sample_ordinary_part_is_the_depreciation(state):
    """I2: the sample sets ordinary_part from its balance sheet depreciation."""
    bs = estimates.read_rows(SAMPLE / "bs.csv")
    latest = max(row["period"] for row in bs)
    depreciation = estimates.balances(bs, latest)["accumulated_depreciation"]
    assert state["offers"][0]["ordinary_part"] == depreciation == 40000
    assert state["offers"][0]["corp_asset_basis"] == 0
