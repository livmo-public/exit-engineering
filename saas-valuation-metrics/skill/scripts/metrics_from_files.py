"""Calculate valuation input values from founder exports: MRR by customer, P&L, customer list.

Standard library and openpyxl only. The functions never change an input file.
Each Metric carries the formula text with numbers filled in. The skill shows that text to the founder.
Values are raw and unsnapped; valuate.prepare snaps them for the website.
"""
import argparse
import csv
import json
import math
import re
import statistics
import sys
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Literal

PRESETS_PATH = Path(__file__).resolve().parent.parent / "data" / "export_presets.json"
PNL_CATEGORIES = ("revenue_recurring", "revenue_other", "cogs", "sm", "rd", "ga", "other")
LUMP_MULTIPLE = 8
LUMP_MAX_MONTHS = 2
LUMP_MIN_SPAN = 6


class FileShapeError(ValueError):
    """A file does not have the shape this script needs."""


@dataclass(frozen=True)
class Metric:
    key: str
    value: float | None
    formula: str
    inputs: dict = field(default_factory=dict)
    reason: str | None = None


# --- small helpers ---

def customer_key(name: str) -> str:
    """Strip, case fold, and collapse internal whitespace."""
    return " ".join(str(name).split()).casefold()


def _idx(month: str) -> int:
    return int(month[:4]) * 12 + int(month[5:7]) - 1


def _month(index: int) -> str:
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


def _n(value: float, digits: int = 0) -> str:
    return f"{value:,.{digits}f}"


def _none(key: str, formula: str, reason: str, inputs: dict | None = None) -> Metric:
    return Metric(key, None, formula, inputs or {}, reason)


def _needs(key: str, formula: str, need: int, have: int) -> Metric:
    return _none(key, formula, f"needs {need} months, file has {have}")


_NUMBER_RE = re.compile(r"^(\d+\.?\d*|\.\d+)$")


def _amount(text) -> float:
    """Parse an exported amount: $, commas, (x) negatives. Blank is 0.0."""
    s = str(text).replace(" ", " ").replace("−", "-").strip()
    if s in ("", "-", "--"):
        return 0.0
    negative = s.startswith("(") and s.endswith(")")
    if negative:
        s = s[1:-1]
    s = s.replace("$", "").replace(",", "").replace(" ", "")
    if s.startswith("-"):
        negative, s = True, s[1:]
    if not _NUMBER_RE.match(s):
        raise FileShapeError(f"not a number: '{text}'")
    return -float(s) if negative else float(s)


_MONTH_NAMES = {n[:3]: i for i, n in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august",
     "september", "october", "november", "december"], start=1)}
_ISO = re.compile(r"^(\d{4})-(\d{1,2})(?:-\d{1,2})?(?:[T ].*)?$")
_SLASH2 = re.compile(r"^(\d{1,2})/(\d{4})$")
_SLASH3 = re.compile(r"^(\d{1,2})/\d{1,2}/(\d{4})$")
_NAMED = re.compile(r"^([A-Za-z]{3,9})\.?[ \-]+(?:\d{1,2},?[ \-]+)?(\d{4})$")


def _parse_month(text) -> str | None:
    """Return YYYY-MM for a month or date text, or None when the text is not a month."""
    s = str(text).strip()
    for regex, order in ((_ISO, "ym"), (_SLASH2, "my"), (_SLASH3, "my"), (_NAMED, "ny")):
        found = regex.match(s)
        if not found:
            continue
        first, second = found.group(1), found.group(2)
        if order == "ym":
            year, month = int(first), int(second)
        elif order == "my":
            year, month = int(second), int(first)
        else:
            month, year = _MONTH_NAMES.get(first.lower()[:3], 0), int(second)
        if 1 <= month <= 12:
            return f"{year:04d}-{month:02d}"
    return None


def _need_month(text, where: str) -> str:
    month = _parse_month(text)
    if month is None:
        raise FileShapeError(f"{where}: '{text}' is not a month. Use YYYY-MM.")
    return month


# --- reading ---

def _read_grid(path: Path) -> list[list[str]]:
    path = Path(path)
    if path.suffix.lower() in (".xlsx", ".xlsm"):
        import openpyxl
        book = openpyxl.load_workbook(path, read_only=True, data_only=True)
        try:
            sheet = book.worksheets[0]
            grid = [[_cell(c) for c in row] for row in sheet.iter_rows(values_only=True)]
        finally:
            book.close()
        return grid
    with open(path, encoding="utf-8-sig", newline="") as handle:
        return [list(row) for row in csv.reader(handle)]


