"""Input and reference tabs: Start, Owner facts, Inputs, Tax rules, Terms, Sources.

The Tax rules tab holds the real rule tables and one active block. The active block
picks the filing status brackets and the state row by formula from the Owner facts
cells, so every Model formula follows a change of state code or filing status.
Functions never change the dicts they receive; they return new values.
"""

import json
from datetime import date

from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

import deal
import tax
import workbook_layout as lay
import workbook_model as wm

BOLD = Font(bold=True)
TITLE = Font(bold=True, size=14)
WRAP = Alignment(wrap_text=True, vertical="top")
INPUT_FILL = PatternFill("solid", start_color="00FFF2CC", end_color="00FFF2CC")
LINK = Font(color="000563C1", underline="single")
DATE_FORMAT = "yyyy-mm-dd"

FACT_LABELS = {
    "formation": "Company tax type", "sale_type": "Sale type (stock or asset)",
    "country": "Country of tax", "state": "State code on the closing date",
    "filing_status": "Filing status (single, mfj, hoh)", "other_income": "Other income each year",
    "ownership_pct": "Share of the company you own", "acquired": "Date you got the shares",
    "close_date": "Closing date", "basis": "Your tax basis in the shares",
    "material_participation": "You work in the business (material participation)",
    "c_to_s_recent": "C to S conversion in the last 5 years",
    "qsbs.original_issuance": "QSBS: shares bought from the company at issue",
    "qsbs.gross_assets_ok": "QSBS: company gross assets under the cap at issue",
    "qsbs.qualified_business": "QSBS: qualified business",
    "overrides.federal_cg_rate": "Owner federal capital gain rate (blank: use brackets)",
    "overrides.state_rate": "Owner state rate (blank: use the state row)",
    "overrides.ordinary_rate": "Owner federal ordinary rate (blank: use brackets)",
    "business.ttm_ebitda": "EBITDA, last 12 months", "business.growth_rate": "Yearly growth rate",
    "business.include_exit_value": "Show the year-5 business value on Keep",
}
FACT_PERCENT = {"ownership_pct", "overrides.federal_cg_rate", "overrides.state_rate",
                "overrides.ordinary_rate", "business.growth_rate"}
FACT_MONEY = {"other_income", "basis", "business.ttm_ebitda"}
FACT_DATES = {"acquired", "close_date"}
FACT_LISTS = {"formation": deal.FORMATIONS, "sale_type": deal.SALE_TYPES,
              "filing_status": deal.FILING_STATUSES}
OFFER_EXTRA_LABELS = {
    "holdback_likely_pct": "Holdback share likely released",
    "earnout_likely_pct": "Earnout share likely paid",
    "note_after_bank": "Seller note paid after the bank loan",
}
COUNT_KEYS = {"holdback_months", "earnout_years", "note_years", "retention_years"}
OFFER_LISTS = {"dr_treatment": deal.DR_TREATMENTS, "fee_base": deal.FEE_BASES,
               "note_after_bank": ("TRUE", "FALSE")}

TERMS = (
    ("Headline price", "The price in the offer. It includes cash, holdback, earnout, seller note, and rollover."),
    ("Cash at close", "The part of the price that the buyer pays on the closing day."),
    ("Holdback", "Part of the price that the buyer keeps for a period to pay claims. The buyer pays the rest after the period."),
    ("Earnout", "Part of the price that the buyer pays only if the business meets targets after the sale."),
    ("Seller note", "Part of the price that the buyer pays over years, with interest. The note is a loan from you to the buyer."),
    ("Rollover equity", "Shares in the buyer company that you get for part of the price. It is not cash."),
    ("Retention pay", "Pay for your work after the sale. The tax on it is ordinary income tax."),
    ("Working capital peg", "The working capital level that the price assumes. Less working capital at close lowers the price."),
    ("Deferred revenue", "Cash that customers paid for work that the business did not do yet. Some buyers deduct it as debt."),
    ("Debt payoff", "Debt that the business pays off from the price at closing."),
    ("Advisor fee", "The fee to the deal advisor, as a rate on the headline price, the cash at close, or the cash received."),
    ("Basis", "Your tax cost in the shares. The gain is the amount you get minus the basis."),
    ("Ordinary part", "In an asset sale of a pass-through company, the part of the gain taxed as ordinary income."),
    ("Corporate asset basis", "In a C corp asset sale, the tax cost of the assets inside the company."),
    ("QSBS", "Qualified small business stock. A C corp owner who meets the rules pays no federal tax on part of the gain, up to a cap."),
    ("NIIT", "Net investment income tax: 3.8% on investment income above a threshold."),
    ("Worst case", "No holdback release, no earnout, and no retention pay. The seller note pays."),
    ("Likely case", "The holdback and earnout shares that you expect, and full retention pay."),
    ("Best case", "Full holdback release, full earnout, and full retention pay."),
    ("Closing cash", "The cash that you keep on the closing day after fees and tax."),
    ("Total cash", "The cash that you keep in years 0 to 5 after fees and tax. Rollover and cash kept are not in it."),
)


