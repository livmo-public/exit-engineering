"""Model tab formulas: steps 1 to 17 of the per-year math, one column per scenario.

Each formula repeats the engine math in engine.py line for line. Tax rule values come
from the active block on the Tax rules tab, so a new state code or filing status on the
Owner facts tab flows through every formula.
Functions never change the dicts they receive; they return new values.
"""

from openpyxl.styles import Alignment, Font

import deal
import engine
import workbook_layout as lay

BOLD = Font(bold=True)
WRAP = Alignment(wrap_text=True, vertical="top")

TEXT_INPUTS = {"dr_treatment", "fee_base", "sale_type"}
FLAG_INPUTS = {"qsbs_facts", "c_corp_asset", "pass_asset"}
PERCENT_INPUTS = {"release_pct", "earnout_pct", "retention_pct", "note_rate", "fee_rate",
                  "corp_rate", "qsbs_p"}
COUNT_INPUTS = {"holdback_months", "holdback_year", "earnout_years", "note_years",
                "retention_years"}
TAX_LINES = {"corp_tax", "fed_ord", "fed_cg", "niit", "state", "tax"}

INPUT_LABELS = {
    "price": "Headline price", "cash_at_close": "Cash at close",
    "holdback_amount": "Holdback amount", "holdback_months": "Holdback months",
    "holdback_year": "Holdback release year", "release_pct": "Holdback share released",
    "earnout_max": "Earnout maximum", "earnout_years": "Earnout years",
    "earnout_pct": "Earnout share paid", "note_amount": "Seller note amount",
    "note_years": "Seller note years", "note_rate": "Seller note interest rate",
    "retention_amount": "Retention pay amount", "retention_years": "Retention pay years",
    "retention_pct": "Retention pay share paid", "rollover_value": "Rollover equity value",
    "cash_kept": "Cash kept by the owner", "wc_peg": "Working capital peg",
    "wc_actual": "Working capital at close", "dr_balance": "Deferred revenue balance",
    "dr_treatment": "Deferred revenue treatment", "debt_payoff": "Debt paid off at close",
    "fee_rate": "Advisor fee rate", "fee_base": "Advisor fee base", "legal": "Legal costs",
    "accounting": "Accounting costs", "other_costs": "Other deal costs",
    "ordinary_part": "Ordinary income part (asset sale)",
    "corp_asset_basis": "Corporate asset basis", "sale_type": "Sale type",
    "qsbs_facts": "QSBS facts all met", "c_corp_asset": "C corp asset sale",
    "pass_asset": "Pass-through asset sale", "corp_rate": "Corporate tax rate",
    "qsbs_p": "QSBS excluded share", "qsbs_cap": "QSBS cap",
}
LINE_LABELS = {
    "basis_left": "Owner basis left at the start of the year",
    "corp_basis_left": "Corporate asset basis left at the start of the year",
    "cap_left": "QSBS cap left at the start of the year",
    "exemption_left": "State exemption left at the start of the year",
    "gross": "Gross payments", "adj": "Price adjustments", "proceeds": "Proceeds",
    "interest": "Seller note interest", "retention": "Retention pay",
    "fees": "Fees and deal costs", "corp_tax": "Corporate tax", "owner_sale": "Owner sale amount",
    "gain": "Owner gain", "ord_sale": "Ordinary part of the gain", "cg": "Capital gain",
    "elig": "Gain eligible for QSBS", "excl": "QSBS excluded gain", "rate28": "Gain taxed at 28%",
    "normal": "Gain at normal rates", "ordinary": "Ordinary income",
    "state_cg": "Gain taxed by the state", "nii": "Net investment income",
    "magi": "Modified adjusted gross income", "fed_ord": "Federal ordinary income tax",
    "fed_cg": "Federal capital gain tax", "niit": "Net investment income tax",
    "state": "State tax", "tax": "Total tax", "cash": "Cash to the owner",
}
TOTAL_LABELS = {
    "closing_cash": "Cash on closing day", "total_cash": "Total cash, years 0 to 5",
    "total_tax": "Total tax", "total_fees": "Total fees and deal costs",
    "rollover_value": "Rollover equity value (not cash)",
    "cash_kept": "Cash kept by the owner (not in the totals)",
}


