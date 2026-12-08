"""Build the take-home cash workbook (live formulas) and the chat summary.

CLI: python scripts/build_workbook.py --state progress.json --data data --out take-home-cash-workbook.xlsx
writes the workbook and prints the summary as JSON. The summary comes from the engine;
the workbook carries the same math as formulas, and a test compares the two.
Functions never change the dicts they receive; they return new values.
"""

import argparse
import json
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font

import deal
import engine
import tax
import workbook_layout as lay
import workbook_model as wm
import workbook_tabs as tabs
from deal import InputError

BOLD = Font(bold=True)
DATA_DIR = lay.RULES_PATH.parent

WATERFALL_LABELS = {
    "price": "Headline price", "holdback": "Holdback, paid later if no claims",
    "earnout": "Earnout, paid later if targets are met", "note": "Seller note, paid later",
    "rollover": "Rollover equity, not cash", "working_capital": "Working capital against the peg",
    "deferred_revenue": "Deferred revenue deducted from the price",
    "debt_payoff": "Debt paid off at closing", "fees": "Fees and deal costs",
    "corp_tax": "Corporate tax (C corp asset sale)", "other_owners": "Share of other owners",
    "tax": "Tax estimate", "cash": "Cash on closing day",
}
CASE_LABELS = {"closing_cash": "Cash on closing day", "total_cash": "Total cash, years 0 to 5",
               "total_tax": "Total tax", "total_fees": "Total fees and deal costs"}
FLAG_TEXTS = (engine.FLAG_NOTE_AFTER_BANK, engine.FLAG_C_TO_S, engine.FLAG_ROLLOVER,
              engine.FLAG_C_CORP_ASSET, engine.FLAG_QSBS, engine.FLAG_OVERRIDE,
              engine.FLAG_OVERRIDE_NIIT, engine.FLAG_STATE_QSBS)
KEEP_LABELS = {
    "company_profit": "Company profit before tax", "owner_profit": "Your share of the profit",
    "pass_federal": "Pass-through: federal ordinary tax", "pass_state": "Pass-through: state tax",
    "corp_tax": "C corp: corporate tax", "dividend": "C corp: dividend to you",
    "dividend_federal": "C corp: federal dividend tax", "dividend_niit": "C corp: NIIT on the dividend",
    "dividend_state": "C corp: state tax on the dividend", "profit_after_tax": "Profit after tax",
}
EXIT_LABELS = {
    "include": "Show the year-5 business value", "value": "Business value in year 5 (offer multiple)",
    "owner_sale": "Your share of the value", "gain": "Gain over your basis",
    "qsbs_p": "QSBS excluded share", "cap": "QSBS cap", "elig": "Gain eligible for QSBS",
    "rate28": "Gain taxed at 28%", "normal": "Gain at normal rates",
    "fed_cg": "Federal capital gain tax", "niit": "Net investment income tax",
    "state_cg": "Gain taxed by the state", "state": "State tax",
    "after_tax": "Business value after tax (stock sale, all cash)",
}
KEEP_TAX = {"pass_federal", "pass_state", "corp_tax", "dividend_federal", "dividend_niit",
            "dividend_state", "fed_cg", "niit", "state"}


def _model(column: int, key: str) -> str:
    row = lay.INPUT_ROWS.get(key) or lay.MODEL_ROWS[key]
    return lay.model_ref(column, row)


def _title(ws, text: str, widths: dict) -> None:
    ws["A1"] = text
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = f"Tax lines: {lay.TAX_LABEL}"
    for letter, width in widths.items():
        ws.column_dimensions[letter].width = width


def _put(ws, cell: str, formula, fmt: str = lay.MONEY, bold: bool = False) -> None:
    ws[cell] = formula
    ws[cell].number_format = fmt
    if bold:
        ws[cell].font = BOLD


