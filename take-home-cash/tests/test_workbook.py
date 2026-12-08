"""Workbook tests: recalculate the built workbook and compare every model cell to the engine."""
import copy
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

import build_workbook
import deal
import engine
import workbook_layout as layout
from helpers import cell_value, error_cells, recalculate

FIXTURES = Path(__file__).parent / "fixtures"
ROOT = Path(__file__).resolve().parent.parent
SAMPLE = "sample_state"
OTHER_PATHS = ("state_ca_qsbs", "state_ny_c_corp_asset", "state_wa_partnership_asset",
               # QSBS window with 3 pairs (75% after about 4 years) in a state that follows
               # QSBS; one QSBS fact is false, so the qsbs_met term column is built.
               "state_nj_qsbs_partial")
TOTAL_KEYS = ("closing_cash", "total_cash", "total_tax", "total_fees", "rollover_value", "cash_kept")
TABS = ("Start", "Owner facts", "Inputs", "Tax rules", "Model", "Waterfall", "Cases", "Timeline",
        "What changes the cash", "Compare", "Keep", "Terms", "Sources")
ALLOWED_FUNCTIONS = {"IF", "AND", "OR", "NOT", "MAX", "MIN", "SUM", "ABS", "ROUNDUP", "INDEX",
                     "MATCH"}
NEXT_STEP_LINK = "https://calendly.com/khaledazar/exit-builder"


def _load_state(name: str) -> dict:
    with open(FIXTURES / f"{name}.json", encoding="utf-8") as handle:
        return json.load(handle)


@pytest.fixture(scope="module")
def built(tmp_path_factory, request):
    """Build and recalculate each fixture once per module. Returns a loader function."""
    cache: dict = {}
    rules_path = ROOT / "skill" / "data" / "tax_rules.json"
    with open(rules_path, encoding="utf-8") as handle:
        real_rules = json.load(handle)

    def load(name: str):
        if name not in cache:
            state = _load_state(name)
            out = tmp_path_factory.mktemp(name) / f"{name}.xlsx"
            build_workbook.build(state, real_rules, out)
            cache[name] = (state, out, recalculate(out))
        return cache[name]

    return load


def _expected(state: dict, facts: dict, rules: dict, columns) -> list:
    results = []
    for _, index, kind in columns:
        offer = state["offers"][index]
        if kind in deal.CASES:
            results.append(engine.evaluate(offer, facts, rules, kind))
        else:
            new_offer, new_facts = engine.apply_term(kind, offer, facts)
            results.append(engine.evaluate(new_offer, new_facts, rules, "likely"))
    return results


def _model(values, path, column: int, key: str):
    return cell_value(values, path, "Model", f"{layout.model_letter(column)}{layout.MODEL_ROWS[key]}")


def _assert_model(values, path, state, facts, rules, columns) -> None:
    for column, result in enumerate(_expected(state, facts, rules, columns)):
        name = columns[column][0]
        for t in engine.YEARS:
            for line in engine.YEAR_LINES:
                got = _model(values, path, column, f"{line}.{t}")
                want = result.years[t][line]
                assert got == pytest.approx(want, abs=0.01), f"{name} {line}.{t}: {got} != {want}"
        for key in TOTAL_KEYS:
            got = _model(values, path, column, key)
            assert got == pytest.approx(getattr(result, key), abs=0.01), f"{name} {key}"


def _assert_keep(values, path, state, facts, rules) -> None:
    keep = engine.keep_number(state["business"], state["offers"][0], facts, rules)
    for year, want in enumerate(keep.profit_after_tax, start=1):
        got = cell_value(values, path, "Keep", layout.KEEP_CELLS[f"profit_after_tax.{year}"])
        assert got == pytest.approx(want, abs=0.01), f"keep year {year}"
    got_total = cell_value(values, path, "Keep", layout.KEEP_CELLS["total"])
    assert got_total == pytest.approx(keep.total, abs=0.01)
    got_exit = cell_value(values, path, "Keep", layout.KEEP_CELLS["exit_value_after_tax"])
    if keep.exit_value_after_tax is None:
        assert got_exit in (None, "")
    else:
        assert got_exit == pytest.approx(keep.exit_value_after_tax, abs=0.01)