def _title(ws, text: str, subtitle: str | None = None) -> None:
    ws["A1"] = text
    ws["A1"].font = TITLE
    if subtitle:
        ws["A2"] = subtitle


def _header(ws, row: int, values: list) -> None:
    for column, value in enumerate(values, start=1):
        ws.cell(row=row, column=column, value=value).font = BOLD


def _widths(ws, widths: dict) -> None:
    for letter, width in widths.items():
        ws.column_dimensions[letter].width = width


def _iso_date(value):
    return date.fromisoformat(value) if isinstance(value, str) else value


# ---------------------------------------------------------------- Start
def write_start(ws) -> None:
    _title(ws, "Take-home cash workbook")
    rows = (
        lay.START_TEXT, lay.LIVMO_LABEL, f"Tax numbers: {lay.TAX_LABEL}",
        "Change a yellow input cell on Owner facts or Inputs. Every result follows.",
        "Tabs: Owner facts and Inputs hold your values. Tax rules holds the tax tables. "
        "Model holds the math, one column per scenario. Waterfall, Cases, Timeline, "
        "What changes the cash, Compare, and Keep show the results.",
        lay.NEXT_STEP,
    )
    for row, text in enumerate(rows, start=3):
        ws.cell(row=row, column=1, value=text).alignment = WRAP
    link = ws.cell(row=3 + len(rows), column=1, value=lay.REPO_URL)
    link.hyperlink = lay.REPO_URL
    link.font = LINK
    write_checks(ws, lay.START_CHECK_CELLS)
    ws[lay.SHORT_HOLD_CELL] = f"={lay.rules_ref(lay.active_cell('short_hold_check'))}"
    ws[lay.SHORT_HOLD_CELL].font = Font(bold=True, color="00C00000")
    _widths(ws, {"A": 110})


def write_checks(ws, cells: tuple) -> None:
    """Input check messages from the Tax rules active block. A blank cell means no problem."""
    header = cells[0][0] + str(int(cells[0][1:]) - 1)
    ws[header] = "Input checks (blank: no problem)"
    ws[header].font = BOLD
    for cell, key in zip(cells, lay.CHECK_KEYS):
        ws[cell] = f"={lay.rules_ref(lay.active_cell(key))}"
        ws[cell].font = Font(bold=True, color="00C00000")


# ---------------------------------------------------------------- Owner facts
def _fact_value(state: dict, key: str):
    if key.startswith("business."):
        business = state.get("business") or {}
        return business.get(key.split(".", 1)[1])
    facts = state["facts"]
    if "." in key:
        group, name = key.split(".", 1)
        return facts[group][name]
    if key == "country":
        return deal.normalize_country(facts[key])
    return _iso_date(facts[key]) if key in FACT_DATES else facts[key]


def _approval(state: dict, path: str) -> str:
    return (state.get("approvals") or {}).get(path, "Not approved")


def _source(state: dict, path: str, default: str) -> str:
    return (state.get("sources") or {}).get(path, default)


def _validate(ws, cell: str, options) -> None:
    """List validation that stops a value outside the list."""
    rule = DataValidation(type="list", formula1='"' + ",".join(options) + '"', allow_blank=False,
                          showErrorMessage=True, errorStyle="stop", errorTitle="Value not in the list",
                          error="Select a value from the list.")
    ws.add_data_validation(rule)
    rule.add(cell)