# ---------------------------------------------------------------- Waterfall
def write_waterfall(ws) -> None:
    _title(ws, "Waterfall: offer 1, likely case", {"A": 44, "B": 18, "C": 40})
    tabs._header(ws, 3, ["Step", "Amount", "Note"])
    c = lay.likely_column(0)
    m = lambda key: _model(c, key)  # noqa: E731
    net0 = f"{m('proceeds.0')}-{m('fees.0')}-{m('corp_tax.0')}"
    formulas = {
        "price": f"={m('price')}", "holdback": f"=-{m('holdback_amount')}",
        "earnout": f"=-{m('earnout_max')}", "note": f"=-{m('note_amount')}",
        "rollover": f"=-{m('rollover_value')}",
        "working_capital": f"={m('wc_actual')}-{m('wc_peg')}",
        "deferred_revenue": f'=-IF({m("dr_treatment")}="debt",{m("dr_balance")},0)',
        "debt_payoff": f"=-{m('debt_payoff')}", "fees": f"=-{m('fees.0')}",
        "corp_tax": f"=-{m('corp_tax.0')}", "other_owners": f"={m('owner_sale.0')}-({net0})",
        "tax": f"=-{m('tax.0')}", "cash": f"={m('cash.0')}",
    }
    for line, row in lay.WATERFALL_ROWS.items():
        ws.cell(row=row, column=1, value=WATERFALL_LABELS[line]).font = BOLD if line == "cash" else Font()
        _put(ws, f"B{row}", formulas[line], bold=line == "cash")
        if line in ("tax", "corp_tax"):
            ws.cell(row=row, column=3, value=lay.TAX_LABEL)


# ---------------------------------------------------------------- Cases
def _flag_formulas(offer_index: int, layout: lay.RulesLayout) -> list:
    i = lambda key: lay.inputs_ref(offer_index, key)  # noqa: E731
    c = lay.likely_column(offer_index)
    a = layout.active
    conditions = (
        f"AND({i('note_amount')}>0,{i('note_after_bank')})",
        lay.facts_ref("c_to_s_recent"),
        f"{i('rollover_value')}>0",
        _model(c, "c_corp_asset"),
        f"{_model(c, 'qsbs_p')}>0",
        f"OR({a['fed_cg_set']},{a['state_set']},{a['ordinary_set']})",
        f"AND({a['is_us']},{a['gain_is_nii']},{a['fed_cg_set']})",
        f"AND({_model(c, 'qsbs_p')}>0,NOT({a['qsbs_conforms']}))",
    )
    if len(conditions) != len(FLAG_TEXTS) or len(FLAG_TEXTS) + 1 != lay.FLAG_COUNT:
        raise ValueError("Each flag text needs one condition and one Cases cell.")
    fixed = [f'=IF({cond},"{text}","")' for cond, text in zip(conditions, FLAG_TEXTS)]
    note = a["state_note"]
    # The note can be longer than 255 characters, so the formula reads it from its cell.
    state_note = (f'=IF({note}<>"","{engine.FLAG_STATE_NOTE}"&{note}&" {engine.TAX_LABEL}","")')
    return fixed + [state_note]


def write_cases(ws, state: dict, layout: lay.RulesLayout) -> None:
    _title(ws, "Cases: worst, likely, and best",
           {"A": 16, "B": 30, "C": 60, "D": 18, "E": 18, "F": 40, "H": 60})
    tabs.write_checks(ws, lay.CASES_CHECK_CELLS)
    tabs._header(ws, 3, ["Offer", "Line", "Worst", "Likely", "Best", "Note"])
    for index, offer in enumerate(state["offers"]):
        ws.cell(row=lay.cases_row(index, 0), column=1,
                value=offer.get("name") or f"Offer {index + 1}").font = BOLD
        for line_index, key in enumerate(lay.CASE_LINES):
            row = lay.cases_row(index, line_index)
            ws.cell(row=row, column=2, value=CASE_LABELS[key])
            for case_index, case in enumerate(deal.CASES):
                _put(ws, lay.cases_cell(index, case, key), f"={_model(3 * index + case_index, key)}")
            if key == "total_tax":
                ws.cell(row=row, column=6, value=lay.TAX_LABEL)
        for cell, formula in zip(lay.flag_cells(index), _flag_formulas(index, layout)):
            ws.cell(row=int(cell[1:]), column=2, value="Flag")
            ws[cell] = formula


# ---------------------------------------------------------------- Timeline and Compare
def write_timeline(ws, state: dict) -> None:
    _title(ws, "Timeline: cash by year, likely case", {"A": 26})
    tabs._header(ws, 3, ["Year"] + [o.get("name") or f"Offer {i + 1}"
                                    for i, o in enumerate(state["offers"])])
    total_row = lay.TIMELINE_FIRST_ROW + deal.HORIZON + 1
    for t in engine.YEARS:
        ws.cell(row=lay.TIMELINE_FIRST_ROW + t, column=1, value=f"Year {t}")
    ws.cell(row=total_row, column=1, value="Total cash").font = BOLD
    for index in range(len(state["offers"])):
        column = lay.likely_column(index)
        for t in engine.YEARS:
            _put(ws, lay.timeline_cell(index, t), f"={_model(column, f'cash.{t}')}")
        letter = lay.timeline_cell(index, 0)[0]
        cells = f"{letter}{lay.TIMELINE_FIRST_ROW}:{letter}{total_row - 1}"
        _put(ws, f"{letter}{total_row}", f"=SUM({cells})", bold=True)
        ws.column_dimensions[letter].width = 18