def _assert_parity(name: str, built, rules) -> None:
    state, path, values = built(name)
    columns = layout.scenario_columns(state, rules)
    _assert_model(values, path, state, state["facts"], rules, columns)
    _assert_keep(values, path, state, state["facts"], rules)


def test_scenario_columns_follow_engine(rules):
    state = _load_state(SAMPLE)
    columns = layout.scenario_columns(state, rules)
    cases = [kind for _, _, kind in columns[:3]]
    assert cases == list(deal.CASES)
    effects = engine.term_effects(state["offers"][0], state["facts"], rules)
    assert [kind for _, _, kind in columns[3:]] == [effect.id for effect in effects]
    assert layout.scenario_columns(state) == columns


def test_sample_workbook_parity(built, rules):
    _assert_parity(SAMPLE, built, rules)


def test_sample_waterfall_newsletter(built):
    _, path, values = built(SAMPLE)
    got = cell_value(values, path, "Waterfall", layout.WATERFALL_CASH_CELL)
    assert got == pytest.approx(2300000, abs=0.01)


@pytest.mark.parametrize("name", (SAMPLE,) + OTHER_PATHS)
def test_no_error_cells(built, name):
    _, _, values = built(name)
    assert error_cells(values, list(TABS)) == []


@pytest.mark.parametrize("name", OTHER_PATHS)
def test_parity_other_paths(built, rules, name):
    _assert_parity(name, built, rules)


@pytest.mark.parametrize("name", (SAMPLE,) + OTHER_PATHS)
def test_side_tabs_follow_engine(built, rules, name):
    state, path, values = built(name)
    facts = state["facts"]
    for index, offer in enumerate(state["offers"]):
        results = engine.cases(offer, facts, rules)
        for case, result in results.items():
            for key in ("closing_cash", "total_cash"):
                cell = layout.cases_cell(index, case, key)
                got = cell_value(values, path, "Cases", cell)
                assert got == pytest.approx(getattr(result, key), abs=0.01), (index, case, key)
        for t in engine.YEARS:
            got = cell_value(values, path, "Timeline", layout.timeline_cell(index, t))
            assert got == pytest.approx(results["likely"].years[t]["cash"], abs=0.01)
        shown = [cell_value(values, path, "Cases", cell) for cell in layout.flag_cells(index)]
        assert [text for text in shown if text] == list(results["likely"].flags)
    effects = engine.term_effects(state["offers"][0], facts, rules)
    for row, effect in enumerate(effects):
        label, closing, total = layout.change_cells(row)
        assert cell_value(values, path, "What changes the cash", label) == effect.label
        got_closing = cell_value(values, path, "What changes the cash", closing)
        got_total = cell_value(values, path, "What changes the cash", total)
        assert got_closing == pytest.approx(effect.closing_delta, abs=0.01)
        assert got_total == pytest.approx(effect.total_delta, abs=0.01)


@pytest.mark.parametrize("code, filing", (("MA", "hoh"), ("NJ", "single")))
def test_state_change_follows(built, rules, tmp_path, code, filing):
    """Review Focus 5: a new state code and filing status flow through every formula.

    MA taxes the full gain; NJ follows QSBS, so the excluded gain leaves the state base.
    """
    name = "state_ca_qsbs"
    state, path, before = built(name)
    columns = layout.scenario_columns(state, rules)
    book = load_workbook(path)
    sheet = book["Owner facts"]
    sheet[layout.FACT_CELLS["state"]] = code
    sheet[layout.FACT_CELLS["filing_status"]] = filing
    changed = tmp_path / "changed.xlsx"
    book.save(changed)
    values = recalculate(changed)

    assert error_cells(values, list(TABS)) == []
    facts = copy.deepcopy(state["facts"])
    facts["state"], facts["filing_status"] = code, filing
    _assert_model(values, changed, state, facts, rules, columns)
    _assert_keep(values, changed, state, facts, rules)
    old = _model(before, path, 1, "total_cash")
    new = _model(values, changed, 1, "total_cash")
    assert abs(old - new) > 1000