def write_facts(ws, state: dict, rules: dict, file_sources: dict) -> None:
    _title(ws, "Owner facts", "Yellow cells are inputs. A blank override cell means no override.")
    _header(ws, 3, ["Fact", "Value", "Source", "Approval", "Key"])
    for key, cell in lay.FACT_CELLS.items():
        row = int(cell[1:])
        path = key if key.startswith("business.") else f"facts.{key}"
        default = file_sources.get(key.split(".")[-1], "Owner answer")
        ws.cell(row=row, column=1, value=FACT_LABELS[key])
        target = ws[cell]
        target.value = _fact_value(state, key)
        target.fill = INPUT_FILL
        if key in FACT_PERCENT:
            target.number_format = lay.PERCENT
        elif key in FACT_MONEY:
            target.number_format = lay.MONEY
        elif key in FACT_DATES:
            target.number_format = DATE_FORMAT
        ws.cell(row=row, column=3, value=_source(state, path, default))
        ws.cell(row=row, column=4, value=_approval(state, path))
        ws.cell(row=row, column=5, value=path)
    for key, options in FACT_LISTS.items():
        _validate(ws, lay.FACT_CELLS[key], options)
    _validate(ws, lay.FACT_CELLS["state"], sorted(rules["states"]))
    _widths(ws, {"A": 52, "B": 16, "C": 40, "D": 16, "E": 32})


# ---------------------------------------------------------------- Inputs
def _offer_format(cell, key: str) -> None:
    if key in deal.PERCENT_KEYS:
        cell.number_format = lay.PERCENT
    elif key in COUNT_KEYS:
        cell.number_format = "0"
    elif key in deal.MONEY_KEYS or key in deal.SIGNED_KEYS:
        cell.number_format = lay.MONEY


def write_inputs(ws, state: dict, file_sources: dict) -> None:
    _title(ws, "Inputs", "One value column per offer, at 100% of the company. Yellow cells are inputs.")
    ws.cell(row=3, column=1, value="Field").font = BOLD
    ws.cell(row=lay.INPUT_NAME_ROW, column=1, value="Offer name")
    for key, row in lay.OFFER_INPUT_ROWS.items():
        ws.cell(row=row, column=1, value=OFFER_EXTRA_LABELS.get(key) or wm.INPUT_LABELS[key])
    widths = {"A": 40}
    for index, offer in enumerate(state["offers"]):
        column = lay.inputs_column(index)
        for offset, text in enumerate((offer.get("name") or f"Offer {index + 1}", "Source", "Approval")):
            ws.cell(row=3, column=column + offset, value=text).font = BOLD
        ws.cell(row=lay.INPUT_NAME_ROW, column=column, value=offer.get("name"))
        for key, row in lay.OFFER_INPUT_ROWS.items():
            path = f"offers.{index}.{key}"
            cell = ws.cell(row=row, column=column, value=offer[key])
            cell.fill = INPUT_FILL
            _offer_format(cell, key)
            ws.cell(row=row, column=column + 1,
                    value=_source(state, path, file_sources.get(key, "Owner answer")))
            ws.cell(row=row, column=column + 2, value=_approval(state, path))
        letter = ws.cell(row=3, column=column).column_letter
        for key, options in OFFER_LISTS.items():
            _validate(ws, f"{letter}{lay.OFFER_INPUT_ROWS[key]}", options)
        check = ws.cell(row=lay.INPUT_CHECK_ROW, column=column, value=_price_check(index))
        check.font = Font(bold=True, color="00C00000")
        for offset, width in enumerate((16, 34, 14)):
            widths[ws.cell(row=3, column=column + offset).column_letter] = width
    ws.cell(row=lay.INPUT_CHECK_ROW, column=1,
            value="Check: price against its parts (blank: no problem)").font = BOLD
    _widths(ws, widths)