# ---------------------------------------------------------------- shared formula parts
def bracket_tax(kind: str, x: str, layout: lay.RulesLayout) -> str:
    """S(x): cumulative bracket tax at x. x must be an expression that is never below 0."""
    ranges = layout.brackets[kind]
    m = f"MATCH({x},{ranges['lowers']},1)"
    return (f"(INDEX({ranges['base']},{m})+({x}-INDEX({ranges['lowers']},{m}))"
            f"*INDEX({ranges['rates']},{m}))")


def state_tax(gain: str, income: str, exemption: str, layout: lay.RulesLayout) -> str:
    """tax.state_tax with the active (effective) state row. Returns the tax only."""
    a = layout.active
    g, i = f"MAX(0,{gain})", f"MAX(0,{income})"
    added = f"IF({a['surtax_on_gain']},{g},{i}+{g})"
    return (f"{a['rate']}*({a['cg_share']}*{g}+{i})"
            f"+{a['cg_only_rate']}*MAX(0,{g}-MAX(0,{exemption}))"
            f"+{a['surtax_rate']}*(MAX(0,{a['surtax_floor']}+{added}-{a['surtax_threshold']})"
            f"-MAX(0,{a['surtax_floor']}-{a['surtax_threshold']}))")


def federal_cg(normal: str, rate28: str, base: str, layout: lay.RulesLayout) -> str:
    """tax.federal_cg: the normal gain stacks on base plus the 28% gain (IRC 1(h)(1)(B))."""
    start = f"MAX(0,{base})+MAX(0,{rate28})"
    stacked = f"{start}+MAX(0,{normal})"
    return (f"{bracket_tax('capital_gain', stacked, layout)}"
            f"-{bracket_tax('capital_gain', start, layout)}"
            f"+{layout.active['rate_28']}*MAX(0,{rate28})")


def niit(nii: str, magi: str, layout: lay.RulesLayout) -> str:
    a = layout.active
    return f"{a['niit_rate']}*MIN(MAX(0,{nii}),MAX(0,{magi}-{a['niit_threshold']}))"


# ---------------------------------------------------------------- input block
def _term_inputs(kind: str, ref) -> dict:
    """Input formulas that one term changes, as in engine._TERM_RULES."""
    cash = ref("cash_at_close")
    if kind == "holdback_half":
        h = ref("holdback_amount")
        return {"holdback_amount": f"={h}-{h}/2", "cash_at_close": f"={cash}+{h}/2"}
    if kind == "earnout_half_to_cash":
        e = ref("earnout_max")
        return {"earnout_max": f"={e}-{e}/2", "cash_at_close": f"={cash}+{e}/2"}
    if kind == "note_to_cash":
        n = ref("note_amount")
        return {"note_amount": f"={n}-{n}", "cash_at_close": f"={cash}+{n}"}
    if kind == "dr_not_debt":
        d = ref("dr_treatment")
        return {"dr_treatment": f'=IF({d}="debt","none",{d})'}
    if kind == "peg_to_actual":
        return {"wc_peg": f"={ref('wc_actual')}"}
    if kind == "fee_cash_only":
        return {"fee_base": '="cash_at_close"'}
    if kind == "asset_to_stock":
        return {"sale_type": '="stock"'}
    if kind == "stock_to_asset":
        return {"sale_type": '="asset"'}
    if kind == "qsbs_met":
        return {"qsbs_facts": "=TRUE"}
    return {}


def _case_inputs(kind: str, ref) -> dict:
    """Case shares from deal.case_offer. A term column uses the likely case."""
    case = kind if kind in deal.CASES else "likely"
    if case == "worst":
        return {"release_pct": "=0", "earnout_pct": "=0", "retention_pct": "=0"}
    if case == "best":
        return {"release_pct": "=1", "earnout_pct": "=1", "retention_pct": "=1"}
    return {"release_pct": f"={ref('holdback_likely_pct')}",
            "earnout_pct": f"={ref('earnout_likely_pct')}", "retention_pct": "=1"}


