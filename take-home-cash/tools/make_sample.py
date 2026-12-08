"""Generate the synthetic company "Sample Co." for the take-home cash skill.

Usage, from take-home-cash/:  python tools/make_sample.py [out_dir]   (default examples/sample-co)

Sample Co. is an S corporation with a stock sale offer. The owner is married, files jointly, and has
$800,000 of other income. The offer is the newsletter example: $5,000,000 price, $3,500,000 cash at
close, $500,000 holdback, and $1,000,000 earnout. All names and figures are invented.

Output folder: bs.csv (13 months), pl.csv (12 months), offer.md, progress.json (every stage gate
passes), and take-home-cash-workbook.xlsx. The four input files are byte-stable. The workbook
holds the same formulas on every run; the zip container inside it carries the build time.
"""
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "skill" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import build_workbook  # noqa: E402
import deal  # noqa: E402
import progress  # noqa: E402
import tax  # noqa: E402

DEFAULT_OUT = Path(__file__).resolve().parent.parent / "examples" / "sample-co"
DATA_DIR = SCRIPTS.parent / "data"
WORKBOOK_NAME = "take-home-cash-workbook.xlsx"

BS_PERIODS = ["2025-12"] + [f"2026-{month:02d}" for month in range(1, 13)]
PL_PERIODS = [f"2026-{month:02d}" for month in range(1, 13)]
TTM_REVENUE, TTM_EBITDA = 4_000_000, 1_000_000

FACTS = {
    "formation": "s_corp", "sale_type": "stock", "country": "US", "state": "TX",
    "filing_status": "mfj", "other_income": 800000, "ownership_pct": 1.0,
    "acquired": "2015-06-01", "close_date": "2027-03-31", "basis": 500000,
    "material_participation": True, "c_to_s_recent": False,
    "qsbs": {"original_issuance": False, "gross_assets_ok": False, "qualified_business": False},
    "overrides": {"federal_cg_rate": None, "state_rate": 0.05, "ordinary_rate": None},
}
OFFER = {
    "name": "Offer 1", "price": 5000000, "cash_at_close": 3500000, "holdback_amount": 500000,
    "holdback_months": 12, "holdback_likely_pct": 1.0, "earnout_max": 1000000, "earnout_years": 1,
    "earnout_likely_pct": 0.5, "note_amount": 0, "note_years": 0, "note_rate": 0,
    "note_after_bank": False, "rollover_value": 0, "retention_amount": 0, "retention_years": 0,
    "wc_peg": 600000, "wc_actual": 500000, "dr_balance": 200000, "dr_treatment": "debt",
    "debt_payoff": 0, "cash_kept": 0, "fee_rate": 0.05, "fee_base": "received", "legal": 90000,
    "accounting": 35000, "other_costs": 0, "ordinary_part": 40000, "corp_asset_basis": 0,
}
BUSINESS = {"is_saas": True, "ttm_revenue": TTM_REVENUE, "ttm_ebitda": TTM_EBITDA,
            "growth_rate": 0.05, "include_exit_value": True}
FILES = {"F1": "uploaded", "F2": "uploaded", "F3": "uploaded", "F4": "uploaded",
         "F5": "not_applicable", "F6": "missing"}

OFFER_LETTER = """# Letter of intent

This letter is synthetic. It belongs to the sample company "Sample Co." Every name and figure is invented.

The Buyer offers to buy 100% of the stock of Sample Co. on these terms.

## Price and payment

- Headline price: $5,000,000.
- Cash at close: $3,500,000.
- Holdback: $500,000. The Buyer holds it for 12 months. The Buyer pays it if no claim arises.
- Earnout: up to $1,000,000. The Buyer pays it after 1 year if Sample Co. meets its targets.
- Seller note: none.
- Rollover equity: none.
- Retention pay: none.

## Price adjustments

- Working capital peg: $600,000.
- Deferred revenue: the Buyer treats the balance as debt and deducts it from the price at close.
- Debt: Sample Co. has no debt to pay off at close.
- Cash: the Seller leaves no cash in the company at close.

## Other terms

- Target closing date: March 31, 2027.
- The Seller pays the advisor fee and the legal and accounting costs. They are not part of this letter.
"""