def _price_check(offer_index: int) -> str:
    """Message formula: blank text when the price equals the sum of its parts, as in check_offer."""
    ref = lambda key: lay.inputs_ref(offer_index, key)  # noqa: E731
    parts = "+".join(ref(key) for key in deal.PART_KEYS)
    return (f'=IF(ABS({ref("price")}-({parts}))>{deal.PRICE_TOLERANCE},'
            f'"{lay.PRICE_CHECK_TEXT}","")')


# ---------------------------------------------------------------- Tax rules
def _write_table(ws, row: int, title: str, header: list, rows: list) -> int:
    """Write a titled table. Returns the first data row."""
    ws.cell(row=row, column=1, value=title).font = BOLD
    _header(ws, row + 1, header)
    for offset, values in enumerate(rows):
        for column, value in enumerate(values, start=1):
            ws.cell(row=row + 2 + offset, column=column, value=value)
    return row + 2


def _format_range(ws, column: str, first: int, last: int, fmt: str) -> None:
    for row in range(first, last + 1):
        ws[f"{column}{row}"].number_format = fmt


def _federal_tables(ws, rules: dict, row: int) -> tuple[dict, int]:
    federal, at = rules["federal"], {}
    first = _write_table(ws, row, "Federal rates", ["Item", "Value"], [
        ["Corporate rate", federal["corporate_rate"]], ["Rate on the 28% gain", federal["rate_28"]],
        ["NIIT rate", federal["niit"]["rate"]]])
    at["corporate"], at["rate_28"], at["niit_rate"] = (f"$B${first + i}" for i in range(3))
    _format_range(ws, "B", first, first + 2, lay.PERCENT)
    row = first + 4
    first = _write_table(ws, row, "NIIT threshold", ["Filing status", "Threshold"],
                         [[s, federal["niit"]["threshold"][s]] for s in deal.FILING_STATUSES])
    last = first + len(deal.FILING_STATUSES) - 1
    at["niit_codes"], at["niit_values"] = f"$A${first}:$A${last}", f"$B${first}:$B${last}"
    _format_range(ws, "B", first, last, lay.MONEY)
    row = last + 2
    for kind, name in (("ordinary", "Ordinary"), ("capital_gain", "Capital gain")):
        for part, label, fmt in ((0, "lower bounds", lay.MONEY), (1, "rates", lay.PERCENT)):
            table = federal[kind]
            count = len(table[deal.FILING_STATUSES[0]])
            data = [[index + 1] + [table[s][index][part] for s in deal.FILING_STATUSES]
                    for index in range(count)]
            first = _write_table(ws, row, f"{name} brackets: {label}",
                                 ["Bracket"] + list(deal.FILING_STATUSES), data)
            last = first + count - 1
            at[f"{kind}.{part}"] = f"$B${first}:$D${last}"
            at[f"{kind}.header"] = f"$B${first - 1}:$D${first - 1}"
            for column in "BCD":
                _format_range(ws, column, first, last, fmt)
            row = last + 2
    ws.cell(row=row, column=1, value="Federal source")
    ws.cell(row=row, column=2, value=federal["source_url"])
    ws.cell(row=row, column=3, value=federal["checked"])
    return at, row + 2


def _window_row(window: dict, years_cell: str, row: int, acquired: str) -> list:
    schedule = window["schedule"]
    if len(schedule) > 3:
        raise deal.InputError("A QSBS window can hold at most 3 (years, percent) pairs.")
    pairs = [value for pair in schedule for value in pair] + [None] * (6 - 2 * len(schedule))
    match = (f'=IF(AND(OR(A{row}="",A{row}<={acquired}),'
             f'OR(B{row}="",{acquired}<=B{row})),1,0)')
    percent = "=" + "".join(
        f'IF(AND({y}{row}<>"",{y}{row}<={years_cell}),{p}{row},' for y, p in
        (("G", "H"), ("E", "F"), ("C", "D"))) + "0" + ")" * 3
    return ([_iso_date(window["acquired_from"]), _iso_date(window["acquired_to"])] + pairs
            + [window["dollar_cap"], window.get("gross_assets_cap"), match, percent])