COMPARE_LINES = (
    ("Headline price", "price", None), ("Cash at close", "cash_at_close", None),
    ("Cash on closing day", "closing_cash", "likely"), ("Total cash, worst case", "total_cash", "worst"),
    ("Total cash, likely case", "total_cash", "likely"), ("Total cash, best case", "total_cash", "best"),
    ("Total tax, likely case", "total_tax", "likely"), ("Total fees, likely case", "total_fees", "likely"),
    ("Rollover equity value (not cash)", "rollover_value", "likely"),
    ("Cash kept by the owner", "cash_kept", "likely"),
)


def write_compare(ws, state: dict) -> None:
    _title(ws, "Compare: offers side by side", {"A": 36})
    offers = state["offers"]
    tabs._header(ws, 3, ["Line"] + [o.get("name") or f"Offer {i + 1}" for i, o in enumerate(offers)]
                 + ["Note"])
    for row, (label, key, case) in enumerate(COMPARE_LINES, start=4):
        ws.cell(row=row, column=1, value=label)
        for index in range(len(offers)):
            letter = lay.timeline_cell(index, 0)[0]
            if case is None:
                formula = f"={lay.inputs_ref(index, key)}"
            else:
                formula = f"={_model(3 * index + deal.CASES.index(case), key)}"
            _put(ws, f"{letter}{row}", formula)
            ws.column_dimensions[letter].width = 18
        if key == "total_tax":
            ws.cell(row=row, column=2 + len(offers), value=lay.TAX_LABEL)


# ---------------------------------------------------------------- What changes the cash
def write_changes(ws, state: dict, columns: list) -> None:
    _title(ws, "What changes the cash: offer 1, likely case", {"A": 46, "B": 24, "C": 24, "D": 12})
    tabs._header(ws, 3, ["Term change", "Change in closing cash", "Change in total cash", "Term id"])
    base = lay.likely_column(0)
    labels = dict(engine.TERM_CHANGES)
    first_term = 3 * len(state["offers"])
    for k, (_, _, term_id) in enumerate(columns[first_term:]):
        label, closing, total = lay.change_cells(k)
        ws[label] = labels[term_id]
        column = first_term + k
        _put(ws, closing, f"={_model(column, 'closing_cash')}-{_model(base, 'closing_cash')}")
        _put(ws, total, f"={_model(column, 'total_cash')}-{_model(base, 'total_cash')}")
        ws[f"D{lay.CHANGES_FIRST_ROW + k}"] = term_id
    note_row = lay.CHANGES_FIRST_ROW + len(columns) - first_term + 1
    ws.cell(row=note_row, column=1, value="Sorted by the change in total cash when the workbook was built.")


# ---------------------------------------------------------------- Keep
def _keep_year(t: int, layout: lay.RulesLayout) -> dict:
    a, f = layout.active, lay.facts_ref
    col = lay.KEEP_CELLS[f"profit_after_tax.{t}"][0]
    k = lambda line: f"{col}{lay.KEEP_ROWS[line]}"  # noqa: E731
    p, div = k("owner_profit"), k("dividend")
    pass_brackets = (f"{wm.bracket_tax('ordinary', a['other'] + f'+MAX(0,{p})', layout)}"
                     f"-{a['s_ord_other']}")
    div_brackets = (f"{wm.bracket_tax('capital_gain', a['other'] + f'+MAX(0,{div})', layout)}"
                    f"-{a['s_cg_other']}")
    return {
        "company_profit": f"={f('business.ttm_ebitda')}*(1+{f('business.growth_rate')})^{t}",
        "owner_profit": f"={f('ownership_pct')}*{k('company_profit')}",
        "pass_federal": f"=IF({a['ordinary_set']},{f('overrides.ordinary_rate')}*MAX(0,{p}),{pass_brackets})",
        "pass_state": "=" + wm.state_tax("0", p, "0", layout),
        "corp_tax": f"=({a['federal_corporate_rate']}+{a['state_corporate_rate']})*MAX(0,{p})",
        "dividend": f"={p}-{k('corp_tax')}",
        "dividend_federal": (f"=IF({a['fed_cg_set']},{f('overrides.federal_cg_rate')}*MAX(0,{div}),"
                             f"{div_brackets})"),
        "dividend_niit": (f"=IF({a['fed_cg_set']},0,"
                          f"{wm.niit(div, f('other_income') + '+' + div, layout)})"),
        "dividend_state": "=" + wm.state_tax("0", div, "0", layout),
        "profit_after_tax": (f"=IF({a['is_c_corp']},{div}-{k('dividend_federal')}-{k('dividend_niit')}"
                             f"-{k('dividend_state')},{p}-{k('pass_federal')}-{k('pass_state')})"),
    }