def _derived_inputs(r, layout: lay.RulesLayout) -> dict:
    a, f = layout.active, lay.facts_ref
    qsbs = ",".join(f(f"qsbs.{key}") for key in deal.QSBS_KEYS)
    return {
        "holdback_year": f"=MAX(1,ROUNDUP({r('holdback_months')}/12,0))",
        "sale_type": f"={f('sale_type')}",
        "qsbs_facts": f"=AND({qsbs})",
        "c_corp_asset": f'=AND({a["is_c_corp"]},{r("sale_type")}="asset")',
        "pass_asset": f'=AND(NOT({a["is_c_corp"]}),{r("sale_type")}="asset")',
        "corp_rate": (f"=IF({r('c_corp_asset')},"
                      f"{a['federal_corporate_rate']}+{a['state_corporate_rate']},0)"),
        "qsbs_p": (f'=IF(AND({a["is_us"]},{a["is_c_corp"]},{r("sale_type")}="stock",'
                   f'{r("qsbs_facts")}),'
                   f"{a['window_percent']},0)"),
        "qsbs_cap": f"=IF({r('qsbs_p')}>0,MAX({a['window_cap']},10*{f('basis')}),0)",
    }


def input_formulas(offer_index: int, kind: str, letter: str, layout: lay.RulesLayout) -> dict:
    """Formulas for the input block of one Model column."""
    def src(key: str) -> str:
        return lay.inputs_ref(offer_index, key)

    def r(key: str) -> str:
        return f"{letter}{lay.INPUT_ROWS[key]}"

    formulas = {key: f"={src(key)}" for key in lay.INPUT_BLOCK if key in deal.OFFER_KEYS}
    formulas.update(_derived_inputs(r, layout))
    formulas.update(_case_inputs(kind, src))
    formulas.update(_term_inputs(kind, src))
    return formulas


# ---------------------------------------------------------------- per-year lines
class _Column:
    """Cell names for one Model column."""

    def __init__(self, letter: str):
        self.letter = letter

    def i(self, key: str) -> str:
        return f"{self.letter}{lay.INPUT_ROWS[key]}"

    def y(self, line: str, t: int) -> str:
        return f"{self.letter}{lay.MODEL_ROWS[f'{line}.{t}']}"


def _spread(amount: str, years: str, t: int) -> str:
    """engine._spread: equal yearly part in years 1..years."""
    return f"IF(AND({years}>0,{t}<={years}),{amount}/{years},0)"


def _carry_lines(c: _Column, t: int, layout: lay.RulesLayout) -> dict:
    """Carries at the start of year t: basis, corporate basis, QSBS cap, state exemption."""
    if t == 0:
        return {
            "basis_left": f"={lay.facts_ref('basis')}",
            "corp_basis_left": f"={c.i('corp_asset_basis')}",
            "cap_left": f"={c.i('qsbs_cap')}",
            "exemption_left": f"={layout.active['cg_only_exemption']}",
        }
    p = t - 1
    basis, corp = c.y("basis_left", p), c.y("corp_basis_left", p)
    net = f"{c.y('proceeds', p)}-{c.y('fees', p)}"
    return {
        "basis_left": f"={basis}-MIN({basis},MAX(0,{c.y('owner_sale', p)}))",
        "corp_basis_left": f"=IF({c.i('c_corp_asset')},{corp}-MIN({corp},MAX(0,{net})),{corp})",
        "cap_left": f"={c.y('cap_left', p)}-{c.y('elig', p)}",
        "exemption_left": f"=MAX(0,MAX(0,{c.y('exemption_left', p)})-MAX(0,{c.y('state_cg', p)}))",
    }


def _payment_lines(c: _Column, t: int) -> dict:
    """Steps 1 to 6."""
    if t == 0:
        dr = f'IF({c.i("dr_treatment")}="debt",{c.i("dr_balance")},0)'
        gross = f"={c.i('cash_at_close')}"
        adj = f"=({c.i('wc_actual')}-{c.i('wc_peg')})-{dr}-{c.i('debt_payoff')}"
        interest, retention = "=0", "=0"
    else:
        holdback = (f"IF({t}={c.i('holdback_year')},"
                    f"{c.i('holdback_amount')}*{c.i('release_pct')},0)")
        earnout = _spread(f"{c.i('earnout_max')}*{c.i('earnout_pct')}", c.i("earnout_years"), t)
        principal = _spread(c.i("note_amount"), c.i("note_years"), t)
        gross = f"={holdback}+{earnout}+{principal}"
        adj = "=0"
        years, note = c.i("note_years"), c.i("note_amount")
        balance = f"IF(AND({years}>0,{t}<={years}),{note}-({t}-1)*{note}/{years},0)"
        interest = f"={c.i('note_rate')}*{balance}"
        retention = "=" + _spread(f"{c.i('retention_amount')}*{c.i('retention_pct')}",
                                  c.i("retention_years"), t)
    base, rate, g = c.i("fee_base"), c.i("fee_rate"), c.y("gross", t)
    if t == 0:
        fee = (f'IF({base}="received",{rate}*{g},IF({base}="headline",{rate}*{c.i("price")},'
               f'{rate}*{c.i("cash_at_close")}))')
        fees = f"={fee}+{c.i('legal')}+{c.i('accounting')}+{c.i('other_costs')}"
    else:
        fees = f'=IF({base}="received",{rate}*{g},0)'
    return {"gross": gross, "adj": adj, "proceeds": f"={g}+{c.y('adj', t)}",
            "interest": interest, "retention": retention, "fees": fees}