def bs_text() -> str:
    """13 monthly balance sheets, 2025-12 to 2026-12. The last month has working capital of 500,000
    and deferred revenue of 200,000. Every month balances. Liabilities are positive."""
    lines = ["period,account,account_type,subtype,balance"]
    for i, period in enumerate(BS_PERIODS):
        cash, ar, inventory, wip = 104000 + 3000 * i, 400000 + 10000 * i, 40000, 20000
        equipment, depreciation = 100000, -(28000 + 1000 * i)
        deferred, ap, accrued = 152000 + 4000 * i, 38000 + 1000 * i, 24000 + 500 * i
        stock = 10000
        assets = cash + ar + inventory + wip + equipment + depreciation
        retained = assets - deferred - ap - accrued - stock
        rows = (
            ("Cash", "asset", "cash", cash), ("Accounts Receivable", "asset", "ar", ar),
            ("Inventory", "asset", "inventory", inventory), ("Work in Progress", "asset", "wip", wip),
            ("Equipment", "asset", "other_asset", equipment),
            ("Accumulated Depreciation", "asset", "other_asset", depreciation),
            ("Deferred Revenue", "liability", "deferred_revenue", deferred),
            ("Accounts Payable", "liability", "ap", ap),
            ("Accrued Expenses", "liability", "accrued", accrued),
            ("Common Stock", "equity", "equity", stock),
            ("Retained Earnings", "equity", "equity", retained),
        )
        lines.extend(f"{period},{name},{kind},{subtype},{amount}" for name, kind, subtype, amount in rows)
    return "\n".join(lines) + "\n"


def pl_text() -> str:
    """12 monthly profit and loss statements, 2026-01 to 2026-12. Revenue is 4,000,000 and EBITDA is
    1,000,000 for the year."""
    revenue = [300000 + 6000 * i for i in range(12)]
    revenue[-1] += TTM_REVENUE - sum(revenue)
    cogs = [amount // 5 for amount in revenue]
    other = [33000] * 11
    other.append(400000 - sum(other))
    payroll = 150000
    assert sum(revenue) - sum(cogs) - payroll * 12 - sum(other) == TTM_EBITDA
    lines = ["period,account,account_type,amount,basis"]
    for i, period in enumerate(PL_PERIODS):
        rows = (("Subscription Revenue", "revenue", revenue[i]), ("Hosting", "cogs", cogs[i]),
                ("Payroll", "opex", payroll), ("Rent and Other", "opex", other[i]),
                ("Depreciation", "depreciation", 1000))
        lines.extend(f"{period},{name},{kind},{amount},accrual" for name, kind, amount in rows)
    return "\n".join(lines) + "\n"


def _get(state: dict, key: str):
    """The value at a dotted key, such as facts.qsbs.original_issuance or offers.0.price."""
    node = state
    for part in key.split("."):
        node = node[int(part)] if isinstance(node, list) else node[part]
    return node


def sample_state() -> dict:
    """The progress state: every fact, offer part, and number approved, every stage gate passed."""
    state = {**progress.new_state(), "stage": 7, "start_shown": True, "results_shown": True,
             "facts": FACTS, "offers": [OFFER], "business": BUSINESS, "files": FILES}
    state = {key: (dict(value) if isinstance(value, dict) else list(value) if isinstance(value, list) else value)
             for key, value in state.items()}
    keys = list(dict.fromkeys(progress.approval_keys(state)
                              + [f"business.{key}" for key in progress.BUSINESS_KEYS]))
    for key in keys:
        state = progress.approve(state, key, _get(state, key))
    return state


def _write_text(path: Path, text: str) -> Path:
    path.write_bytes(text.encode("utf-8"))
    return path


def main(out_dir=DEFAULT_OUT) -> list[Path]:
    """Write the four input files and the workbook to out_dir. Return the five paths."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    state = sample_state()
    written = [
        _write_text(out / "bs.csv", bs_text()),
        _write_text(out / "pl.csv", pl_text()),
        _write_text(out / "offer.md", OFFER_LETTER),
        deal.save_state(state, out / "progress.json"),
    ]
    rules = tax.load_rules(DATA_DIR / "tax_rules.json")
    written.append(build_workbook.build(state, rules, out / WORKBOOK_NAME))
    return written


if __name__ == "__main__":
    for path in main(Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT):
        print(path)