def _qsbs_table(ws, rules: dict, row: int, years_cell: str) -> tuple[dict, int]:
    windows = rules["qsbs"]["windows"]
    acquired = lay.facts_ref("acquired")
    data = [_window_row(w, years_cell, row + 2 + i, acquired) for i, w in enumerate(windows)]
    data.append(["No window", None, None, None, None, None, None, None, 0, None, 1, 0])
    header = ["Acquired from", "Acquired to", "Years 1", "Percent 1", "Years 2", "Percent 2",
              "Years 3", "Percent 3", "Dollar cap", "Gross assets cap", "Match", "Percent now"]
    first = _write_table(ws, row, "QSBS windows (the last row catches no match)", header, data)
    last = first + len(data) - 1
    for column, fmt in (("A", DATE_FORMAT), ("B", DATE_FORMAT), ("D", lay.PERCENT),
                        ("F", lay.PERCENT), ("H", lay.PERCENT), ("I", lay.MONEY),
                        ("J", lay.MONEY), ("L", lay.PERCENT)):
        _format_range(ws, column, first, last, fmt)
    ws.cell(row=last + 1, column=1, value="QSBS source")
    ws.cell(row=last + 1, column=2, value=rules["qsbs"]["source_url"])
    ws.cell(row=last + 1, column=3, value=rules["qsbs"]["checked"])
    at = {"match": f"$K${first}:$K${last}", "percent": f"$L${first}:$L${last}",
          "cap": f"$I${first}:$I${last}"}
    return at, last + 3


STATE_COLUMNS = ("rate", "cg_share", "surtax_rate", "surtax_threshold", "surtax_base",
                 "cg_only_rate", "cg_only_exemption", "corporate_rate", "qsbs_conforms")
STATE_LETTERS = dict(zip(STATE_COLUMNS, "CDEFGHIJK"))


def _states_table(ws, rules: dict, row: int) -> tuple[dict, int]:
    state_cell = lay.facts_ref("state")
    data = []
    for offset, (code, values) in enumerate(sorted(rules["states"].items())):
        r = row + 2 + offset
        data.append([code, values["name"]] + [values[key] for key in STATE_COLUMNS]
                    + [f'=IF(A{r}={state_cell},1,0)', values.get("tax_year"),
                       values.get("source_url"), values.get("checked"), values.get("note"),
                       _iso_date(values.get(tax.DATE_RULE_KEY)), values.get("owner_note")])
    data.append(["No match", "State not in the table (set an owner state rate)",
                 0, 0, 0, 0, "income", 0, 0, 0, False, 1, None, None, None, None, None, None])
    header = (["Code", "Name"] + list(STATE_COLUMNS)
              + ["Match", "Tax year", "Source", "Checked", "Note", "Gain share only if acquired after",
                 "Owner note"])
    first = _write_table(ws, row, "States (the last row catches no match)", header, data)
    last = first + len(data) - 1
    for key in ("rate", "cg_share", "surtax_rate", "cg_only_rate", "corporate_rate"):
        _format_range(ws, STATE_LETTERS[key], first, last, lay.PERCENT)
    for key in ("surtax_threshold", "cg_only_exemption"):
        _format_range(ws, STATE_LETTERS[key], first, last, lay.MONEY)
    at = {key: f"${STATE_LETTERS[key]}${first}:${STATE_LETTERS[key]}${last}" for key in STATE_COLUMNS}
    at["match"] = f"$L${first}:$L${last}"
    at["note"] = f"$P${first}:$P${last}"
    _format_range(ws, "Q", first, last, DATE_FORMAT)
    at["share_after"] = f"$Q${first}:$Q${last}"
    at["owner_note"] = f"$R${first}:$R${last}"
    return at, last + 3


# 29 February dates for the 1-year hold check. The first row (0) catches earlier dates.
LEAP_YEARS = tuple(year for year in range(1904, 2200, 4) if year % 100 or year % 400 == 0)


def _leap_table(ws, row: int) -> str:
    """Write the 29 February dates. Returns the absolute range of the date column."""
    data = [[0]] + [[date(year, 2, 29)] for year in LEAP_YEARS]
    first = _write_table(ws, row, "29 February dates (for the 1-year hold check)", ["Date"], data)
    last = first + len(data) - 1
    _format_range(ws, "A", first + 1, last, DATE_FORMAT)
    return f"$A${first}:$A${last}"


