"""Generate the synthetic company "Sample SaaS Co." for the SaaS valuation metrics skill.

Usage, from saas-valuation-metrics/:  python tools/make_sample.py examples/sample-saas-co

The company is one plausible SaaS business: about 80 customers on monthly and annual plans, 37 months of
MRR (2023-10 to 2026-10), and 36 months of P&L (2023-11 to 2026-10). A seeded generator writes the CSV
files, so a run gives the same bytes each time. All names are invented.

The run then does what the skill does with a founder: it runs metrics_from_files.py on the files, adds the
founder answers in answers-questions.json, runs valuate.py, and writes the sheet with build_sheet.py.
Every number in the sheet that the files can calculate comes from the files.

Output folder: mrr-by-customer.csv, pnl.csv, customers.csv, addbacks.json, and
sample-saas-valuation-metrics.xlsx. The run reads answers-questions.json and never writes it.
"""
import argparse
import csv
import json
import random
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skill" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import build_sheet  # noqa: E402
import metrics_from_files as mff  # noqa: E402
import valuate  # noqa: E402

COMPANY = "Sample SaaS Co."
SHEET_NAME = "sample-saas-valuation-metrics.xlsx"
MRR_FILE, PNL_FILE, CUSTOMERS_FILE = "mrr-by-customer.csv", "pnl.csv", "customers.csv"
ADDBACKS_FILE, QUESTIONS_FILE = "addbacks.json", "answers-questions.json"
DATA_DIR = ROOT / "skill" / "data"
SEED = 11
FIRST_MONTH = "2023-10"
MRR_MONTHS = 37
SHEET_DATE = date(2026, 11, 14)
CALCULATED_SOURCE = "calculated from a file"

START_CUSTOMERS = 38
NEW_PER_MONTH = (3, 2, 3, 2, 2, 3, 2, 3, 2, 2, 2, 3)  # repeats each year
CHURN_CHANCE = 0.015
EXPAND_CHANCE = 0.020
CONTRACT_CHANCE = 0.005
WHALE = "Customer 000"
WHALE_STEPS = ((0, 12000), (12, 14000), (24, 17000), (30, 24000))  # (month number, MRR)
OTHER_REVENUE = 0.04  # of recurring revenue: onboarding and training
COST_SHARE = {"cogs": 0.215, "sm": 0.345, "rd": 0.285, "ga": 0.158, "other": 0.012}
LEGAL_MONTH, LEGAL_AMOUNT = "2026-03", 30000
VEHICLE_MONTHLY = 1000
ADDBACKS = [
    {"label": "One-time legal settlement", "amount": LEGAL_AMOUNT, "reason": "Single event, closed"},
    {"label": "Owner personal vehicle", "amount": VEHICLE_MONTHLY * 12, "reason": "Personal cost in the books"},
]


def month_names(first: str, count: int) -> list[str]:
    year, month = int(first[:4]), int(first[5:7])
    out = []
    for _ in range(count):
        out.append(f"{year:04d}-{month:02d}")
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return out


def _draw_mrr(rng: random.Random) -> int:
    return round(800 + 5400 * rng.random() ** 2.2)


def _whale_mrr(m: int) -> int:
    return [amount for start, amount in WHALE_STEPS if m >= start][-1]


def simulate_mrr(seed: int = SEED) -> tuple[list[tuple[str, str, int]], dict[str, int]]:
    """Return (customer, month, mrr) rows and the term in months of each customer."""
    rng = random.Random(seed)
    months = month_names(FIRST_MONTH, MRR_MONTHS)
    active: dict[str, int] = {}
    terms: dict[str, int] = {}
    rows: list[tuple[str, str, int]] = []
    counter = 0

    def add_customer(mrr: int) -> None:
        nonlocal counter
        counter += 1
        name = f"Customer {counter:03d}"
        active[name] = mrr
        terms[name] = 12 if rng.random() < 0.62 else (24 if rng.random() < 0.12 else 1)

    for m, month in enumerate(months):
        if m == 0:
            for _ in range(START_CUSTOMERS - 1):
                add_customer(_draw_mrr(rng))
            active[WHALE], terms[WHALE] = _whale_mrr(0), 24
        else:
            for name in sorted(active):
                if name == WHALE:
                    active[name] = _whale_mrr(m)
                    continue
                roll = rng.random()
                if roll < CHURN_CHANCE:
                    del active[name]
                elif roll < CHURN_CHANCE + EXPAND_CHANCE:
                    active[name] = round(active[name] * (1.10 + 0.30 * rng.random()))
                elif roll < CHURN_CHANCE + EXPAND_CHANCE + CONTRACT_CHANCE:
                    active[name] = round(active[name] * (0.70 + 0.15 * rng.random()))
            for _ in range(NEW_PER_MONTH[m % 12]):
                add_customer(_draw_mrr(rng))
        rows.extend((name, month, mrr) for name, mrr in sorted(active.items()))
    return rows, terms


def simulate_pnl(mrr_rows: list[tuple[str, str, int]], seed: int = SEED) -> list[tuple[str, str, int]]:
    """Return (period, category, amount) rows for the last 36 months. Costs follow revenue."""
    rng = random.Random(seed + 1)
    recurring: dict[str, int] = {}
    for _, month, mrr in mrr_rows:
        recurring[month] = recurring.get(month, 0) + mrr
    rows = []
    for month in month_names(FIRST_MONTH, MRR_MONTHS)[1:]:
        base = recurring[month]
        other = round(base * OTHER_REVENUE * (0.8 + 0.4 * rng.random()))
        revenue = base + other
        rows.append((month, "revenue_recurring", base))
        rows.append((month, "revenue_other", other))
        for category, share in COST_SHARE.items():
            amount = round(revenue * share * (0.97 + 0.06 * rng.random()))
            if category == "ga":
                amount += VEHICLE_MONTHLY + (LEGAL_AMOUNT if month == LEGAL_MONTH else 0)
            rows.append((month, category, amount))
    return rows