def _cell(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def _load_presets() -> dict:
    return json.loads(PRESETS_PATH.read_text(encoding="utf-8"))


def _find_columns(header: list[str], wanted: dict, optional: tuple = ()) -> dict[str, int]:
    lookup = {h.strip().casefold(): i for i, h in enumerate(header)}
    found, missing = {}, []
    for canonical, name in wanted.items():
        position = lookup.get(str(name).strip().casefold())
        if position is None:
            if canonical not in optional:
                missing.append(f"{canonical} (header '{name}')")
        else:
            found[canonical] = position
    if missing:
        raise FileShapeError(
            f"missing column(s): {', '.join(missing)}. The file headers are: "
            f"{', '.join(h for h in header if h.strip())}")
    return found


def _cells(row: list[str], positions: dict[str, int]) -> dict[str, str]:
    return {k: (row[i].strip() if i < len(row) else "") for k, i in positions.items()}


def load_table(path: Path, preset: str, kind: Literal["mrr", "pnl", "customers"],
               columns: dict | None = None, category_map: dict | None = None) -> list[dict]:
    """Read a CSV or XLSX export and return rows with canonical columns.

    columns overrides the header names of a long layout. category_map maps a lowercase
    account name to a P&L category for pivot P&L exports.
    """
    presets = _load_presets()
    if preset not in presets or preset.startswith("_"):
        raise FileShapeError(f"unknown preset '{preset}'. Use one of: "
                             f"{', '.join(k for k in presets if not k.startswith('_'))}")
    if kind not in presets[preset]:
        raise FileShapeError(f"preset '{preset}' has no '{kind}' export. It has: "
                             f"{', '.join(presets[preset])}")
    spec = presets[preset][kind]
    grid = [r for r in _read_grid(path) if any(c.strip() for c in r)]
    if not grid:
        raise FileShapeError("the file is empty")
    layout = spec["layout"]
    if layout == "long":
        return _long_rows(grid, kind, {**spec["columns"], **(columns or {})})
    if layout == "pivot":
        return _pivot_rows(grid, kind, category_map or {})
    if layout == "subs":
        return _subs_rows(grid, {**spec["columns"], **(columns or {})})
    raise FileShapeError(f"unknown layout '{layout}' in preset '{preset}'")


def _long_rows(grid: list[list[str]], kind: str, wanted: dict) -> list[dict]:
    positions = _find_columns(grid[0], wanted)
    rows = []
    for number, raw in enumerate(grid[1:], start=2):
        c = _cells(raw, positions)
        if not c["customer" if kind != "pnl" else "period"]:
            continue
        where = f"row {number}"
        if kind == "mrr":
            rows.append({"customer": c["customer"], "month": _need_month(c["month"], where),
                         "mrr": _amount(c["mrr"])})
        elif kind == "pnl":
            if c["category"] not in PNL_CATEGORIES:
                raise FileShapeError(f"{where}: category '{c['category']}' is not one of "
                                     f"{', '.join(PNL_CATEGORIES)}")
            rows.append({"period": _need_month(c["period"], where), "category": c["category"],
                         "amount": _amount(c["amount"])})
        else:
            rows.append({"customer": c["customer"], "term_months": _amount(c["term_months"])})
    return rows


_RECURRING = re.compile(r"subscri|saas|recurring|licen[sc]e|hosting|maintenance|support|mrr|software", re.I)
_SM = re.compile(r"market|advertis|sales|commission|promotion|\bseo\b|\bppc\b", re.I)
_RD = re.compile(r"research|development|r&d|engineering|product", re.I)
_EXCLUDED = re.compile(r"depreciation|amorti[sz]ation|\binterest\b|income tax", re.I)
_SUBTOTAL = ("total", "gross profit", "net ", "operating profit", "accrual basis", "cash basis")


def _pivot_rows(grid: list[list[str]], kind: str, category_map: dict) -> list[dict]:
    header_at, month_cols = None, {}
    for number, row in enumerate(grid):
        found = {i: _parse_month(c) for i, c in enumerate(row) if i > 0 and _parse_month(c)}
        if len(found) >= 2:
            header_at, month_cols = number, found
            break
    if header_at is None:
        raise FileShapeError("no month column headers found. Export the report with columns by month.")
    rows, section = [], ""
    for raw in grid[header_at + 1:]:
        name = raw[0].strip() if raw else ""
        low = name.casefold()
        if not name or low.startswith(_SUBTOTAL):
            continue
        values = {i: raw[i].strip() if i < len(raw) else "" for i in month_cols}
        if not any(values.values()):
            section = low
            continue
        if kind == "mrr":
            for i, text in values.items():
                if text and _amount(text):
                    rows.append({"customer": name, "month": month_cols[i], "mrr": _amount(text)})
            continue
        category, sign = _pnl_category(name, section, category_map)
        if category is None:
            continue
        for i, text in values.items():
            if text:
                rows.append({"period": month_cols[i], "category": category, "amount": sign * _amount(text)})
    return _merge_pnl(rows) if kind == "pnl" else rows


def _pnl_category(name: str, section: str, category_map: dict) -> tuple[str | None, int]:
    low = name.casefold()
    if low in category_map:
        if category_map[low] not in PNL_CATEGORIES:
            raise FileShapeError(f"category map: '{category_map[low]}' is not one of {', '.join(PNL_CATEGORIES)}")
        return category_map[low], 1
    if not section:
        raise FileShapeError(f"P&L row '{name}' sits before any section heading such as Income or Expenses")
    if "other" in section:
        return (None, 1) if _EXCLUDED.search(name) else ("other", -1 if "income" in section else 1)
    if "cost of" in section:
        return "cogs", 1
    if "income" in section or "revenue" in section or "sales" in section:
        return ("revenue_recurring" if _RECURRING.search(name) else "revenue_other"), 1
    if _EXCLUDED.search(name):
        return None, 1
    if _SM.search(name):
        return "sm", 1
    if _RD.search(name):
        return "rd", 1
    return "ga", 1


def _merge_pnl(rows: list[dict]) -> list[dict]:
    merged: dict[tuple, float] = {}
    for r in rows:
        key = (r["period"], r["category"])
        merged[key] = merged.get(key, 0.0) + r["amount"]
    return [{"period": p, "category": c, "amount": a} for (p, c), a in merged.items()]


def _subs_rows(grid: list[list[str]], wanted: dict) -> list[dict]:
    positions = _find_columns(grid[0], wanted, optional=("end_date", "plan", "currency"))
    subs, last = [], 0
    for number, raw in enumerate(grid[1:], start=2):
        c = _cells(raw, positions)
        if not c["customer"]:
            continue
        interval = c["interval"].casefold()
        if interval not in ("month", "year"):
            raise FileShapeError(f"row {number}: interval '{c['interval']}' is not month or year")
        start = _idx(_need_month(c["start_date"], f"row {number}"))
        end = _idx(_need_month(c["end_date"], f"row {number}")) if c.get("end_date") else None
        last = max(last, start, end or 0)
        subs.append((c["customer"], start, end, _amount(c["amount"]) / (12 if interval == "year" else 1)))
    totals: dict[tuple, float] = {}
    for customer, start, end, monthly in subs:
        for i in range(start, (end if end is not None else last + 1)):
            totals[(customer, i)] = totals.get((customer, i), 0.0) + monthly
    return [{"customer": c, "month": _month(i), "mrr": v}
            for (c, i), v in sorted(totals.items(), key=lambda kv: (kv[0][1], kv[0][0]))]


# --- MRR metrics ---

def _build_series(rows: list[dict]):
    if not rows:
        raise FileShapeError("the MRR file has no rows")
    series: dict[str, dict[int, float]] = {}
    for r in rows:
        if r["mrr"] > 0:
            bucket = series.setdefault(customer_key(r["customer"]), {})
            i = _idx(r["month"])
            bucket[i] = bucket.get(i, 0.0) + r["mrr"]
    indexes = [_idx(r["month"]) for r in rows]
    return series, min(indexes), max(indexes)


def _check_not_billing_lumps(series: dict, first: int, last: int) -> None:
    """Refuse a file where most customers have 1 or 2 large amounts, which is a billing file."""
    if last - first + 1 < LUMP_MIN_SPAN or not series:
        return
    sparse = {k for k, s in series.items() if len(s) <= LUMP_MAX_MONTHS}
    dense = [v for k, s in series.items() if k not in sparse for v in s.values()]
    reference = statistics.median(dense) if dense else None
    lumps = [k for k in sparse if reference is None or max(series[k].values()) >= LUMP_MULTIPLE * reference]
    if len(lumps) * 2 > len(series):
        raise FileShapeError(
            f"{len(lumps)} of {len(series)} customers have a non-zero amount in at most "
            f"{LUMP_MAX_MONTHS} months. This looks like a billing or invoice file, not MRR. "
            "Export MRR by customer by month: the monthly recurring amount for every active month.")


def compute_from_mrr(rows: list[dict], as_of: str | None = None) -> list[Metric]:
    """Calculate the MRR metrics as of a month.

    A month inside the file range with no rows at all raises FileShapeError, because it would
    count as 100% churn. One customer missing one month stays as it is: that customer counts
    as churned in the gap month and as new when it returns.
    """
    series, first, last = _build_series(rows)
    present = {_idx(r["month"]) for r in rows}
    holes = [_month(i) for i in range(first, last + 1) if i not in present]
    if holes:
        raise FileShapeError(
            f"the file has no rows for {', '.join(holes)}. Export MRR again with every month "
            f"from {_month(first)} to {_month(last)}.")
    _check_not_billing_lumps(series, first, last)
    cur = _idx(as_of) if as_of else last
    if not first <= cur <= last:
        raise FileShapeError(f"as_of {as_of} is outside the file range {_month(first)} to {_month(last)}")
    span = cur - first + 1
    ago, ago3 = cur - 12, cur - 36
    M = _month(cur)

    def at(k, i):
        return series[k].get(i, 0.0)

    def total(i):
        return sum(s.get(i, 0.0) for s in series.values())

    def active(i):
        return {k for k, s in series.items() if s.get(i, 0.0) > 0}

    out = []
    mrr_now = total(cur)
    out.append(Metric("arr", mrr_now * 12, f"sum of MRR in {M} x 12 = {_n(mrr_now)} x 12 = {_n(mrr_now * 12)}",
                      {"as_of": M, "mrr": mrr_now, "active_customers": len(active(cur))}))

    f_growth = "(ARR at M / ARR at M-12 - 1) x 100"
    f_cagr = "((ARR at M / ARR at M-36) ^ (1/3) - 1) x 100"
    f_grr = "sum over customers active at M-12 of min(MRR at M, MRR at M-12) / MRR total at M-12 x 100"
    f_nrr = "sum over customers active at M-12 of MRR at M / MRR total at M-12 x 100"
    f_churn = ("mean over the 12 months ending at M of (customers active in the prior month and absent "
               "this month) / (customers active in the prior month) x 100")
    f_exp = ("sum of positive MRR increases from customers active at M-12 / (that sum + MRR at M of "
             "customers new since M-12) x 100")
    if span < 13:
        out += [_needs(k, f, 13, span) for k, f in (
            ("growthRate", f_growth), ("grr", f_grr), ("nrr", f_nrr),
            ("logoChurn", f_churn), ("expansionArrPercent", f_exp))]
    else:
        out += _year_metrics(cur, ago, M, total, at, active, f_growth, f_grr, f_nrr, f_churn, f_exp)
    out.append(_cagr(series, cur, span, total, f_cagr))
    out.append(_concentration(series, cur, span))
    order = ["arr", "growthRate", "cagr3y", "grr", "nrr", "logoChurn", "expansionArrPercent",
             "customerConcentration"]
    return sorted(out, key=lambda x: order.index(x.key))


def _cagr(series, cur, span, total, formula) -> Metric:
    if span < 37:
        return _needs("cagr3y", formula, 37, span)
    base, now = total(cur - 36), total(cur)
    if base <= 0:
        return _none("cagr3y", formula, f"no MRR at {_month(cur - 36)}")
    value = ((now / base) ** (1 / 3) - 1) * 100
    return Metric("cagr3y", value, f"(({_n(now * 12)} / {_n(base * 12)}) ^ (1/3) - 1) x 100 = {value:.2f}%",
                  {"arr_now": now * 12, "arr_36_months_ago": base * 12})


def _year_metrics(cur, ago, M, total, at, active, f_growth, f_grr, f_nrr, f_churn, f_exp) -> list[Metric]:
    A = _month(ago)
    base_set, base_total, now_total = active(ago), total(ago), total(cur)
    out = []
    if base_total <= 0:
        reason = f"no MRR at {A}"
        return [_none(k, f, reason) for k, f in (("growthRate", f_growth), ("grr", f_grr),
                ("nrr", f_nrr), ("logoChurn", f_churn), ("expansionArrPercent", f_exp))]
    growth = (now_total / base_total - 1) * 100
    out.append(Metric("growthRate", growth,
                      f"({_n(now_total * 12)} / {_n(base_total * 12)} - 1) x 100 = {growth:.2f}%",
                      {"arr_now": now_total * 12, "arr_12_months_ago": base_total * 12}))
    kept = sum(min(at(k, cur), at(k, ago)) for k in base_set)
    grr = kept / base_total * 100
    out.append(Metric("grr", grr, f"{_n(kept)} / {_n(base_total)} x 100 = {grr:.2f}% "
                      f"(customers active at {A}, MRR kept at {M} with no expansion)",
                      {"mrr_kept": kept, "mrr_start": base_total, "customers_start": len(base_set)}))
    held = sum(at(k, cur) for k in base_set)
    nrr = held / base_total * 100
    out.append(Metric("nrr", nrr, f"{_n(held)} / {_n(base_total)} x 100 = {nrr:.2f}%",
                      {"mrr_now_of_start_customers": held, "mrr_start": base_total}))
    rates = []
    for i in range(cur - 11, cur + 1):
        prior = active(i - 1)
        if prior:
            rates.append(len(prior - active(i)) / len(prior) * 100)
    if rates:
        churn = sum(rates) / len(rates)
        out.append(Metric("logoChurn", churn,
                          f"mean of {len(rates)} monthly rates = {churn:.3f}% (monthly logo churn, 12 months to {M})",
                          {"monthly_rates": rates}))
    else:
        out.append(_none("logoChurn", f_churn, "no customers active in the 12 months before as_of"))
    expansion = sum(max(0.0, at(k, cur) - at(k, ago)) for k in base_set)
    new_set = active(cur) - base_set
    new_mrr = sum(at(k, cur) for k in new_set)
    exp_inputs = {"expansion_mrr": expansion, "new_customer_mrr": new_mrr, "new_customers": len(new_set),
                  "new_customer_arr": new_mrr * 12}
    if expansion + new_mrr <= 0:
        out.append(_none("expansionArrPercent", f_exp, "no expansion and no new customer MRR", exp_inputs))
    else:
        share = expansion / (expansion + new_mrr) * 100
        out.append(Metric("expansionArrPercent", share,
                          f"{_n(expansion)} / ({_n(expansion)} + {_n(new_mrr)}) x 100 = {share:.2f}%", exp_inputs))
    return out


def _concentration(series, cur, span) -> Metric:
    formula = ("the largest customer's share of the last 12 months of MRR; option 1 over 30%, "
               "2 from 20% to 30%, 3 from 10% to 20%, 4 under 10%")
    if span < 12:
        return _needs("customerConcentration", formula, 12, span)
    sums = {k: sum(s.get(i, 0.0) for i in range(cur - 11, cur + 1)) for k, s in series.items()}
    whole = sum(sums.values())
    if whole <= 0:
        return _none("customerConcentration", formula, "no MRR in the last 12 months")
    top = max(sums, key=sums.get)
    share = sums[top] / whole * 100
    option = 1 if share > 30 else 2 if share >= 20 else 3 if share >= 10 else 4
    return Metric("customerConcentration", float(option),
                  f"largest customer share {share:.2f}% of 12 months of MRR gives option {option}",
                  {"top_customer": top, "top_share_pct": share})


def compute_contract_coverage(customers_rows: list[dict], mrr_rows: list[dict],
                              as_of: str | None = None) -> Metric:
    formula = "MRR at M of customers with term_months >= 12 / MRR at M x 100"
    series, first, last = _build_series(mrr_rows)
    cur = _idx(as_of) if as_of else last
    terms = {customer_key(r["customer"]): r["term_months"] for r in customers_rows}
    now = {k: s.get(cur, 0.0) for k, s in series.items() if s.get(cur, 0.0) > 0}
    whole = sum(now.values())
    if whole <= 0:
        return _none("contractCoverage", formula, f"no MRR at {_month(cur)}")
    covered = sum(v for k, v in now.items() if terms.get(k, 0) >= 12)
    unmatched = sorted(k for k in now if k not in terms)
    value = covered / whole * 100
    return Metric("contractCoverage", value,
                  f"{_n(covered)} / {_n(whole)} x 100 = {value:.2f}% (customers missing from the list count as "
                  f"not covered: {len(unmatched)})",
                  {"covered_mrr": covered, "mrr": whole, "unmatched_customers": unmatched})


# --- P&L metrics ---

def _validate_addbacks(addbacks: list[dict]) -> list[dict]:
    for item in addbacks:
        if (not str(item.get("label", "")).strip() or not str(item.get("reason", "")).strip()
                or not isinstance(item.get("amount"), (int, float)) or isinstance(item.get("amount"), bool)):
            raise FileShapeError("each add-back needs a label, a numeric amount, and a reason")
    return addbacks


def compute_from_pnl(rows: list[dict], addbacks: list[dict], months: int = 12) -> list[Metric]:
    addbacks = _validate_addbacks(addbacks)
    by_period: dict[int, dict[str, float]] = {}
    for r in rows:
        if r["category"] not in PNL_CATEGORIES:
            raise FileShapeError(f"unknown P&L category '{r['category']}'")
        bucket = by_period.setdefault(_idx(r["period"]), {c: 0.0 for c in PNL_CATEGORIES})
        bucket[r["category"]] += r["amount"]
    keys = ("ttmRevenue", "recurringRevenuePercent", "grossMargin", "ebitdaMarginReported", "ebitdaMargin",
            "salesMarketingPercent", "yearsProfitable")
    texts = _pnl_formulas()
    if len(by_period) < months:
        return [_needs(k, texts[k], months, len(by_period)) for k in keys]
    last = max(by_period)
    window = range(last - months + 1, last + 1)
    gaps = [_month(i) for i in window if i not in by_period]
    if gaps:
        return [_none(k, texts[k], f"missing months: {', '.join(gaps)}") for k in keys]
    sums = _sum_window(by_period, window)
    revenue = sums["revenue_recurring"] + sums["revenue_other"]
    first_month, last_month = _month(window[0]), _month(last)
    if revenue <= 0:
        return [_none(k, texts[k], f"revenue is 0 in {first_month} to {last_month}") for k in keys]
    ebitda = _ebitda(sums)
    added = sum(a["amount"] for a in addbacks)
    pct = lambda x: x / revenue * 100  # noqa: E731
    span = f"{first_month} to {last_month}"
    out = [
        Metric("ttmRevenue", revenue, f"recurring + other revenue, {span} = {_n(revenue)}", sums),
        Metric("recurringRevenuePercent", pct(sums["revenue_recurring"]),
               f"{_n(sums['revenue_recurring'])} / {_n(revenue)} x 100 = {pct(sums['revenue_recurring']):.2f}%"),
        Metric("grossMargin", pct(revenue - sums["cogs"]),
               f"({_n(revenue)} - {_n(sums['cogs'])}) / {_n(revenue)} x 100 = {pct(revenue - sums['cogs']):.2f}%"),
        Metric("ebitdaMarginReported", pct(ebitda),
               f"EBITDA {_n(ebitda)} / {_n(revenue)} x 100 = {pct(ebitda):.2f}% "
               "(revenue - cogs - sm - rd - ga - other)", {"ebitda": ebitda}),
        Metric("ebitdaMargin", pct(ebitda + added),
               f"(EBITDA {_n(ebitda)} + add-backs {_n(added)}) / {_n(revenue)} x 100 = {pct(ebitda + added):.2f}%. "
               "Add-backs: " + ("; ".join(f"{a['label']} {_n(a['amount'])} ({a['reason']})" for a in addbacks)
                                or "none"),
               {"ebitda": ebitda, "addbacks": addbacks, "addbacks_total": added}),
        Metric("salesMarketingPercent", pct(sums["sm"]),
               f"{_n(sums['sm'])} / {_n(revenue)} x 100 = {pct(sums['sm']):.2f}%", {"sm": sums["sm"], "revenue": revenue}),
        _years_profitable(by_period, last, texts["yearsProfitable"]),
    ]
    return out


def _pnl_formulas() -> dict[str, str]:
    return {
        "ttmRevenue": "recurring + other revenue over the last 12 months",
        "recurringRevenuePercent": "revenue_recurring / (revenue_recurring + revenue_other) x 100",
        "grossMargin": "(revenue - cogs) / revenue x 100",
        "ebitdaMarginReported": "(revenue - cogs - sm - rd - ga - other) / revenue x 100",
        "ebitdaMargin": "(EBITDA + add-backs) / revenue x 100",
        "salesMarketingPercent": "sm / revenue x 100",
        "yearsProfitable": ("count of consecutive 12-month periods with reported EBITDA above 0, "
                            "counted back from the latest 12 months"),
    }


def _sum_window(by_period: dict, window) -> dict[str, float]:
    return {c: sum(by_period[i][c] for i in window) for c in PNL_CATEGORIES}


def _ebitda(sums: dict) -> float:
    return (sums["revenue_recurring"] + sums["revenue_other"] - sums["cogs"] - sums["sm"]
            - sums["rd"] - sums["ga"] - sums["other"])


def _years_profitable(by_period: dict, last: int, formula: str) -> Metric:
    years, block = 0, 0
    while True:
        window = range(last - 12 * block - 11, last - 12 * block + 1)
        if any(i not in by_period for i in window):
            break
        if _ebitda(_sum_window(by_period, window)) <= 0:
            return Metric("yearsProfitable", float(years), f"{formula} = {years}",
                          {"blocks_checked": block + 1, "at_least": False})
        years, block = years + 1, block + 1
    if block == 0:
        return _needs("yearsProfitable", formula, 12, len(by_period))
    # The P&L ended before a year with a loss, so the true count can be higher.
    return Metric("yearsProfitable", float(years),
                  f"{formula} = at least {years}. The P&L has {len(by_period)} months and ends before a year "
                  "with a loss. Ask for the annual P&L to count the earlier years.",
                  {"blocks_checked": block, "at_least": True})


# --- unit economics and headcount ---

UNIT_FORMULAS = {
    "newCacRatio": "sm_spend_12m / new_customer_arr_12m",
    "ltvCacRatio": "(arpa x gm% / churn%) / (sm_spend_12m / new_customers_12m)",
    "cacPaybackPeriod": "(sm_spend_12m / new_customers_12m) / (arpa x gm%), in months",
}
# The upstream records each unit-economics metric needs, in the order the reason names them.
UNIT_NEEDS = {
    "newCacRatio": ("salesMarketingPercent", "expansionArrPercent"),
    "cacPaybackPeriod": ("salesMarketingPercent", "expansionArrPercent", "arr", "grossMargin"),
    "ltvCacRatio": ("salesMarketingPercent", "expansionArrPercent", "arr", "grossMargin", "logoChurn"),
}


def compute_unit_economics(sm_spend_12m: float, new_customers_12m: float, new_customer_arr_12m: float,
                           arpa_monthly: float, gross_margin_pct: float,
                           logo_churn_monthly_pct: float) -> list[Metric]:
    f_new, f_ltv, f_pay = (UNIT_FORMULAS[k] for k in ("newCacRatio", "ltvCacRatio", "cacPaybackPeriod"))
    if new_customer_arr_12m > 0:
        ratio = sm_spend_12m / new_customer_arr_12m
        new_cac = Metric("newCacRatio", ratio, f"{_n(sm_spend_12m)} / {_n(new_customer_arr_12m)} = {ratio:.3f}")
    else:
        new_cac = _none("newCacRatio", f_new, "no new customer ARR in the last 12 months")
    if new_customers_12m <= 0:
        reason = "no new customers in the last 12 months"
        return [new_cac, _none("ltvCacRatio", f_ltv, reason), _none("cacPaybackPeriod", f_pay, reason)]
    cac = sm_spend_12m / new_customers_12m
    monthly_gp = arpa_monthly * gross_margin_pct / 100
    if monthly_gp > 0:
        months = cac / monthly_gp
        payback = Metric("cacPaybackPeriod", months,
                         f"CAC {_n(cac)} / (ARPA {_n(arpa_monthly)} x GM {gross_margin_pct:.1f}%) = {months:.2f} months")
    else:
        payback = _none("cacPaybackPeriod", f_pay, "monthly gross profit per account is 0 or less")
    if logo_churn_monthly_pct <= 0 or cac <= 0 or monthly_gp <= 0:
        ltv_metric = _none("ltvCacRatio", f_ltv, "needs monthly logo churn, CAC, and gross profit above 0")
    else:
        ltv = monthly_gp / (logo_churn_monthly_pct / 100)
        ltv_metric = Metric("ltvCacRatio", ltv / cac,
                            f"LTV {_n(ltv)} / CAC {_n(cac)} = {ltv / cac:.2f} "
                            f"(LTV = ARPA {_n(arpa_monthly)} x GM {gross_margin_pct:.1f}% / churn {logo_churn_monthly_pct:.3f}%)")
    return [new_cac, ltv_metric, payback]


def compute_arr_per_employee(arr: float, fte: float) -> Metric:
    formula = "arr / fte"
    if fte is None or fte <= 0:
        return _none("arrPerEmployee", formula, "FTE count must be above 0")
    return Metric("arrPerEmployee", arr / fte, f"{_n(arr)} / {fte:g} = {_n(arr / fte)}", {"arr": arr, "fte": fte})


# --- command line ---

def _upstream_gap(key: str, records: dict[str, Metric], file_label: str) -> str | None:
    """None when the upstream record has what unit economics needs; otherwise the reason it does not."""
    record = records.get(key)
    if record is None:
        return f"{key} from the {file_label}, and no {file_label} was given"
    usable = {
        "salesMarketingPercent": "sm" in record.inputs,
        "expansionArrPercent": "new_customers" in record.inputs,
        "arr": record.inputs.get("active_customers", 0) > 0,
    }.get(key, record.value is not None)
    if usable:
        return None
    return f"{key}, which has no value ({record.reason or 'no active customers'})"


def _derive_unit_economics(mrr: dict[str, Metric], pnl: dict[str, Metric]) -> list[Metric]:
    """New CAC ratio, LTV to CAC, and CAC payback from the MRR and P&L records.

    Each metric is always returned. A metric whose upstream input is missing has value None and a reason that
    names the missing input.
    """
    labels = {"salesMarketingPercent": "P&L file", "grossMargin": "P&L file"}
    gaps = {}
    for key in ("salesMarketingPercent", "expansionArrPercent", "arr", "grossMargin", "logoChurn"):
        source = pnl if labels.get(key) else mrr
        gaps[key] = _upstream_gap(key, source, labels.get(key, "MRR file"))
    computed = {}
    if not any(gaps[k] for k in UNIT_NEEDS["newCacRatio"]):
        exp, sm = mrr["expansionArrPercent"].inputs, pnl["salesMarketingPercent"].inputs
        arpa = gm = churn = 0.0
        if not any(gaps[k] for k in UNIT_NEEDS["cacPaybackPeriod"]):
            arpa = mrr["arr"].inputs["mrr"] / mrr["arr"].inputs["active_customers"]
            gm = pnl["grossMargin"].value
        if not gaps["logoChurn"]:
            churn = mrr["logoChurn"].value
        computed = {m.key: m for m in compute_unit_economics(sm["sm"], exp["new_customers"], exp["new_customer_arr"],
                                                             arpa, gm, churn)}
    out = []
    for key in ("newCacRatio", "ltvCacRatio", "cacPaybackPeriod"):
        missing = [gaps[k] for k in UNIT_NEEDS[key] if gaps[k]]
        out.append(_none(key, UNIT_FORMULAS[key], "needs " + "; ".join(missing)) if missing else computed[key])
    return out


def _read_json(path: str | None, default):
    return json.loads(Path(path).read_text(encoding="utf-8")) if path else default


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Calculate valuation input values from founder exports.")
    p.add_argument("--mrr")
    p.add_argument("--pnl")
    p.add_argument("--customers")
    p.add_argument("--preset", default="generic", help="the system of every file, unless a per-file preset is given")
    p.add_argument("--mrr-preset", help="the preset of the MRR file; default is --preset")
    p.add_argument("--pnl-preset", help="the preset of the P&L file; default is --preset")
    p.add_argument("--customers-preset",
                   help="the preset of the customer list; default is --preset, or generic when it has no customer list")
    p.add_argument("--addbacks")
    p.add_argument("--columns", help="JSON file that maps canonical columns to header names; it applies to the "
                   "MRR file and the customer list")
    p.add_argument("--category-map", help="JSON file that maps a lowercase P&L account name to a category")
    p.add_argument("--as-of")
    p.add_argument("--fte", type=float)
    p.add_argument("--out", required=True)
    args = p.parse_args(argv)
    try:
        columns = _read_json(args.columns, None)
        cat_map = _read_json(args.category_map, None)
        addbacks = _read_json(args.addbacks, [])
        metrics: list[Metric] = []
        mrr_by, pnl_by, mrr_rows = {}, {}, None
        if args.mrr:
            mrr_rows = load_table(Path(args.mrr), args.mrr_preset or args.preset, "mrr", columns=columns)
            metrics += compute_from_mrr(mrr_rows, args.as_of)
            mrr_by = {m.key: m for m in metrics}
        if args.pnl:
            pnl_rows = load_table(Path(args.pnl), args.pnl_preset or args.preset, "pnl", category_map=cat_map)
            pnl_metrics = compute_from_pnl(pnl_rows, addbacks)
            pnl_by = {m.key: m for m in pnl_metrics}
            metrics += pnl_metrics
        if args.customers:
            if not args.mrr:
                raise FileShapeError("--customers needs --mrr")
            preset = args.customers_preset or (
                args.preset if "customers" in _load_presets().get(args.preset, {}) else "generic")
            metrics.append(compute_contract_coverage(
                load_table(Path(args.customers), preset, "customers", columns=columns), mrr_rows, args.as_of))
        if mrr_by or pnl_by:
            metrics += _derive_unit_economics(mrr_by, pnl_by)
        if args.fte is not None and "arr" in mrr_by and mrr_by["arr"].value is not None:
            metrics.append(compute_arr_per_employee(mrr_by["arr"].value, args.fte))
    except (FileShapeError, OSError, json.JSONDecodeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    payload = {"metrics": [{"key": m.key, "value": m.value, "formula": m.formula, "inputs": m.inputs,
                            "reason": m.reason} for m in metrics]}
    Path(args.out).write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for m in metrics:
        shown = "none (" + str(m.reason) + ")" if m.value is None else f"{m.value:.4g}"
        print(f"{m.key}: {shown}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