def _sale_lines(c: _Column, t: int) -> dict:
    """Steps 7 to 11."""
    own = lay.facts_ref("ownership_pct")
    y = lambda line: c.y(line, t)  # noqa: E731
    net = f"{y('proceeds')}-{y('fees')}"
    ord_sale = (f"=IF({c.i('pass_asset')},MIN({own}*{c.i('ordinary_part')},{y('gain')}),0)"
                if t == 0 else "=0")
    p = c.i("qsbs_p")
    return {
        "corp_tax": (f"=IF({c.i('c_corp_asset')},"
                     f"MAX(0,{net}-{y('corp_basis_left')})*{c.i('corp_rate')},0)"),
        "owner_sale": f"={own}*({net}-{y('corp_tax')})",
        "gain": f"=MAX(0,{y('owner_sale')}-{y('basis_left')})",
        "ord_sale": ord_sale,
        "cg": f"={y('gain')}-{y('ord_sale')}",
        "elig": f"=IF({p}>0,MIN({y('cg')},{y('cap_left')}),0)",
        "excl": f"={p}*{y('elig')}",
        "rate28": f"=(1-{p})*{y('elig')}",
        "normal": f"={y('cg')}-{y('elig')}",
        "ordinary": f"={y('retention')}+{own}*{y('interest')}+{y('ord_sale')}",
    }


def _tax_lines(c: _Column, t: int, layout: lay.RulesLayout) -> dict:
    """Steps 12 to 16."""
    a, f = layout.active, lay.facts_ref
    own, other = f("ownership_pct"), f("other_income")
    y = lambda line: c.y(line, t)  # noqa: E731
    taxed_gain = f"{y('normal')}+{y('rate28')}"
    stacked = f"{a['other']}+MAX(0,{y('ordinary')})"
    ordinary_brackets = f"{bracket_tax('ordinary', stacked, layout)}-{a['s_ord_other']}"
    cg_brackets = federal_cg(y("normal"), y("rate28"), f"{other}+{y('ordinary')}", layout)
    return {
        "state_cg": f"=IF({a['qsbs_conforms']},{taxed_gain},{y('cg')})",
        "nii": f"={own}*{y('interest')}+IF({a['gain_is_nii']},{taxed_gain},0)",
        "magi": f"={other}+{y('ordinary')}+{taxed_gain}",
        "fed_ord": (f"=IF({a['ordinary_set']},{f('overrides.ordinary_rate')}*{y('ordinary')},"
                    f"{ordinary_brackets})"),
        "fed_cg": (f"=IF({a['fed_cg_set']},{f('overrides.federal_cg_rate')}*({taxed_gain}),"
                   f"{cg_brackets})"),
        "niit": f"=IF({a['fed_cg_set']},0,{niit(y('nii'), y('magi'), layout)})",
        "state": "=" + state_tax(y("state_cg"), y("ordinary"), y("exemption_left"), layout),
        "tax": f"={y('fed_cg')}+{y('fed_ord')}+{y('niit')}+{y('state')}",
        "cash": f"={y('owner_sale')}+{own}*{y('interest')}+{y('retention')}-{y('tax')}",
    }


def year_formulas(letter: str, t: int, layout: lay.RulesLayout) -> dict:
    """All carry, helper, and engine lines of year t for one Model column."""
    c = _Column(letter)
    lines = {}
    lines.update(_carry_lines(c, t, layout))
    lines.update(_payment_lines(c, t))
    lines.update(_sale_lines(c, t))
    lines.update(_tax_lines(c, t, layout))
    return lines


