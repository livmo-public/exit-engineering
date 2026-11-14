"""Generate the Task 3 fixture files. Run: python gen_files.py. Output goes to ./files with LF endings."""
import csv
from pathlib import Path

OUT = Path(__file__).resolve().parent / "files"


def months(first: str, count: int) -> list[str]:
    year, month = int(first[:4]), int(first[5:7])
    result = []
    for _ in range(count):
        result.append(f"{year:04d}-{month:02d}")
        month += 1
        if month == 13:
            year, month = year + 1, 1
    return result


def write(name: str, header: list[str], rows: list[list]) -> None:
    OUT.mkdir(exist_ok=True)
    with open(OUT / name, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def piecewise(steps: list[tuple[str, float]]):
    """steps: (first month, amount) pairs; amount 0 means absent."""
    def at(month: str) -> float:
        value = 0.0
        for start, amount in steps:
            if month >= start:
                value = amount
        return value
    return at


def mrr_37m() -> None:
    all_months = months("2023-10", 37)
    series = {
        "Alpha": piecewise([("2023-10", 1000)]),
        "Bravo": piecewise([("2023-10", 1200), ("2024-10", 2000)]),
        "Delta": piecewise([("2023-10", 500), ("2026-04", 0)]),
        "Echo": piecewise([("2023-10", 1500), ("2026-06", 1000)]),
        "Foxtrot": piecewise([("2023-10", 800), ("2026-03", 1200)]),
        "Golf": piecewise([("2023-10", 400), ("2026-07", 900)]),
        "Hotel": piecewise([("2026-01", 600)]),
        "India": piecewise([("2026-04", 700)]),
        "Juliet": piecewise([("2026-08", 300)]),
    }
    rows = []
    for month in all_months:
        for name, at in series.items():
            if at(month):
                rows.append([name, month, at(month)])
        name = "Acme Inc" if month <= "2025-12" else "ACME INC "
        rows.append([name, month, 3000])
    write("mrr_37m.csv", ["customer", "month", "mrr"], rows)


def mrr_8m() -> None:
    rows = []
    for month in months("2026-03", 8):
        rows.append(["Alpha", month, 1000])
        rows.append(["Bravo", month, 2000])
        if month >= "2026-05":
            rows.append(["Charlie", month, 500])
    write("mrr_8m.csv", ["customer", "month", "mrr"], rows)


def billing_lumps() -> None:
    names = ["Alpha", "Bravo", "Charlie", "Delta", "Echo", "Foxtrot"]
    all_months = months("2025-11", 12)
    rows = []
    for index, name in enumerate(names):
        for position, month in enumerate(all_months):
            rows.append([name, month, 12000 if position == index else 0])
    write("billing_lumps.csv", ["customer", "month", "mrr"], rows)


def pnl_24m() -> None:
    rows = []
    for month in months("2024-11", 24):
        later = month >= "2025-11"
        values = {
            "revenue_recurring": 100000 if later else 80000,
            "revenue_other": 4000 if later else 5000,
            "cogs": 24000 if later else 20000,
            "sm": 36000 if later else 30000,
            "rd": 16000 if later else 15000,
            "ga": 22000 if later else 20000,
            "other": 1000 if later else 2000,
        }
        for category, amount in values.items():
            rows.append([month, category, amount])
    write("pnl_24m.csv", ["period", "category", "amount"], rows)


def customers() -> None:
    rows = [["Alpha", 12], ["Bravo", 24], ["acme inc", 36], ["Delta", 12], ["Echo", 1],
            ["Foxtrot", 1], ["Golf", 12], ["India", 3], ["Juliet", 12]]
    write("customers.csv", ["customer", "term_months"], rows)


if __name__ == "__main__":
    mrr_37m()
    mrr_8m()
    billing_lumps()
    pnl_24m()
    customers()