def _exit_formulas(layout: lay.RulesLayout) -> dict:
    a, f = layout.active, lay.facts_ref
    e = lambda line: f"B{lay.EXIT_ROWS[line]}"  # noqa: E731
    ebitda, include = f("business.ttm_ebitda"), f("business.include_exit_value")
    year5 = f"{lay.KEEP_CELLS['profit_after_tax.5'][0]}{lay.KEEP_ROWS['company_profit']}"
    qsbs = ",".join(f(f"qsbs.{key}") for key in deal.QSBS_KEYS)
    taxed = f"{e('normal')}+{e('rate28')}"
    cg = wm.federal_cg(e("normal"), e("rate28"), f("other_income"), layout)
    nii = f"IF({a['gain_is_nii']},{taxed},0)"
    magi = f"{f('other_income')}+{taxed}"
    return {
        "include": f"={include}",
        "value": f"=IF({ebitda}>0,{lay.inputs_ref(0, 'price')}/{ebitda}*{year5},0)",
        "owner_sale": f"={f('ownership_pct')}*{e('value')}",
        "gain": f"=MAX(0,{e('owner_sale')}-{f('basis')})",
        "qsbs_p": f"=IF(AND({a['is_us']},{a['is_c_corp']},{qsbs}),{a['window_percent']},0)",
        "cap": f"=IF({e('qsbs_p')}>0,MAX({a['window_cap']},10*{f('basis')}),0)",
        "elig": f"=IF({e('qsbs_p')}>0,MIN({e('gain')},{e('cap')}),0)",
        "rate28": f"=(1-{e('qsbs_p')})*{e('elig')}",
        "normal": f"={e('gain')}-{e('elig')}",
        "fed_cg": f"=IF({a['fed_cg_set']},{f('overrides.federal_cg_rate')}*({taxed}),{cg})",
        "niit": f"=IF({a['fed_cg_set']},0,{wm.niit(nii, magi, layout)})",
        "state_cg": f"=IF({a['qsbs_conforms']},{taxed},{e('gain')})",
        "state": "=" + wm.state_tax(e("state_cg"), "0", a["cg_only_exemption"], layout),
        "after_tax": (f'=IF(AND({include},{ebitda}>0),'
                      f'{e("owner_sale")}-{e("fed_cg")}-{e("niit")}-{e("state")},"")'),
    }


def write_keep(ws, layout: lay.RulesLayout) -> None:
    _title(ws, "Keep: after-tax profit if you keep the business (offer 1 price for the exit value)",
           {"A": 48, "B": 18, "C": 18, "D": 18, "E": 18, "F": 18, "G": 40})
    tabs._header(ws, 3, ["Line"] + [f"Year {t}" for t in range(1, deal.HORIZON + 1)] + ["Note"])
    for line, row in lay.KEEP_ROWS.items():
        ws.cell(row=row, column=1, value=KEEP_LABELS[line])
        if line in KEEP_TAX:
            ws.cell(row=row, column=7, value=lay.TAX_LABEL)
    for t in range(1, deal.HORIZON + 1):
        col = lay.KEEP_CELLS[f"profit_after_tax.{t}"][0]
        for line, formula in _keep_year(t, layout).items():
            _put(ws, f"{col}{lay.KEEP_ROWS[line]}", formula, bold=line == "profit_after_tax")
    ws.cell(row=lay.KEEP_TOTAL_ROW, column=1, value="Total, years 1 to 5").font = BOLD
    after = lay.KEEP_ROWS["profit_after_tax"]
    _put(ws, lay.KEEP_CELLS["total"], f"=SUM(B{after}:F{after})", bold=True)
    ws.cell(row=lay.EXIT_FIRST_ROW - 1, column=1, value="Optional exit value in year 5").font = BOLD
    for line, formula in _exit_formulas(layout).items():
        row = lay.EXIT_ROWS[line]
        ws.cell(row=row, column=1, value=EXIT_LABELS[line])
        fmt = lay.PERCENT if line == "qsbs_p" else lay.MONEY
        _put(ws, f"B{row}", formula, fmt=fmt, bold=line == "after_tax")
        if line in KEEP_TAX:
            ws.cell(row=row, column=7, value=lay.TAX_LABEL)