def total_formulas(letter: str) -> dict:
    c = _Column(letter)
    own = lay.facts_ref("ownership_pct")

    def total(line: str) -> str:
        return "=SUM(" + ",".join(c.y(line, t) for t in engine.YEARS) + ")"

    return {
        "closing_cash": f"={c.y('cash', 0)}",
        "total_cash": total("cash"),
        "total_tax": total("tax"),
        "total_fees": total("fees"),
        "rollover_value": f"={own}*{c.i('rollover_value')}",
        "cash_kept": f"={own}*{c.i('cash_kept')}",
    }


# ---------------------------------------------------------------- writer
def _format(cell, key: str) -> None:
    if key in PERCENT_INPUTS:
        cell.number_format = lay.PERCENT
    elif key in COUNT_INPUTS:
        cell.number_format = "0"
    elif key not in TEXT_INPUTS | FLAG_INPUTS:
        cell.number_format = lay.MONEY


def _write_labels(ws, columns: list) -> None:
    ws["A1"] = "Model: the per-year math, one column per scenario"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = f"Tax lines: {lay.TAX_LABEL} Edit inputs on Owner facts and Inputs, not here."
    for row, text in ((lay.MODEL_NAME_ROW, "Scenario"), (lay.MODEL_OFFER_ROW, "Offer"),
                      (lay.MODEL_KIND_ROW, "Case or term"), (lay.INPUT_ROWS["price"] - 1, "Input block")):
        ws.cell(row=row, column=1, value=text).font = BOLD
    for key, row in lay.INPUT_ROWS.items():
        ws.cell(row=row, column=1, value=INPUT_LABELS[key])
    for t, row in lay.YEAR_HEADER_ROWS.items():
        ws.cell(row=row, column=1, value=f"Year {t}" + (" (closing day)" if t == 0 else "")).font = BOLD
    for t in engine.YEARS:
        for line in lay.YEAR_BLOCK:
            ws.cell(row=lay.MODEL_ROWS[f"{line}.{t}"], column=1, value=f"Y{t} {LINE_LABELS[line]}")
    ws.cell(row=lay.TOTALS_HEADER["totals"], column=1, value="Totals").font = BOLD
    for key in lay.TOTAL_KEYS:
        ws.cell(row=lay.MODEL_ROWS[key], column=1, value=TOTAL_LABELS[key]).font = BOLD
    note = len(columns) + 2
    ws.cell(row=lay.MODEL_NAME_ROW, column=note, value="Note").font = BOLD
    for key, row in lay.MODEL_ROWS.items():
        if key.split(".")[0] in TAX_LINES or key == "total_tax":
            ws.cell(row=row, column=note, value=lay.TAX_LABEL)
    ws.column_dimensions["A"].width = 52
    ws.column_dimensions[lay.model_letter(len(columns))].width = 36
    ws.freeze_panes = f"B{lay.INPUT_ROWS['price']}"


def _write_column(ws, index: int, column: tuple, layout: lay.RulesLayout) -> None:
    name, offer_index, kind = column
    letter = lay.model_letter(index)
    ws[f"{letter}{lay.MODEL_NAME_ROW}"] = name
    ws[f"{letter}{lay.MODEL_OFFER_ROW}"] = offer_index + 1
    ws[f"{letter}{lay.MODEL_KIND_ROW}"] = kind
    for row in (lay.MODEL_NAME_ROW, lay.MODEL_OFFER_ROW, lay.MODEL_KIND_ROW):
        ws[f"{letter}{row}"].font = BOLD
        ws[f"{letter}{row}"].alignment = WRAP
    for key, formula in input_formulas(offer_index, kind, letter, layout).items():
        cell = ws[f"{letter}{lay.INPUT_ROWS[key]}"]
        cell.value = formula
        _format(cell, key)
    for t in engine.YEARS:
        for line, formula in year_formulas(letter, t, layout).items():
            cell = ws[f"{letter}{lay.MODEL_ROWS[f'{line}.{t}']}"]
            cell.value = formula
            cell.number_format = lay.MONEY
    for key, formula in total_formulas(letter).items():
        cell = ws[f"{letter}{lay.MODEL_ROWS[key]}"]
        cell.value = formula
        cell.number_format = lay.MONEY
        cell.font = BOLD
    ws.column_dimensions[letter].width = 20


def write_model(ws, columns: list, layout: lay.RulesLayout) -> None:
    """Write the Model tab: labels, then one column per scenario."""
    _write_labels(ws, columns)
    for index, column in enumerate(columns):
        _write_column(ws, index, column, layout)