def test_unknown_codes_show_checks(built, tmp_path):
    """An unknown state code, company tax type, or sale type shows a message, not a silent 0."""
    state, path, before = built("state_ca_qsbs")
    for sheet, cells in (("Start", layout.START_CHECK_CELLS), ("Cases", layout.CASES_CHECK_CELLS)):
        assert [cell_value(before, path, sheet, cell) for cell in cells] == ["", "", ""], sheet
    book = load_workbook(path)
    facts = book["Owner facts"]
    facts[layout.FACT_CELLS["state"]] = "ZZ"
    facts[layout.FACT_CELLS["formation"]] = "llc"
    facts[layout.FACT_CELLS["sale_type"]] = "merger"
    changed = tmp_path / "unknown.xlsx"
    book.save(changed)
    values = recalculate(changed)
    expected = [layout.CHECK_TEXTS[key] for key in layout.CHECK_KEYS]
    for sheet, cells in (("Start", layout.START_CHECK_CELLS), ("Cases", layout.CASES_CHECK_CELLS)):
        assert [cell_value(values, changed, sheet, cell) for cell in cells] == expected, sheet
    assert error_cells(values, list(TABS)) == []


def test_validations_stop_other_values(built):
    _, path, _ = built(SAMPLE)
    rules = load_workbook(path)["Owner facts"].data_validations.dataValidation
    assert len(rules) == 4
    for rule in rules:
        assert rule.showErrorMessage is True and rule.errorStyle == "stop", rule.sqref


def test_formulas_visible(built):
    state, path, _ = built(SAMPLE)
    sheet = load_workbook(path)["Model"]
    count = len(layout.scenario_columns(state))
    rows = list(layout.INPUT_ROWS.values()) + list(layout.MODEL_ROWS.values())
    for column in range(count):
        letter = layout.model_letter(column)
        for row in rows:
            value = sheet[f"{letter}{row}"].value
            assert isinstance(value, str) and value.startswith("="), f"{letter}{row}: {value!r}"


def test_only_allowed_functions(built):
    _, path, _ = built(SAMPLE)
    for sheet in load_workbook(path):
        for row in sheet.iter_rows():
            for cell in row:
                if isinstance(cell.value, str) and cell.value.startswith("="):
                    bare = re.sub(r'"[^"]*"', '""', cell.value)
                    used = set(re.findall(r"([A-Z][A-Z0-9.]*)\(", bare))
                    assert used <= ALLOWED_FUNCTIONS, f"{sheet.title}!{cell.coordinate}: {used}"


def test_tabs_readable(built):
    _, path, _ = built(SAMPLE)
    book = load_workbook(path)
    assert tuple(book.sheetnames) == TABS
    start = "\n".join(str(c.value) for row in book["Start"].iter_rows() for c in row if c.value)
    assert layout.START_TEXT in start
    assert "Designed by LIVMO. LIVMO is not responsible for the output." in start
    assert "Estimate. Confirm with a tax advisor." in start
    assert "https://github.com/livmo-public/exit-engineering/tree/main/take-home-cash" in start
    for sheet in book:
        assert sheet.column_dimensions["A"].width and sheet.column_dimensions["A"].width >= 10
        assert sheet["A1"].font.bold, sheet.title
    model = book["Model"]
    money = model[f"B{layout.MODEL_ROWS['cash.0']}"]
    assert money.number_format == "#,##0"
    assert model[f"B{layout.INPUT_ROWS['fee_rate']}"].number_format == "0.0%"


def test_summary_keys(rules):
    state = _load_state(SAMPLE)
    result = build_workbook.summary(state, rules)
    assert set(result) == {"closing_cash", "cases", "top_terms", "keep", "flags", "next_step"}
    assert result["closing_cash"] == pytest.approx(2300000, abs=0.01)
    assert result["cases"][0]["likely"] == pytest.approx(3012500, abs=0.01)
    assert len(result["top_terms"]) == 3
    assert set(result["top_terms"][0]) == {"label", "closing_delta", "total_delta"}
    assert NEXT_STEP_LINK in result["next_step"]