# ---------------------------------------------------------------- build and summary
def _file_sources() -> dict:
    """Offer and business keys to the owner files that give them (files.json)."""
    path = DATA_DIR / "files.json"
    if not path.exists():
        return {}
    sources: dict = {}
    for entry in json.loads(path.read_text(encoding="utf-8")):
        for key in entry["gives"]:
            text = f"{entry['id']}: {entry['name']}"
            sources[key] = f"{sources[key]}; {text}" if key in sources else text
    return sources


def _check(state: dict, rules: dict) -> None:
    if not state.get("offers"):
        raise InputError("The state has no offers. Add at least one offer.")
    for offer in state["offers"]:
        engine.evaluate(offer, state["facts"], rules, "likely")


def build(state: dict, rules: dict, out_path) -> Path:
    """Write the workbook with live formulas. Returns the path."""
    _check(state, rules)
    columns = lay.scenario_columns(state, rules)
    layout = lay.rules_layout(rules)
    sources = _file_sources()
    book = Workbook()
    sheets = {name: book.create_sheet(name) for name in lay.TABS}
    book.remove(book.worksheets[0])
    tabs.write_start(sheets[lay.TAB_START])
    tabs.write_facts(sheets[lay.TAB_FACTS], state, rules, sources)
    tabs.write_inputs(sheets[lay.TAB_INPUTS], state, sources)
    tabs.write_rules(sheets[lay.TAB_RULES], rules, layout)
    wm.write_model(sheets[lay.TAB_MODEL], columns, layout)
    write_waterfall(sheets[lay.TAB_WATERFALL])
    write_cases(sheets[lay.TAB_CASES], state, layout)
    write_timeline(sheets[lay.TAB_TIMELINE], state)
    write_changes(sheets[lay.TAB_CHANGES], state, columns)
    write_compare(sheets[lay.TAB_COMPARE], state)
    write_keep(sheets[lay.TAB_KEEP], layout)
    tabs.write_terms(sheets[lay.TAB_TERMS])
    tabs.write_sources(sheets[lay.TAB_SOURCES], rules, DATA_DIR)
    target = Path(out_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    book.save(target)
    return target


def _keep_summary(state: dict, rules: dict) -> dict | None:
    try:
        keep = engine.keep_number(state.get("business"), state["offers"][0], state["facts"], rules)
    except InputError:
        return None
    return {"profit_after_tax": list(keep.profit_after_tax), "total": keep.total,
            "exit_value_after_tax": keep.exit_value_after_tax}


def summary(state: dict, rules: dict) -> dict:
    """Chat summary from the engine: closing cash, cases, top terms, keep, flags, next step."""
    _check(state, rules)
    facts, offers = state["facts"], state["offers"]
    cases, flags = [], []
    for index, offer in enumerate(offers):
        results = engine.cases(offer, facts, rules)
        cases.append({"offer": offer.get("name") or f"Offer {index + 1}",
                      **{case: results[case].total_cash for case in deal.CASES}})
        flags.extend(flag for flag in results["likely"].flags if flag not in flags)
    effects = engine.term_effects(offers[0], facts, rules)
    return {
        "closing_cash": engine.evaluate(offers[0], facts, rules, "likely").closing_cash,
        "cases": cases,
        "top_terms": [{"label": e.label, "closing_delta": e.closing_delta,
                       "total_delta": e.total_delta} for e in effects[:3]],
        "keep": _keep_summary(state, rules),
        "flags": flags,
        "next_step": lay.NEXT_STEP,
    }


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the take-home cash workbook.")
    parser.add_argument("--state", required=True, help="Path to progress.json")
    parser.add_argument("--data", required=True, help="Folder that holds tax_rules.json")
    parser.add_argument("--out", required=True, help="Path of the workbook to write")
    args = parser.parse_args(argv)
    state = deal.load_state(args.state)
    rules = tax.load_rules(Path(args.data) / "tax_rules.json")
    try:
        build(state, rules, args.out)
        result = summary(state, rules)
    except InputError as error:
        print(f"Input error: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