def _r(ref: str) -> str:
    """Tax rules range or cell as an absolute reference with the tab name."""
    return f"'{lay.TAB_RULES}'!{ref}"


# deal.normalize_country maps these names to US. Excel compares text without case.
US_NAMES = ("US", "USA", "U.S.", "United States", "United States of America")


def _us_check(cell: str) -> str:
    """TRUE when the country cell holds a United States name."""
    return "=OR(" + ",".join(f'{cell}="{name}"' for name in US_NAMES) + ")"


def _known_check(cell: str, allowed, key: str) -> str:
    """Message formula: blank text when the cell holds one of the allowed codes."""
    known = ",".join(f'{cell}="{code}"' for code in allowed)
    return f'=IF(OR({known}),"","{lay.CHECK_TEXTS[key]}")'


def _cg_share(a: dict, states: dict) -> str:
    """tax.state_rules_for: cg_share is 1 for assets acquired on or before the date rule.

    A blank date cell reads as 0, so the rule needs a date above 0.
    """
    after = f"INDEX({_r(states['share_after'])},{a['state_row']})"
    share = f"INDEX({_r(states['cg_share'])},{a['state_row']})"
    dated = f"AND({after}>0,{lay.facts_ref('acquired')}<={after})"
    return f"=IF({a['state_set']},1,IF({dated},1,{share}))"


def _long_term(leap: str) -> str:
    """deal.long_term: the close is after the first anniversary of the acquired date.

    The anniversary is 365 days later, plus 1 day when a 29 February falls in the year.
    """
    acquired, closed = lay.facts_ref("acquired"), lay.facts_ref("close_date")
    leap_days = f"MATCH({acquired}+365,{_r(leap)},1)-MATCH({acquired},{_r(leap)},1)"
    return f"=({closed}-{acquired})>365+{leap_days}"


def _active_formulas(layout: lay.RulesLayout, fed: dict, qsbs: dict, states: dict,
                     rules_states: dict, leap: str) -> dict:
    a, f = layout.active, lay.facts_ref
    setting = a["state_set"]

    def state_value(key: str, when_set: str) -> str:
        return f"=IF({setting},{when_set},INDEX({_r(states[key])},{a['state_row']}))"

    other = a["other"]
    return {
        "filing_status": f"={f('filing_status')}", "state": f"={f('state')}",
        "state_row": f"=MATCH(1,{_r(states['match'])},0)",
        "rate": state_value("rate", f("overrides.state_rate")),
        "cg_share": _cg_share(a, states),
        "surtax_rate": state_value("surtax_rate", "0"),
        "surtax_threshold": state_value("surtax_threshold", "0"),
        "surtax_base": state_value("surtax_base", '"income"'),
        "surtax_on_gain": f'={a["surtax_base"]}="capital_gains"',
        "surtax_floor": f"=IF({a['surtax_on_gain']},0,{other})",
        "cg_only_rate": state_value("cg_only_rate", "0"),
        "cg_only_exemption": state_value("cg_only_exemption", "0"),
        "qsbs_conforms": state_value("qsbs_conforms", "FALSE"),
        # The flag shows the owner note. A blank cell reads as 0 through INDEX, so the
        # formula tests it for "" first.
        "state_note": (f'=IF({setting},"{tax.OVERRIDE_NOTE}",'
                       f'IF(INDEX({_r(states["owner_note"])},{a["state_row"]})="","",'
                       f'INDEX({_r(states["owner_note"])},{a["state_row"]})))'),
        "state_corporate_rate": f"=INDEX({_r(states['corporate_rate'])},{a['state_row']})",
        "federal_corporate_rate": f"={_r(fed['corporate'])}", "rate_28": f"={_r(fed['rate_28'])}",
        "niit_rate": f"={_r(fed['niit_rate'])}",
        "niit_threshold": (f"=INDEX({_r(fed['niit_values'])},"
                           f"MATCH({a['filing_status']},{_r(fed['niit_codes'])},0))"),
        "holding_years": f"=({f('close_date')}-{f('acquired')})/365.25",
        "long_term": _long_term(leap),
        "window_row": f"=MATCH(1,{_r(qsbs['match'])},0)",
        "window_percent": f"=INDEX({_r(qsbs['percent'])},{a['window_row']})",
        "window_cap": f"=INDEX({_r(qsbs['cap'])},{a['window_row']})",
        "is_c_corp": f'={f("formation")}="c_corp"',
        "is_us": _us_check(f("country")),
        "gain_is_nii": f"=OR({a['is_c_corp']},NOT({f('material_participation')}))",
        "fed_cg_set": f'={f("overrides.federal_cg_rate")}<>""',
        "state_set": f'={f("overrides.state_rate")}<>""',
        "ordinary_set": f'={f("overrides.ordinary_rate")}<>""',
        "state_check": (f"=IF(AND(NOT({setting}),{a['state_row']}={len(rules_states) + 1}),"
                        f'"{lay.CHECK_TEXTS["state_check"]}","")'),
        "formation_check": _known_check(f("formation"), deal.FORMATIONS, "formation_check"),
        "sale_type_check": _known_check(f("sale_type"), deal.SALE_TYPES, "sale_type_check"),
        "short_hold_check": (f"=IF(AND(NOT({a['long_term']}),"
                             f"OR(NOT({a['fed_cg_set']}),NOT({setting}))),"
                             f'"{lay.SHORT_HOLD_TEXT}","")'),
        "other": f"=MAX(0,{f('other_income')})",
        "s_ord_other": "=" + wm.bracket_tax("ordinary", other, layout),
        "s_cg_other": "=" + wm.bracket_tax("capital_gain", other, layout),
    }