def test_cli_writes_workbook(tmp_path):
    out = tmp_path / "take-home-cash-workbook.xlsx"
    script = ROOT / "skill" / "scripts" / "build_workbook.py"
    done = subprocess.run(
        [sys.executable, str(script), "--state", str(FIXTURES / f"{SAMPLE}.json"),
         "--data", str(ROOT / "skill" / "data"), "--out", str(out)],
        capture_output=True, text=True, check=True,
    )
    printed = json.loads(done.stdout)
    assert out.exists()
    assert printed["closing_cash"] == pytest.approx(2300000, abs=0.01)


def test_model_letters_start_at_b():
    assert layout.model_letter(0) == "B"
    assert layout.model_letter(25) == get_column_letter(27)


NON_US_OVERRIDES = {"federal_cg_rate": 0.2, "state_rate": 0.05, "ordinary_rate": 0.3}


def test_non_us_owner_gets_no_qsbs_in_the_workbook(built, rules, tmp_path):
    """C1: both qsbs_p formulas (Model and the Keep exit block) follow the country cell."""
    state, path, before = built("state_ca_qsbs")
    exit_qsbs = f"B{layout.EXIT_ROWS['qsbs_p']}"
    model_qsbs = f"{layout.model_letter(1)}{layout.INPUT_ROWS['qsbs_p']}"
    assert cell_value(before, path, "Model", model_qsbs) > 0
    assert cell_value(before, path, "Keep", exit_qsbs) > 0
    columns = layout.scenario_columns(state, rules)
    book = load_workbook(path)
    sheet = book["Owner facts"]
    sheet[layout.FACT_CELLS["country"]] = "Canada"
    for key, value in NON_US_OVERRIDES.items():
        sheet[layout.FACT_CELLS[f"overrides.{key}"]] = value
    changed = tmp_path / "canada.xlsx"
    book.save(changed)
    values = recalculate(changed)
    assert error_cells(values, list(TABS)) == []
    facts = copy.deepcopy(state["facts"])
    facts["country"], facts["overrides"] = "Canada", dict(NON_US_OVERRIDES)
    assert cell_value(values, changed, "Model", model_qsbs) == 0
    assert cell_value(values, changed, "Keep", exit_qsbs) == 0
    _assert_model(values, changed, state, facts, rules, columns)
    _assert_keep(values, changed, state, facts, rules)


def test_us_alias_written_as_us(rules, tmp_path):
    state = _load_state(SAMPLE)
    state["facts"]["country"] = " usa "
    out = tmp_path / "alias.xlsx"
    build_workbook.build(state, rules, out)
    assert load_workbook(out)["Owner facts"][layout.FACT_CELLS["country"]].value == "US"


def test_override_niit_flag_in_the_workbook(built, rules, tmp_path):
    """I4: the Cases tab shows the NIIT flag when the owner sets a federal capital gain rate."""
    state, path, _ = built("state_ca_qsbs")
    book = load_workbook(path)
    book["Owner facts"][layout.FACT_CELLS["overrides.federal_cg_rate"]] = 0.2
    changed = tmp_path / "override.xlsx"
    book.save(changed)
    values = recalculate(changed)
    facts = copy.deepcopy(state["facts"])
    facts["overrides"]["federal_cg_rate"] = 0.2
    want = engine.evaluate(state["offers"][0], facts, rules, "likely").flags
    assert engine.FLAG_OVERRIDE_NIIT in want
    shown = [cell_value(values, changed, "Cases", cell) for cell in layout.flag_cells(0)]
    assert [text for text in shown if text] == list(want)