def write_csv(path: Path, header: list[str], rows) -> None:
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def write_files(folder: Path, seed: int = SEED) -> None:
    """Write the three CSV files and the add-backs file."""
    folder.mkdir(parents=True, exist_ok=True)
    mrr_rows, terms = simulate_mrr(seed)
    write_csv(folder / MRR_FILE, ["customer", "month", "mrr"], mrr_rows)
    write_csv(folder / PNL_FILE, ["period", "category", "amount"], simulate_pnl(mrr_rows, seed))
    write_csv(folder / CUSTOMERS_FILE, ["customer", "term_months"], sorted(terms.items()))
    (folder / ADDBACKS_FILE).write_bytes((json.dumps(ADDBACKS, indent=2) + "\n").encode("utf-8"))


# ---------------------------------------------------------------------------------------------
# The skill steps

FILE_LABELS = {
    "arr": MRR_FILE, "growthRate": MRR_FILE, "cagr3y": MRR_FILE, "grr": MRR_FILE, "nrr": MRR_FILE,
    "logoChurn": MRR_FILE, "expansionArrPercent": MRR_FILE, "customerConcentration": MRR_FILE,
    "contractCoverage": f"{CUSTOMERS_FILE} and {MRR_FILE}",
    "recurringRevenuePercent": PNL_FILE, "grossMargin": PNL_FILE,
    "ebitdaMargin": f"{PNL_FILE} and {ADDBACKS_FILE}", "ebitdaMarginReported": PNL_FILE,
    "salesMarketingPercent": PNL_FILE, "yearsProfitable": PNL_FILE,
    "newCacRatio": f"{MRR_FILE} and {PNL_FILE}", "ltvCacRatio": f"{MRR_FILE} and {PNL_FILE}",
    "cacPaybackPeriod": f"{MRR_FILE} and {PNL_FILE}", "arrPerEmployee": f"{MRR_FILE} and the FTE count",
}
NOT_AN_ANSWER = {"ttmRevenue"}


def read_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def run_scripts(folder: Path, work: Path) -> dict:
    """Run metrics_from_files.py on the sample files. Return the metrics as {key: record}."""
    questions = read_json(folder / QUESTIONS_FILE)
    out = work / "metrics.json"
    code = mff.main(["--mrr", str(folder / MRR_FILE), "--pnl", str(folder / PNL_FILE),
                     "--customers", str(folder / CUSTOMERS_FILE), "--addbacks", str(folder / ADDBACKS_FILE),
                     "--fte", str(questions["fte"]), "--out", str(out)])
    if code != 0:
        raise SystemExit(f"metrics_from_files.py failed with exit code {code}")
    return {m["key"]: m for m in read_json(out)["metrics"]}


def build_answers(folder: Path, metrics: dict) -> tuple[dict, dict]:
    """Merge the file metrics with the founder answers. Return (answers, sources)."""
    questions = read_json(folder / QUESTIONS_FILE)
    answers = {"profile": {"arr": metrics["arr"]["value"], **questions["profile"]},
               "values": dict(questions["values"]), "flags": dict(questions["flags"]),
               "addbacks": read_json(folder / ADDBACKS_FILE)}
    told = {"source": "told", "detail": "founder answer"}
    sources = {key: dict(told) for key in (*questions["values"], *questions["profile"])}
    for key, record in metrics.items():
        if key in NOT_AN_ANSWER or record["value"] is None:
            continue
        target = answers["profile"] if key == "arr" else answers["values"]
        target[key] = record["value"]
        sources[key] = {"source": CALCULATED_SOURCE, "detail": FILE_LABELS[key]}
    return answers, sources


def run_pipeline(folder: Path) -> dict:
    """Run the skill steps on the sample folder. Return answers, sources, metrics, result, and TTM revenue."""
    folder = Path(folder)
    with tempfile.TemporaryDirectory() as tmp:
        metrics = run_scripts(folder, Path(tmp))
    answers, sources = build_answers(folder, metrics)
    result = valuate.evaluate(answers, valuate.load_engine(DATA_DIR))
    return {"answers": answers, "sources": sources, "metrics": metrics, "result": result,
            "ttm": metrics["ttmRevenue"]["value"]}


def build_sample(folder: Path, out: Path | None = None) -> Path:
    """Write the sample sheet from the files in the folder."""
    folder = Path(folder)
    run = run_pipeline(folder)
    out = Path(out) if out else folder / SHEET_NAME
    return build_sheet.build_sheet(run["answers"], run["result"], run["sources"], [], COMPANY, SHEET_DATE,
                                   run["ttm"], out, DATA_DIR)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Make the sample company files and the sample sheet.")
    ap.add_argument("folder", type=Path, help="output folder, for example examples/sample-saas-co")
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--keep-files", action="store_true",
                    help="do not write the CSV files; use the ones in the folder")
    args = ap.parse_args(argv)
    if not args.keep_files:
        write_files(args.folder, args.seed)
    print(build_sample(args.folder))
    return 0


if __name__ == "__main__":
    sys.exit(main())
