"""Row and column maps for the take-home cash workbook.

The builder writes cells at these positions, and the tests read the same positions.
Functions never change the dicts they receive; they return new values.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from openpyxl.utils import get_column_letter

import deal
import engine

TAB_START = "Start"
TAB_FACTS = "Owner facts"
TAB_INPUTS = "Inputs"
TAB_RULES = "Tax rules"
TAB_MODEL = "Model"
TAB_WATERFALL = "Waterfall"
TAB_CASES = "Cases"
TAB_TIMELINE = "Timeline"
TAB_CHANGES = "What changes the cash"
TAB_COMPARE = "Compare"
TAB_KEEP = "Keep"
TAB_TERMS = "Terms"
TAB_SOURCES = "Sources"
TABS = (TAB_START, TAB_FACTS, TAB_INPUTS, TAB_RULES, TAB_MODEL, TAB_WATERFALL, TAB_CASES,
        TAB_TIMELINE, TAB_CHANGES, TAB_COMPARE, TAB_KEEP, TAB_TERMS, TAB_SOURCES)

START_TEXT = (
    "This skill was designed by LIVMO. LIVMO is not responsible for its output. You supply the "
    "offer and the files and approve every number, and the results are yours. The skill "
    "estimates your take-home cash from an offer. It gives no tax, legal, or accounting advice."
)
LIVMO_LABEL = "Designed by LIVMO. LIVMO is not responsible for the output."
TAX_LABEL = "Estimate. Confirm with a tax advisor."
REPO_URL = "https://github.com/livmo-public/exit-engineering/tree/main/take-home-cash"
NEXT_STEP = "Book a 30-minute exit assessment: https://calendly.com/khaledazar/exit-builder"
RULES_PATH = Path(__file__).resolve().parent.parent / "data" / "tax_rules.json"

MONEY = "#,##0"
PERCENT = "0.0%"
YEARS_FORMAT = "0.00"

# ---------------------------------------------------------------- Owner facts
FACT_FIRST_ROW = 4
FACT_KEYS = (
    "formation", "sale_type", "country", "state", "filing_status", "other_income",
    "ownership_pct", "acquired", "close_date", "basis", "material_participation",
    "c_to_s_recent", "qsbs.original_issuance", "qsbs.gross_assets_ok", "qsbs.qualified_business",
    "overrides.federal_cg_rate", "overrides.state_rate", "overrides.ordinary_rate",
    "business.ttm_ebitda", "business.growth_rate", "business.include_exit_value",
)
FACT_CELLS = {key: f"B{FACT_FIRST_ROW + index}" for index, key in enumerate(FACT_KEYS)}

# ---------------------------------------------------------------- Inputs
INPUT_FIRST_ROW = 5
OFFER_INPUT_ROWS = {key: INPUT_FIRST_ROW + index for index, key in enumerate(deal.OFFER_KEYS)}
INPUT_NAME_ROW = 4
INPUT_CHECK_ROW = INPUT_FIRST_ROW + len(deal.OFFER_KEYS) + 1
PRICE_CHECK_TEXT = ("Price is not the sum of cash at close, holdback, earnout, seller note, "
                    "and rollover. Fix the price or a part.")


def inputs_column(offer_index: int) -> int:
    """Value column of one offer on the Inputs tab. Source and approval follow it."""
    return 2 + 3 * offer_index


# ---------------------------------------------------------------- Model
MODEL_NAME_ROW, MODEL_OFFER_ROW, MODEL_KIND_ROW = 3, 4, 5
INPUT_BLOCK = (
    "price", "cash_at_close", "holdback_amount", "holdback_months", "holdback_year",
    "release_pct", "earnout_max", "earnout_years", "earnout_pct", "note_amount", "note_years",
    "note_rate", "retention_amount", "retention_years", "retention_pct", "rollover_value",
    "cash_kept", "wc_peg", "wc_actual", "dr_balance", "dr_treatment", "debt_payoff", "fee_rate",
    "fee_base", "legal", "accounting", "other_costs", "ordinary_part", "corp_asset_basis",
    "sale_type", "qsbs_facts", "c_corp_asset", "pass_asset", "corp_rate", "qsbs_p", "qsbs_cap",
)
INPUT_ROWS = {key: 7 + index for index, key in enumerate(INPUT_BLOCK)}

# Carry and helper lines sit between the 21 engine lines, in the order the math needs them.
YEAR_BLOCK = (
    "basis_left", "corp_basis_left", "cap_left", "exemption_left",
    "gross", "adj", "proceeds", "interest", "retention", "fees", "corp_tax", "owner_sale",
    "gain", "ord_sale", "cg", "elig", "excl", "rate28", "normal", "ordinary", "state_cg",
    "nii", "magi", "fed_ord", "fed_cg", "niit", "state", "tax", "cash",
)
TOTAL_KEYS = ("closing_cash", "total_cash", "total_tax", "total_fees", "rollover_value",
              "cash_kept")


def _model_rows() -> tuple[dict, dict, dict]:
    rows, year_headers = {}, {}
    row = INPUT_ROWS[INPUT_BLOCK[-1]] + 2
    for t in engine.YEARS:
        year_headers[t] = row
        row += 1
        for line in YEAR_BLOCK:
            rows[f"{line}.{t}"] = row
            row += 1
        row += 1
    totals_header = {"totals": row}
    for key in TOTAL_KEYS:
        row += 1
        rows[key] = row
    return rows, year_headers, totals_header


MODEL_ROWS, YEAR_HEADER_ROWS, TOTALS_HEADER = _model_rows()


def model_letter(column_index: int) -> str:
    """Column letter of scenario column index 0, 1, ... on the Model tab (B, C, ...)."""
    return get_column_letter(2 + column_index)


def load_rules() -> dict:
    with open(RULES_PATH, encoding="utf-8") as handle:
        return json.load(handle)


def scenario_columns(state: dict, rules: dict | None = None) -> list[tuple[str, int, str]]:
    """(scenario name, offer index, case or term id) for each Model column.

    For each offer: worst, likely, best. Then for offer 1, one column per term in the
    engine order (likely case). rules defaults to the shipped tax rules file.
    """
    rules = rules if rules is not None else load_rules()
    columns = []
    for index, offer in enumerate(state["offers"]):
        name = offer.get("name") or f"Offer {index + 1}"
        columns.extend((f"{name}, {case} case", index, case) for case in deal.CASES)
    first = state["offers"][0]
    for effect in engine.term_effects(first, state["facts"], rules):
        columns.append((f"{first.get('name') or 'Offer 1'}: {effect.label}", 0, effect.id))
    return columns


def likely_column(offer_index: int) -> int:
    """Model column index of the likely case of an offer."""
    return 3 * offer_index + 1


# ---------------------------------------------------------------- Tax rules
@dataclass(frozen=True)
class RulesLayout:
    """Cell positions on the Tax rules tab. Ranges and cells are absolute references."""
    active: dict
    brackets: dict
    tables_start: int


ACTIVE_KEYS = (
    "filing_status", "state", "state_row", "rate", "cg_share", "surtax_rate",
    "surtax_threshold", "surtax_base", "surtax_on_gain", "surtax_floor", "cg_only_rate",
    "cg_only_exemption", "qsbs_conforms", "state_corporate_rate", "federal_corporate_rate",
    "rate_28", "niit_rate", "niit_threshold", "holding_years", "long_term", "window_row",
    "window_percent",
    "window_cap", "is_c_corp", "is_us", "gain_is_nii", "state_note", "fed_cg_set", "state_set",
    "ordinary_set",
    "other", "s_ord_other", "s_cg_other", "state_check", "formation_check", "sale_type_check",
    "short_hold_check",
)
CHECK_KEYS = ("state_check", "formation_check", "sale_type_check")
CHECK_TEXTS = {
    "state_check": "State code not in the table. Set an owner state rate.",
    "formation_check": "Company tax type not known. Use c_corp, s_corp, partnership, or sole.",
    "sale_type_check": "Sale type not known. Use stock or asset.",
}
START_CHECK_CELLS = ("A12", "A13", "A14")
# The short hold check shows on the Start tab only, below the 3 code checks.
SHORT_HOLD_CELL = "A15"
SHORT_HOLD_TEXT = ("Hold of 1 year or less. Set the owner federal capital gain rate "
                   "and the owner state rate.")
CASES_CHECK_CELLS = ("H4", "H5", "H6")
ACTIVE_FIRST_ROW = 4


def active_cell(key: str) -> str:
    """Tax rules cell (such as B5) of one active block value."""
    return f"B{ACTIVE_FIRST_ROW + ACTIVE_KEYS.index(key)}"


def rules_ref(cell: str) -> str:
    """Absolute reference to a Tax rules cell such as B5."""
    letters = "".join(ch for ch in cell if ch.isalpha())
    digits = cell[len(letters):]
    return f"'{TAB_RULES}'!${letters}${digits}"


def rules_layout(rules: dict) -> RulesLayout:
    federal = rules["federal"]
    counts = {kind: {len(federal[kind][status]) for status in deal.FILING_STATUSES}
              for kind in ("ordinary", "capital_gain")}
    for kind, sizes in counts.items():
        if len(sizes) != 1:
            raise deal.InputError(f"The {kind} brackets must have the same count for each filing status.")
    active = {key: rules_ref(f"B{ACTIVE_FIRST_ROW + i}") for i, key in enumerate(ACTIVE_KEYS)}
    row = ACTIVE_FIRST_ROW + len(ACTIVE_KEYS) + 1
    brackets = {}
    for kind in ("ordinary", "capital_gain"):
        count = counts[kind].pop()
        first, last = row + 1, row + count
        brackets[kind] = {
            "header": row, "first": first, "last": last,
            "lowers": f"'{TAB_RULES}'!$B${first}:$B${last}",
            "rates": f"'{TAB_RULES}'!$C${first}:$C${last}",
            "base": f"'{TAB_RULES}'!$D${first}:$D${last}",
        }
        row = last + 2
    return RulesLayout(active=active, brackets=brackets, tables_start=row + 1)


def facts_ref(key: str) -> str:
    """Absolute reference to an Owner facts value cell."""
    cell = FACT_CELLS[key]
    return f"'{TAB_FACTS}'!${cell[0]}${cell[1:]}"


def inputs_ref(offer_index: int, key: str) -> str:
    """Absolute reference to one offer value on the Inputs tab."""
    letter = get_column_letter(inputs_column(offer_index))
    return f"{TAB_INPUTS}!${letter}${OFFER_INPUT_ROWS[key]}"


def model_ref(column_index: int, row: int) -> str:
    return f"{TAB_MODEL}!${model_letter(column_index)}${row}"


# ---------------------------------------------------------------- Result tabs
WATERFALL_FIRST_ROW = 4
WATERFALL_LINES = (
    "price", "holdback", "earnout", "note", "rollover", "working_capital", "deferred_revenue",
    "debt_payoff", "fees", "corp_tax", "other_owners", "tax", "cash",
)
WATERFALL_ROWS = {line: WATERFALL_FIRST_ROW + i for i, line in enumerate(WATERFALL_LINES)}
WATERFALL_CASH_CELL = f"B{WATERFALL_ROWS['cash']}"

CASE_LINES = ("closing_cash", "total_cash", "total_tax", "total_fees")
CASE_COLUMNS = {"worst": "C", "likely": "D", "best": "E"}
CASES_FIRST_ROW = 4
FLAG_COUNT = 9
CASES_BLOCK = len(CASE_LINES) + FLAG_COUNT + 1


def cases_row(offer_index: int, line_index: int) -> int:
    return CASES_FIRST_ROW + CASES_BLOCK * offer_index + line_index


def cases_cell(offer_index: int, case: str, key: str) -> str:
    return f"{CASE_COLUMNS[case]}{cases_row(offer_index, CASE_LINES.index(key))}"


def flag_cells(offer_index: int) -> list[str]:
    first = len(CASE_LINES)
    return [f"C{cases_row(offer_index, first + j)}" for j in range(FLAG_COUNT)]


TIMELINE_FIRST_ROW = 4


def timeline_cell(offer_index: int, year: int) -> str:
    return f"{get_column_letter(2 + offer_index)}{TIMELINE_FIRST_ROW + year}"


CHANGES_FIRST_ROW = 4


def change_cells(index: int) -> tuple[str, str, str]:
    row = CHANGES_FIRST_ROW + index
    return f"A{row}", f"B{row}", f"C{row}"


KEEP_LINES = (
    "company_profit", "owner_profit", "pass_federal", "pass_state", "corp_tax", "dividend",
    "dividend_federal", "dividend_niit", "dividend_state", "profit_after_tax",
)
KEEP_FIRST_ROW = 4
KEEP_ROWS = {line: KEEP_FIRST_ROW + i for i, line in enumerate(KEEP_LINES)}
KEEP_TOTAL_ROW = KEEP_ROWS["profit_after_tax"] + 1
EXIT_LINES = (
    "include", "value", "owner_sale", "gain", "qsbs_p", "cap", "elig", "rate28", "normal",
    "fed_cg", "niit", "state_cg", "state", "after_tax",
)
EXIT_FIRST_ROW = KEEP_TOTAL_ROW + 3
EXIT_ROWS = {line: EXIT_FIRST_ROW + i for i, line in enumerate(EXIT_LINES)}
KEEP_CELLS = {
    **{f"profit_after_tax.{t}": f"{get_column_letter(1 + t)}{KEEP_ROWS['profit_after_tax']}"
       for t in range(1, deal.HORIZON + 1)},
    "total": f"B{KEEP_TOTAL_ROW}",
    "exit_value_after_tax": f"B{EXIT_ROWS['after_tax']}",
}
