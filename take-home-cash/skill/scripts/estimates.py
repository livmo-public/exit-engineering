"""Estimates from balance sheet and profit and loss files, and the rough valuation.

Files use the canonical CSV columns:
  bs: period, account, account_type, subtype, balance
  pl: period, account, account_type, amount, basis
Liabilities are positive balances. Functions never change their inputs.
"""

import csv
import math

from deal import InputError

MONTHS = 12
PAID_IN_WORDS = ("stock", "paid-in", "paid in capital")


def read_rows(path):
    """Read a canonical CSV file. The `balance` and `amount` columns become float."""
    with open(path, newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    out = []
    for number, row in enumerate(rows, start=2):
        new = dict(row)
        for key in ("balance", "amount"):
            if key in new:
                try:
                    new[key] = float(new[key])
                except (TypeError, ValueError):
                    raise InputError(
                        f"Row {number} of {path}: {key} must be a number. Got {row[key]!r}."
                    ) from None
        out.append(new)
    return out


def _sum_subtype(rows, subtype):
    return sum(r["balance"] for r in rows if r["subtype"] == subtype)


def balances(bs_rows, period):
    """Sum the balance sheet for one period. Liabilities are positive."""
    rows = [r for r in bs_rows if r["period"] == period]
    if not rows:
        raise InputError(f"The balance sheet has no rows for period {period}.")
    equity_rows = [r for r in rows if r["subtype"] == "equity"]
    paid_in = sum(
        r["balance"] for r in equity_rows
        if any(word in r["account"].lower() for word in PAID_IN_WORDS)
    )
    accumulated = abs(sum(
        r["balance"] for r in rows
        if r["subtype"] == "other_asset" and "depreciation" in r["account"].lower()
    ))
    return {
        "cash": _sum_subtype(rows, "cash"),
        "ar": _sum_subtype(rows, "ar"),
        "inventory": _sum_subtype(rows, "inventory"),
        "wip": _sum_subtype(rows, "wip"),
        "ap": _sum_subtype(rows, "ap"),
        "accrued": _sum_subtype(rows, "accrued"),
        "deferred_revenue": _sum_subtype(rows, "deferred_revenue"),
        "debt": _sum_subtype(rows, "debt"),
        "accumulated_depreciation": accumulated,
        "paid_in_capital": paid_in,
        "total_equity": sum(r["balance"] for r in equity_rows),
    }


def working_capital(bs_rows, period, dr_treatment):
    """Receivables, inventory, and WIP less payables and accruals (and deferred revenue when asked)."""
    b = balances(bs_rows, period)
    value = b["ar"] + b["inventory"] + b["wip"] - b["ap"] - b["accrued"]
    if dr_treatment == "working_capital":
        value -= b["deferred_revenue"]
    return value


def _last_periods(rows, count, label):
    periods = sorted({r["period"] for r in rows})
    if len(periods) < count:
        raise InputError(f"The {label} has {len(periods)} periods. {count} are required.")
    return periods[-count:]


def average_working_capital(bs_rows, dr_treatment, months=MONTHS):
    """Average working capital over the last `months` periods."""
    periods = _last_periods(bs_rows, months, "balance sheet")
    return sum(working_capital(bs_rows, p, dr_treatment) for p in periods) / months


def ttm(pl_rows):
    """Revenue and EBITDA (revenue less cogs and opex) over the last 12 periods."""
    periods = set(_last_periods(pl_rows, MONTHS, "profit and loss"))
    totals = {"revenue": 0.0, "cogs": 0.0, "opex": 0.0}
    for r in pl_rows:
        if r["period"] in periods and r["account_type"] in totals:
            totals[r["account_type"]] += r["amount"]
    return {
        "revenue": totals["revenue"],
        "ebitda": totals["revenue"] - totals["cogs"] - totals["opex"],
    }


def basis_estimate(bs_rows, period, formation):
    """Paid-in capital for a C corp; total equity for every other formation."""
    b = balances(bs_rows, period)
    return b["paid_in_capital"] if formation == "c_corp" else b["total_equity"]


def rough_valuation(revenue, is_saas, comps):
    """Revenue-multiple range for a SaaS company, or None when no bracket applies."""
    if not is_saas or revenue is None or revenue <= 0:
        return None
    for row in comps["rows"]:
        if row["method"] != "Revenue":
            continue
        if row["min_revenue"] <= revenue < row["max_revenue"]:
            return {
                "low": revenue * row["p25"],
                "mid": revenue * row["median"],
                "high": revenue * row["p75"],
                "bracket": row["bracket"],
                "method": "Revenue",
                "p25": row["p25"],
                "median": row["median"],
                "p75": row["p75"],
                "source": comps["source"],
            }
    return None


def _whole(value):
    return int(math.floor(value + 0.5))


def starting_offer(price, structure):
    """A starting offer from the newsletter structure. The cash part absorbs rounding."""
    holdback = _whole(price * structure["holdback_pct"])
    earnout = _whole(price * structure["earnout_pct"])
    offer = {
        "name": "Starting offer",
        "price": _whole(price),
        "cash_at_close": _whole(price) - holdback - earnout,
        "holdback_amount": holdback,
        "holdback_months": structure["holdback_months"],
        "holdback_likely_pct": 1.0,
        "earnout_max": earnout,
        "earnout_years": structure["earnout_years"],
        "earnout_likely_pct": 0.5,
        "note_amount": 0,
        "note_years": 0,
        "note_rate": 0,
        "note_after_bank": False,
        "rollover_value": 0,
        "retention_amount": 0,
        "retention_years": 0,
        "wc_peg": 0,
        "wc_actual": 0,
        "dr_balance": 0,
        "dr_treatment": "none",
        "debt_payoff": 0,
        "cash_kept": 0,
        "fee_rate": 0,
        "fee_base": "received",
        "legal": 0,
        "accounting": 0,
        "other_costs": 0,
        "ordinary_part": 0,
        "corp_asset_basis": 0,
    }
    return offer