ACTIVE_LABELS = {
    "filing_status": "Filing status", "state": "State code", "state_row": "State row in the table",
    "rate": "State rate", "cg_share": "Share of the gain the state taxes",
    "surtax_rate": "State surtax rate", "surtax_threshold": "State surtax threshold",
    "surtax_base": "State surtax base", "surtax_on_gain": "Surtax on the gain only",
    "surtax_floor": "Surtax income before the sale", "cg_only_rate": "State gain-only rate",
    "cg_only_exemption": "State gain-only exemption", "qsbs_conforms": "State follows QSBS",
    "state_corporate_rate": "State corporate rate", "federal_corporate_rate": "Federal corporate rate",
    "rate_28": "Rate on the 28% gain", "niit_rate": "NIIT rate", "niit_threshold": "NIIT threshold",
    "holding_years": "Years held at close", "long_term": "Held more than 1 year at close",
    "window_row": "QSBS window row",
    "window_percent": "QSBS percent for the years held", "window_cap": "QSBS dollar cap",
    "is_c_corp": "C corp", "is_us": "Owner pays tax in the US",
    "state_note": "State note", "gain_is_nii": "Sale gain counts for NIIT",
    "fed_cg_set": "Federal capital gain override set", "state_set": "State override set",
    "ordinary_set": "Federal ordinary override set", "other": "Other income (0 or more)",
    "s_ord_other": "Ordinary tax on other income", "s_cg_other": "Capital gain tax on other income",
    "state_check": "Check: state code", "formation_check": "Check: company tax type",
    "sale_type_check": "Check: sale type", "short_hold_check": "Check: 1-year hold",
}
ACTIVE_PERCENT = {"rate", "cg_share", "surtax_rate", "cg_only_rate", "state_corporate_rate",
                  "federal_corporate_rate", "rate_28", "niit_rate", "window_percent"}
ACTIVE_TEXT = {"filing_status", "state", "state_row", "surtax_base", "surtax_on_gain",
               "qsbs_conforms", "window_row", "is_c_corp", "is_us", "state_note", "gain_is_nii",
               "fed_cg_set",
               "state_set", "ordinary_set", "state_check", "formation_check", "sale_type_check",
               "long_term", "short_hold_check"}