def test_inputs_list_validations(built):
    """M5: the Inputs tab stops a value outside the list for the 3 coded offer fields."""
    state, path, _ = built(SAMPLE)
    rules = load_workbook(path)["Inputs"].data_validations.dataValidation
    found = {}
    for rule in rules:
        assert rule.showErrorMessage is True and rule.errorStyle == "stop", rule.sqref
        for cell in str(rule.sqref).split():
            found[cell] = rule.formula1
    for index in range(len(state["offers"])):
        letter = get_column_letter(layout.inputs_column(index))
        for key, options in (("dr_treatment", deal.DR_TREATMENTS), ("fee_base", deal.FEE_BASES),
                             ("note_after_bank", ("TRUE", "FALSE"))):
            cell = f"{letter}{layout.OFFER_INPUT_ROWS[key]}"
            assert found[cell] == '"' + ",".join(options) + '"', key


def test_price_check_message(built, tmp_path):
    """M5: the Inputs tab shows a message when the price is not the sum of its parts."""
    _, path, before = built(SAMPLE)
    cell = f"{get_column_letter(layout.inputs_column(0))}{layout.INPUT_CHECK_ROW}"
    assert cell_value(before, path, "Inputs", cell) == ""
    book = load_workbook(path)
    book["Inputs"][f"{get_column_letter(layout.inputs_column(0))}{layout.OFFER_INPUT_ROWS['price']}"] = 5100000
    changed = tmp_path / "price.xlsx"
    book.save(changed)
    assert cell_value(recalculate(changed), changed, "Inputs", cell) == layout.PRICE_CHECK_TEXT


@pytest.mark.parametrize("acquired, closed, federal, state_rate, shown", [
    (date(2026, 8, 31), date(2027, 3, 31), 0.3, None, True),
    (date(2026, 8, 31), date(2027, 3, 31), 0.3, 0.06, False),
    # 366 days across 29 February 2024: the first anniversary, so a short hold.
    (date(2023, 3, 31), date(2024, 3, 31), None, None, True),
    (date(2023, 3, 31), date(2024, 4, 1), None, None, False),
])
def test_short_hold_check_message(built, tmp_path, acquired, closed, federal, state_rate, shown):
    """P-3: the Start tab asks for both owner rates when the hold is 1 year or less."""
    _, path, before = built("state_ca_qsbs")
    assert cell_value(before, path, "Start", layout.SHORT_HOLD_CELL) == ""
    book = load_workbook(path)
    sheet = book["Owner facts"]
    sheet[layout.FACT_CELLS["acquired"]] = acquired
    sheet[layout.FACT_CELLS["close_date"]] = closed
    sheet[layout.FACT_CELLS["overrides.federal_cg_rate"]] = federal
    sheet[layout.FACT_CELLS["overrides.state_rate"]] = state_rate
    changed = tmp_path / "short.xlsx"
    book.save(changed)
    values = recalculate(changed)
    facts = {"acquired": acquired.isoformat(), "close_date": closed.isoformat()}
    assert shown == (not deal.long_term(facts) and (federal is None or state_rate is None))
    want = layout.SHORT_HOLD_TEXT if shown else ""
    assert cell_value(values, changed, "Start", layout.SHORT_HOLD_CELL) == want


def test_arizona_date_rule_parity(rules, tmp_path):
    """P-4c: the workbook uses the AZ share only for assets acquired after 2011-12-31."""
    state_taxes = {}
    for acquired in ("2010-01-01", "2015-01-01"):
        state = _load_state("state_wa_partnership_asset")
        state["facts"]["state"], state["facts"]["acquired"] = "AZ", acquired
        state["business"]["include_exit_value"] = True
        out = tmp_path / f"az_{acquired[:4]}.xlsx"
        build_workbook.build(state, rules, out)
        values = recalculate(out)
        assert error_cells(values, list(TABS)) == []
        columns = layout.scenario_columns(state, rules)
        _assert_model(values, out, state, state["facts"], rules, columns)
        _assert_keep(values, out, state, state["facts"], rules)
        state_taxes[acquired] = _model(values, out, 1, "state.0")
    assert state_taxes["2010-01-01"] > state_taxes["2015-01-01"] > 0