def _write_active(ws, layout: lay.RulesLayout, formulas: dict, fed: dict) -> None:
    ws.cell(row=lay.ACTIVE_FIRST_ROW - 1, column=1,
            value="Active rules (picked by formula from Owner facts)").font = BOLD
    for index, key in enumerate(lay.ACTIVE_KEYS):
        row = lay.ACTIVE_FIRST_ROW + index
        ws.cell(row=row, column=1, value=ACTIVE_LABELS[key])
        cell = ws.cell(row=row, column=2, value=formulas[key])
        if key in ACTIVE_PERCENT:
            cell.number_format = lay.PERCENT
        elif key == "holding_years":
            cell.number_format = lay.YEARS_FORMAT
        elif key not in ACTIVE_TEXT:
            cell.number_format = lay.MONEY
    filing = layout.active["filing_status"]
    for kind, name in (("ordinary", "ordinary"), ("capital_gain", "capital gain")):
        b = layout.brackets[kind]
        _header(ws, b["header"], [f"Active {name} bracket", "Lower bound", "Rate", "Tax at the lower bound"])
        column = f"MATCH({filing},{_r(fed[f'{kind}.header'])},0)"
        for index, row in enumerate(range(b["first"], b["last"] + 1)):
            ws.cell(row=row, column=1, value=index + 1)
            ws.cell(row=row, column=2, value=f"=INDEX({_r(fed[f'{kind}.0'])},{index + 1},{column})")
            ws.cell(row=row, column=3, value=f"=INDEX({_r(fed[f'{kind}.1'])},{index + 1},{column})")
            base = "=0" if index == 0 else f"=D{row - 1}+(B{row}-B{row - 1})*C{row - 1}"
            ws.cell(row=row, column=4, value=base)
            ws[f"B{row}"].number_format = lay.MONEY
            ws[f"C{row}"].number_format = lay.PERCENT
            ws[f"D{row}"].number_format = lay.MONEY


def write_rules(ws, rules: dict, layout: lay.RulesLayout) -> None:
    _title(ws, "Tax rules", f"Tax year {rules.get('tax_year')}. {lay.TAX_LABEL}")
    fed, row = _federal_tables(ws, rules, layout.tables_start)
    years_cell = layout.active["holding_years"]
    qsbs, row = _qsbs_table(ws, rules, row, years_cell)
    states, row = _states_table(ws, rules, row)
    leap = _leap_table(ws, row)
    formulas = _active_formulas(layout, fed, qsbs, states, rules["states"], leap)
    _write_active(ws, layout, formulas, fed)
    _widths(ws, {"A": 40, "B": 16, "C": 14, "D": 16, "E": 12, "F": 14, "G": 14, "H": 12,
                 "I": 14, "J": 14, "K": 14, "L": 12, "M": 10, "N": 40, "O": 12, "P": 60, "Q": 16, "R": 60})


# ---------------------------------------------------------------- Terms and Sources
def write_terms(ws) -> None:
    _title(ws, "Terms", "Plain definitions of the terms in this workbook.")
    _header(ws, 3, ["Term", "Definition"])
    for row, (term, text) in enumerate(TERMS, start=4):
        ws.cell(row=row, column=1, value=term)
        ws.cell(row=row, column=2, value=text).alignment = WRAP
    _widths(ws, {"A": 26, "B": 100})


def _data_sources(rules: dict, data_dir) -> list:
    rows = [["Federal brackets, NIIT, corporate rate", rules["federal"]["source_url"],
             rules["federal"]["checked"]],
            ["QSBS windows", rules["qsbs"]["source_url"], rules["qsbs"]["checked"]]]
    rows += [[f"State: {values['name']} ({code})", values.get("source_url"), values.get("checked")]
             for code, values in sorted(rules["states"].items())]
    for name, label in (("structure.json", "Starting deal structure"),
                        ("comps.json", "Software sale multiples")):
        path = data_dir / name
        if path.exists():
            doc = json.loads(path.read_text(encoding="utf-8"))
            rows.append([label, doc.get("source_url") or doc.get("source"),
                         doc.get("checked", "Byte copy of the SaaS Valuation Metrics file")])
    return rows


def write_sources(ws, rules: dict, data_dir) -> None:
    _title(ws, "Sources", "Every default with its source and the date checked.")
    _header(ws, 3, ["Default", "Source", "Checked"])
    for row, values in enumerate(_data_sources(rules, data_dir), start=4):
        for column, value in enumerate(values, start=1):
            ws.cell(row=row, column=column, value=value)
    _widths(ws, {"A": 48, "B": 100, "C": 40})
