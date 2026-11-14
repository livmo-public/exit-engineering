"""Tests for metrics_from_files. Expected values are worked by hand from the fixture files.

Fixture mrr_37m.csv, months 2023-10 to 2026-10 (37 months). as_of = 2026-10 = M.
M-12 = 2025-10. M-36 = 2023-10. Monthly MRR by customer:
  Alpha 1000 flat.
  Bravo 1200 until 2024-09, then 2000.
  "Acme Inc" 3000 flat until 2025-12, then "ACME INC " (trailing space) 3000 flat.
  Delta 500 until 2026-03, absent from 2026-04 (the 1 churn).
  Echo 1500 until 2026-05, then 1000 (the 1 downgrade).
  Foxtrot 800 until 2026-02, then 1200 (expansion 1).
  Golf 400 until 2026-06, then 900 (expansion 2).
  Hotel 600 from 2026-01, India 700 from 2026-04, Juliet 300 from 2026-08 (3 new customers).
MRR total at M-36 = 1000+1200+3000+500+1500+800+400 = 8400.
MRR total at M-12 = 1000+2000+3000+500+1500+800+400 = 9200.
MRR total at M = 1000+2000+3000+1000+1200+900+600+700+300 = 10700.
"""
import csv
import json
import subprocess
import sys

import pytest

import metrics_from_files as m

ADDBACKS = [
    {"label": "One-time legal settlement", "amount": 30000, "reason": "Single event, closed"},
    {"label": "Owner personal vehicle", "amount": 12000, "reason": "Personal cost in the books"},
]


def by_key(metrics):
    return {metric.key: metric for metric in metrics}


@pytest.fixture
def mrr_rows(fixtures):
    return m.load_table(fixtures / "files" / "mrr_37m.csv", "generic", "mrr")


@pytest.fixture
def mrr(mrr_rows):
    return by_key(m.compute_from_mrr(mrr_rows))


@pytest.fixture
def pnl_rows(fixtures):
    return m.load_table(fixtures / "files" / "pnl_24m.csv", "generic", "pnl")


@pytest.fixture
def pnl(pnl_rows):
    return by_key(m.compute_from_pnl(pnl_rows, ADDBACKS))


def test_customer_key_trims_folds_and_collapses():
    assert m.customer_key("  ACME   Inc ") == "acme inc"
    assert m.customer_key("Acme Inc") == m.customer_key("ACME INC ")


def test_canonical_rows(mrr_rows):
    assert mrr_rows[0] == {"customer": "Alpha", "month": "2023-10", "mrr": 1000.0}
    assert {row["month"] for row in mrr_rows} >= {"2023-10", "2026-10"}


def test_arr(mrr):
    """ARR = MRR at M x 12 = 10700 x 12 = 128400."""
    assert mrr["arr"].value == pytest.approx(128400)
    assert "10,700" in mrr["arr"].formula


def test_arr_as_of_earlier_month(mrr_rows):
    """as_of 2026-07: Juliet (2026-08) is not yet active, so MRR = 10700 - 300 = 10400, ARR = 124800.
    M-12 = 2025-07 total 9200, growth = 10400/9200 - 1 = 13.043%."""
    metrics = by_key(m.compute_from_mrr(mrr_rows, as_of="2026-07"))
    assert metrics["arr"].value == pytest.approx(124800)
    assert metrics["growthRate"].value == pytest.approx((10400 / 9200 - 1) * 100)


def test_growth_rate(mrr):
    """ARR ratio = MRR ratio = 10700 / 9200 = 1.163043; growth = 16.3043%."""
    assert mrr["growthRate"].value == pytest.approx(16.30435, abs=1e-4)


def test_cagr3y(mrr):
    """(10700 / 8400) ^ (1/3) - 1 = 1.273810 ^ 0.33333 - 1 = 8.4%."""
    assert mrr["cagr3y"].value == pytest.approx(((10700 / 8400) ** (1 / 3) - 1) * 100)
    assert mrr["cagr3y"].value == pytest.approx(8.4, abs=0.05)


def test_grr(mrr):
    """Customers active at M-12 hold 9200. At M, min(M, M-12) per customer:
    Alpha 1000, Bravo 2000, Acme 3000, Delta 0, Echo 1000, Foxtrot 800, Golf 400 = 8200.
    GRR = 8200 / 9200 = 89.1304%."""
    assert mrr["grr"].value == pytest.approx(8200 / 9200 * 100)


def test_nrr(mrr):
    """Same customers at M without the min: 1000+2000+3000+0+1000+1200+900 = 9100.
    NRR = 9100 / 9200 = 98.913%."""
    assert mrr["nrr"].value == pytest.approx(9100 / 9200 * 100)


def test_logo_churn(mrr):
    """Only 2026-04 has a loss: Delta. Active in 2026-03: Alpha, Bravo, Acme, Delta, Echo,
    Foxtrot, Golf, Hotel = 8. That month = 1/8 = 12.5%. The other 11 months are 0.
    Mean = 12.5 / 12 = 1.0417%."""
    assert mrr["logoChurn"].value == pytest.approx(12.5 / 12)


def test_name_variants_are_one_customer(mrr):
    """If "Acme Inc" and "ACME INC " were 2 customers, 2026-01 would show 1 loss in 7 active
    customers (14.2857%) and a new customer. The mean would then be (14.2857 + 12.5) / 12.
    Merged, the mean stays 12.5 / 12 and the new customer count stays 3 (Hotel, India, Juliet)."""
    assert mrr["logoChurn"].value == pytest.approx(12.5 / 12)
    assert mrr["logoChurn"].value != pytest.approx((100 / 7 + 12.5) / 12)
    assert mrr["expansionArrPercent"].inputs["new_customers"] == 3


def test_expansion_arr_percent(mrr):
    """Expansion from customers active at M-12: Foxtrot +400, Golf +500 = 900.
    New customers' MRR at M: 600 + 700 + 300 = 1600. 900 / (900 + 1600) = 36%."""
    assert mrr["expansionArrPercent"].value == pytest.approx(36.0)


def test_customer_concentration(mrr):
    """Sum of MRR over 2025-11 to 2026-10 = 121400 (Alpha 12000, Bravo 24000, Acme 36000,
    Delta 2500, Echo 15500, Foxtrot 12800, Golf 6800, Hotel 6000, India 4900, Juliet 900).
    Acme share = 36000 / 121400 = 29.65%, which is the 20 to 30 band: option value 2."""
    assert mrr["customerConcentration"].value == 2
    assert mrr["customerConcentration"].inputs["top_share_pct"] == pytest.approx(36000 / 121400 * 100)


def test_concentration_band_edges():
    """Share exactly 30 is band 2; 20 is band 2; 10 is band 3; just under 10 is band 4."""
    def band(top, rest):
        rows = [{"customer": "A", "month": f"2026-{n:02d}", "mrr": top} for n in range(1, 13)]
        rows += [{"customer": f"B{c}", "month": f"2026-{n:02d}", "mrr": rest / 20}
                 for c in range(20) for n in range(1, 13)]
        return by_key(m.compute_from_mrr(rows))["customerConcentration"].value
    assert band(30, 70) == 2
    assert band(31, 69) == 1
    assert band(20, 80) == 2
    assert band(19, 81) == 3
    assert band(10, 90) == 3
    assert band(9, 91) == 4


def test_short_file_gives_none_with_reason(fixtures):
    """mrr_8m.csv has 8 months. GRR needs 13; CAGR needs 37. ARR still works."""
    rows = m.load_table(fixtures / "files" / "mrr_8m.csv", "generic", "mrr")
    metrics = by_key(m.compute_from_mrr(rows))
    assert metrics["grr"].value is None
    assert metrics["grr"].reason == "needs 13 months, file has 8"
    for key in ("nrr", "growthRate", "logoChurn", "expansionArrPercent"):
        assert metrics[key].value is None and metrics[key].reason == "needs 13 months, file has 8"
    assert metrics["cagr3y"].reason == "needs 37 months, file has 8"
    assert metrics["customerConcentration"].reason == "needs 12 months, file has 8"
    assert metrics["arr"].value == pytest.approx((1000 + 2000 + 500) * 12)


def test_thirteen_months_gives_cagr_none(mrr_rows):
    rows = [row for row in mrr_rows if row["month"] >= "2025-10"]
    metrics = by_key(m.compute_from_mrr(rows))
    assert metrics["grr"].value == pytest.approx(8200 / 9200 * 100)
    assert metrics["cagr3y"].reason == "needs 37 months, file has 13"


def test_billing_lumps_rejected(fixtures):
    """6 customers, each with one 12000 invoice and 11 zero months: all 6 are lumps."""
    rows = m.load_table(fixtures / "files" / "billing_lumps.csv", "generic", "mrr")
    with pytest.raises(m.FileShapeError) as error:
        m.compute_from_mrr(rows)
    assert "MRR" in str(error.value)


def test_lump_check_passes_real_mrr(mrr_rows):
    """Over 37 months only Juliet (3 months) has few active months, so 1 of 10 customers: no refusal."""
    m.compute_from_mrr(mrr_rows)


def test_pnl_ttm_metrics(pnl):
    """Latest 12 months (2025-11 to 2026-10), per month: recurring 100000, other 4000,
    cogs 24000, sm 36000, rd 16000, ga 22000, other cost 1000. Times 12:
    revenue 1,248,000 (recurring 1,200,000); cogs 288,000; sm 432,000; EBITDA = 1,248,000
    - (288,000 + 432,000 + 192,000 + 264,000 + 12,000) = 60,000."""
    assert pnl["ttmRevenue"].value == pytest.approx(1248000)
    assert pnl["recurringRevenuePercent"].value == pytest.approx(1200000 / 1248000 * 100)
    assert pnl["grossMargin"].value == pytest.approx(960000 / 1248000 * 100)
    assert pnl["ebitdaMarginReported"].value == pytest.approx(60000 / 1248000 * 100)
    assert pnl["salesMarketingPercent"].value == pytest.approx(432000 / 1248000 * 100)


def test_adjusted_ebitda_lists_addbacks(pnl):
    """Add-backs 30000 + 12000 = 42000. Adjusted margin = (60000 + 42000) / 1248000 = 8.173%.
    Adjusted minus reported = 42000 / 1248000 x 100 = 3.365 points."""
    gap = pnl["ebitdaMargin"].value - pnl["ebitdaMarginReported"].value
    assert gap == pytest.approx(42000 / 1248000 * 100)
    assert pnl["ebitdaMargin"].value == pytest.approx(102000 / 1248000 * 100)
    assert "One-time legal settlement" in pnl["ebitdaMargin"].formula
    assert "Owner personal vehicle" in pnl["ebitdaMargin"].formula
    assert pnl["ebitdaMargin"].inputs["addbacks"] == ADDBACKS


def test_no_addbacks_means_adjusted_equals_reported(pnl_rows):
    metrics = by_key(m.compute_from_pnl(pnl_rows, []))
    assert metrics["ebitdaMargin"].value == pytest.approx(metrics["ebitdaMarginReported"].value)


def test_years_profitable(pnl_rows):
    """Earlier 12 months per month: revenue 85000, costs 20000+30000+15000+20000+2000 = 87000,
    EBITDA -2000 (a loss). Latest 12 months EBITDA is +5000 per month. Count back: 1 year."""
    assert by_key(m.compute_from_pnl(pnl_rows, []))["yearsProfitable"].value == 1


def test_years_profitable_counts_two_when_both_years_positive(pnl_rows):
    """Set S&M to 0 in the earlier year: costs 20000+0+15000+20000+2000 = 57000 against
    revenue 85000, EBITDA +28000 per month. Both years are positive: 2."""
    rows = [dict(row, amount=0) if row["category"] == "sm" and row["period"] < "2025-11" else row
            for row in pnl_rows]
    years = by_key(m.compute_from_pnl(rows, []))["yearsProfitable"]
    assert years.value == 2
    # The file ends before a loss year, so 2 is a minimum, not a fact.
    assert years.inputs["at_least"] is True
    assert "at least 2" in years.formula and "annual P&L" in years.formula


def test_years_profitable_is_exact_when_a_loss_year_ends_the_count(pnl_rows):
    years = by_key(m.compute_from_pnl(pnl_rows, []))["yearsProfitable"]
    assert years.value == 1 and years.inputs["at_least"] is False
    assert "at least" not in years.formula


def test_years_profitable_zero_when_latest_year_loses(pnl_rows):
    rows = [dict(row, amount=row["amount"] + 10000) if row["category"] == "ga"
            and row["period"] >= "2025-11" else row for row in pnl_rows]
    # Latest year EBITDA per month = 5000 - 10000 = -5000.
    assert by_key(m.compute_from_pnl(rows, []))["yearsProfitable"].value == 0


def test_pnl_short_file(pnl_rows):
    rows = [row for row in pnl_rows if row["period"] >= "2026-03"]
    metrics = by_key(m.compute_from_pnl(rows, []))
    assert metrics["grossMargin"].value is None
    assert metrics["grossMargin"].reason == "needs 12 months, file has 8"


def test_bad_addback_rejected(pnl_rows):
    with pytest.raises(m.FileShapeError):
        m.compute_from_pnl(pnl_rows, [{"label": "x", "amount": 5}])


def test_contract_coverage(fixtures, mrr_rows):
    """Terms from customers.csv: Alpha 12, Bravo 24, acme inc 36, Echo 1, Foxtrot 1, Golf 12,
    India 3, Juliet 12. Hotel is not in the file, so it counts as not covered.
    Covered MRR at M: Alpha 1000 + Bravo 2000 + Acme 3000 + Golf 900 + Juliet 300 = 7200.
    7200 / 10700 = 67.29%."""
    customers = m.load_table(fixtures / "files" / "customers.csv", "generic", "customers")
    metric = m.compute_contract_coverage(customers, mrr_rows, "2026-10")
    assert metric.key == "contractCoverage"
    assert metric.value == pytest.approx(7200 / 10700 * 100)
    assert metric.inputs["unmatched_customers"] == ["hotel"]


def test_unit_economics():
    """S&M 36000, 3 new customers, new ARR 19200, ARPA 1070, gross margin 80%, churn 1% a month.
    newCacRatio = 36000 / 19200 = 1.875. CAC = 12000. LTV = 1070 x 0.8 / 0.01 = 85600.
    ltvCacRatio = 85600 / 12000 = 7.1333. Payback = 12000 / (1070 x 0.8 = 856) = 14.019 months."""
    metrics = by_key(m.compute_unit_economics(36000, 3, 19200, 1070, 80, 1.0))
    assert metrics["newCacRatio"].value == pytest.approx(1.875)
    assert metrics["ltvCacRatio"].value == pytest.approx(85600 / 12000)
    assert metrics["cacPaybackPeriod"].value == pytest.approx(12000 / 856)


def test_unit_economics_zero_guards():
    metrics = by_key(m.compute_unit_economics(36000, 0, 0, 1070, 80, 0))
    assert all(metric.value is None and metric.reason for metric in metrics.values())
    assert set(metrics) == {"newCacRatio", "ltvCacRatio", "cacPaybackPeriod"}


def test_arr_per_employee():
    assert m.compute_arr_per_employee(128400, 6).value == pytest.approx(21400)
    assert m.compute_arr_per_employee(128400, 0).value is None


def test_missing_column_is_file_shape_error(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("name,when,amount\nA,2026-01,5\n", encoding="utf-8")
    with pytest.raises(m.FileShapeError) as error:
        m.load_table(path, "generic", "mrr")
    assert "customer" in str(error.value)


def test_column_override(tmp_path):
    path = tmp_path / "other.csv"
    path.write_text('Client,Period,Monthly\nA,Jan 2026,100\nA,Feb 2026,"$1,000"\n', encoding="utf-8")
    rows = m.load_table(path, "generic", "mrr",
                        columns={"customer": "Client", "month": "Period", "mrr": "Monthly"})
    assert rows == [{"customer": "A", "month": "2026-01", "mrr": 100.0},
                    {"customer": "A", "month": "2026-02", "mrr": 1000.0}]


def test_unknown_preset_and_kind(tmp_path):
    path = tmp_path / "x.csv"
    path.write_text("a\n1\n", encoding="utf-8")
    with pytest.raises(m.FileShapeError):
        m.load_table(path, "nope", "mrr")
    with pytest.raises(m.FileShapeError):
        m.load_table(path, "xero", "customers")


def test_xlsx_matches_csv(tmp_path, fixtures):
    openpyxl = pytest.importorskip("openpyxl")
    book = openpyxl.Workbook()
    sheet = book.active
    with open(fixtures / "files" / "customers.csv", encoding="utf-8", newline="") as handle:
        for row in csv.reader(handle):
            sheet.append([int(c) if c.isdigit() else c for c in row])
    path = tmp_path / "customers.xlsx"
    book.save(path)
    assert (m.load_table(path, "generic", "customers")
            == m.load_table(fixtures / "files" / "customers.csv", "generic", "customers"))


QBO_PNL = """Profit and Loss,,,,
Example Co,,,,
January 2025 - March 2025,,,,
,Jan 2025,Feb 2025,Mar 2025,Total
Income,,,,
Subscription revenue,"1,000.00","1,000.00","1,000.00","3,000.00"
Services,200,200,200,600
Total Income,"1,200.00","1,200.00","1,200.00","3,600.00"
Cost of Goods Sold,,,,
Hosting,100,100,100,300
Total Cost of Goods Sold,100,100,100,300
Expenses,,,,
Advertising,50,50,50,150
Software development,80,80,80,240
Rent,40,40,40,120
Depreciation,10,10,10,30
Total Expenses,180,180,180,540
Net Income,920,920,920,2760
"""


def test_qbo_pnl_pivot(tmp_path):
    path = tmp_path / "qbo.csv"
    path.write_text(QBO_PNL, encoding="utf-8")
    rows = m.load_table(path, "qbo", "pnl")
    jan = {row["category"]: row["amount"] for row in rows if row["period"] == "2025-01"}
    assert jan == {"revenue_recurring": 1000.0, "revenue_other": 200.0, "cogs": 100.0,
                   "sm": 50.0, "rd": 80.0, "ga": 40.0}
    assert {row["period"] for row in rows} == {"2025-01", "2025-02", "2025-03"}


def test_qbo_pnl_category_map_override(tmp_path):
    path = tmp_path / "qbo.csv"
    path.write_text(QBO_PNL, encoding="utf-8")
    rows = m.load_table(path, "qbo", "pnl", category_map={"services": "revenue_recurring"})
    jan = {row["category"]: row["amount"] for row in rows if row["period"] == "2025-01"}
    assert jan["revenue_recurring"] == 1200.0 and "revenue_other" not in jan


def test_qbo_sales_by_customer_pivot(tmp_path):
    path = tmp_path / "sales.csv"
    path.write_text("Sales by Customer Summary,,,\n,Jan 2026,Feb 2026,Total\nAlpha,100,100,200\n"
                    "Bravo,,50,50\nTOTAL,100,150,250\n", encoding="utf-8")
    rows = m.load_table(path, "qbo", "mrr")
    assert rows == [{"customer": "Alpha", "month": "2026-01", "mrr": 100.0},
                    {"customer": "Alpha", "month": "2026-02", "mrr": 100.0},
                    {"customer": "Bravo", "month": "2026-02", "mrr": 50.0}]


def test_stripe_subscriptions_expand_to_monthly_mrr(tmp_path):
    """A: 100 a month from 2026-01-15, still running. B: 1200 a year from 2026-02-01,
    ended 2026-04-10, so active at the end of Feb and Mar only (100 a month).
    The last month in the file is 2026-04, so A is active Jan to Apr."""
    path = tmp_path / "stripe.csv"
    path.write_text(
        "Customer Name,Plan,Interval,Start Date (UTC),Ended At (UTC),Amount,Currency\n"
        "A,basic,month,2026-01-15 10:00,,100.00,usd\n"
        "B,pro,year,2026-02-01 00:00,2026-04-10 00:00,1200.00,usd\n", encoding="utf-8")
    rows = m.load_table(path, "stripe", "mrr")
    got = {(row["customer"], row["month"]): row["mrr"] for row in rows}
    assert got == {("A", "2026-01"): 100.0, ("A", "2026-02"): 100.0, ("A", "2026-03"): 100.0,
                   ("A", "2026-04"): 100.0, ("B", "2026-02"): 100.0, ("B", "2026-03"): 100.0}


def test_cli_writes_metrics_json(tmp_path, fixtures, scripts_dir):
    addbacks = tmp_path / "addbacks.json"
    addbacks.write_text(json.dumps(ADDBACKS), encoding="utf-8")
    out = tmp_path / "metrics.json"
    files = fixtures / "files"
    result = subprocess.run(
        [sys.executable, str(scripts_dir / "metrics_from_files.py"),
         "--mrr", str(files / "mrr_37m.csv"), "--pnl", str(files / "pnl_24m.csv"),
         "--customers", str(files / "customers.csv"), "--preset", "generic",
         "--addbacks", str(addbacks), "--out", str(out)],
        capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    data = {item["key"]: item for item in json.loads(out.read_text(encoding="utf-8"))["metrics"]}
    assert data["arr"]["value"] == pytest.approx(128400)
    assert data["ebitdaMargin"]["value"] == pytest.approx(102000 / 1248000 * 100)
    assert data["contractCoverage"]["value"] == pytest.approx(7200 / 10700 * 100)
    # Unit economics derive from the files: S&M 432000, 3 new customers, new ARR 19200.
    assert data["newCacRatio"]["value"] == pytest.approx(432000 / 19200)


def test_cli_refuses_billing_lumps(tmp_path, fixtures, scripts_dir):
    result = subprocess.run(
        [sys.executable, str(scripts_dir / "metrics_from_files.py"),
         "--mrr", str(fixtures / "files" / "billing_lumps.csv"), "--preset", "generic",
         "--out", str(tmp_path / "x.json")], capture_output=True, text=True)
    assert result.returncode != 0
    assert "MRR" in result.stderr


def _flat_rows(months, customers=4, skip=()):
    return [{"customer": f"C{c}", "month": month, "mrr": 100.0}
            for month in months for c in range(customers) if (c, month) not in skip]


MONTHS_14 = [f"2025-{n:02d}" for n in range(1, 13)] + ["2026-01", "2026-02"]


def test_month_missing_for_every_customer_is_rejected():
    """4 customers at 100 a month for 14 months, 2025-07 absent for all: refuse and name it."""
    rows = _flat_rows([mo for mo in MONTHS_14 if mo != "2025-07"])
    with pytest.raises(m.FileShapeError) as error:
        m.compute_from_mrr(rows)
    assert "2025-07" in str(error.value)
    assert "every month" in str(error.value)


def test_all_missing_months_are_named():
    rows = _flat_rows([mo for mo in MONTHS_14 if mo not in ("2025-07", "2025-09")])
    with pytest.raises(m.FileShapeError) as error:
        m.compute_from_mrr(rows)
    assert "2025-07" in str(error.value) and "2025-09" in str(error.value)


def test_as_of_outside_file_is_rejected():
    rows = _flat_rows(MONTHS_14)
    for bad in ("2024-12", "2026-03"):
        with pytest.raises(m.FileShapeError):
            m.compute_from_mrr(rows, as_of=bad)


def test_one_customer_missing_one_month_still_computes():
    """C0 has no row in 2025-07 (3 other customers do). C0 counts as churned in 2025-07 and
    new again in 2025-08. 12 months to M = 2026-02 are 2025-03 to 2026-02. In 2025-07 the prior
    month has 4 active and 1 is absent: 25%. In 2025-08 the prior month has 3 active and none is
    lost: 0%. All other months are 0%. Mean = 25 / 12 = 2.0833%."""
    rows = _flat_rows(MONTHS_14, skip={(0, "2025-07")})
    metrics = by_key(m.compute_from_mrr(rows))
    assert metrics["logoChurn"].value == pytest.approx(25 / 12)


# ---- one run with files from 2 systems (I1) --------------------------------------------------------

STRIPE_SUBS = (
    "Customer Name,Plan,Interval,Start Date (UTC),Ended At (UTC),Amount,Currency\n"
    "A,basic,month,2025-01-05 10:00,,1000.00,usd\n"
    "B,pro,year,2025-01-10 00:00,,12000.00,usd\n"
    "C,basic,month,2025-01-01 00:00,2026-03-15 00:00,500.00,usd\n"
    "D,basic,month,2026-05-01 00:00,,800.00,usd\n"
)
UNIT_KEYS = ("newCacRatio", "ltvCacRatio", "cacPaybackPeriod")


def _run_cli(scripts_dir, out, *args):
    return subprocess.run([sys.executable, str(scripts_dir / "metrics_from_files.py"), *args, "--out", str(out)],
                          capture_output=True, text=True)


def test_cli_stripe_mrr_and_generic_pnl_in_one_run(tmp_path, fixtures, scripts_dir):
    """Stripe subscriptions: A and B 1000 a month from 2025-01, C 500 a month to 2026-02 (churns in 2026-03),
    D 800 a month from 2026-05 (new). The file runs 2025-01 to 2026-05, so M = 2026-05 and M-12 = 2025-05."""
    subs = tmp_path / "subs.csv"
    subs.write_text(STRIPE_SUBS, encoding="utf-8")
    out = tmp_path / "metrics.json"
    result = _run_cli(scripts_dir, out, "--mrr", str(subs), "--pnl", str(fixtures / "files" / "pnl_24m.csv"),
                      "--preset", "stripe", "--pnl-preset", "generic")
    assert result.returncode == 0, result.stderr
    data = {item["key"]: item for item in json.loads(out.read_text(encoding="utf-8"))["metrics"]}
    assert data["arr"]["value"] == pytest.approx(2800 * 12)
    assert data["grossMargin"]["value"] is not None
    for key in UNIT_KEYS:
        assert data[key]["value"] is not None, (key, data[key]["reason"])
    # S&M 432000 over the P&L window; 1 new customer with 800 MRR.
    assert data["newCacRatio"]["value"] == pytest.approx(432000 / (800 * 12))


def test_cli_one_preset_for_2_systems_still_fails_clearly(tmp_path, fixtures, scripts_dir):
    subs = tmp_path / "subs.csv"
    subs.write_text(STRIPE_SUBS, encoding="utf-8")
    result = _run_cli(scripts_dir, tmp_path / "m.json", "--mrr", str(subs), "--pnl",
                      str(fixtures / "files" / "pnl_24m.csv"), "--preset", "stripe")
    assert result.returncode == 1
    assert "preset 'stripe' has no 'pnl' export" in result.stderr


def test_cli_mrr_preset_overrides_preset(tmp_path, fixtures, scripts_dir):
    subs = tmp_path / "subs.csv"
    subs.write_text(STRIPE_SUBS, encoding="utf-8")
    out = tmp_path / "m.json"
    result = _run_cli(scripts_dir, out, "--mrr", str(subs), "--pnl", str(fixtures / "files" / "pnl_24m.csv"),
                      "--mrr-preset", "stripe")
    assert result.returncode == 0, result.stderr
    keys = [item["key"] for item in json.loads(out.read_text(encoding="utf-8"))["metrics"]]
    assert set(UNIT_KEYS) <= set(keys)


def test_subs_layout_honors_columns(tmp_path):
    path = tmp_path / "stripe.csv"
    path.write_text(
        "Customer Email,Plan,Interval,Start Date (UTC),Ended At (UTC),Amount,Currency\n"
        "a@example.com,basic,month,2026-01-15 10:00,,100.00,usd\n", encoding="utf-8")
    with pytest.raises(m.FileShapeError, match="Customer Name"):
        m.load_table(path, "stripe", "mrr")
    rows = m.load_table(path, "stripe", "mrr", columns={"customer": "Customer Email"})
    assert rows == [{"customer": "a@example.com", "month": "2026-01", "mrr": 100.0}]


# ---- unit economics never drop silently (T3-67) -------------------------------------------------------

def test_unit_economics_without_a_pnl_name_the_missing_inputs(fixtures):
    mrr = by_key(m.compute_from_mrr(m.load_table(fixtures / "files" / "mrr_37m.csv", "generic", "mrr")))
    out = by_key(m._derive_unit_economics(mrr, {}))
    assert set(out) == set(UNIT_KEYS)
    for key in UNIT_KEYS:
        assert out[key].value is None
        assert "salesMarketingPercent" in out[key].reason and "P&L file" in out[key].reason
    assert "grossMargin" in out["cacPaybackPeriod"].reason
    assert "grossMargin" not in out["newCacRatio"].reason


def test_unit_economics_with_a_short_mrr_file_name_the_upstream_reason(fixtures, pnl):
    mrr = by_key(m.compute_from_mrr(m.load_table(fixtures / "files" / "mrr_8m.csv", "generic", "mrr")))
    out = by_key(m._derive_unit_economics(mrr, pnl))
    for key in UNIT_KEYS:
        assert out[key].value is None
        assert "expansionArrPercent" in out[key].reason and "needs 13 months, file has 8" in out[key].reason
    assert "logoChurn" in out["ltvCacRatio"].reason
    assert "logoChurn" not in out["newCacRatio"].reason


def test_unit_economics_compute_with_both_files(mrr, pnl):
    out = by_key(m._derive_unit_economics(mrr, pnl))
    assert out["newCacRatio"].value == pytest.approx(432000 / 19200)
    assert out["ltvCacRatio"].value is not None and out["cacPaybackPeriod"].value is not None


def test_cli_mrr_only_lists_the_unit_economics_with_reasons(tmp_path, fixtures, scripts_dir):
    out = tmp_path / "m.json"
    result = _run_cli(scripts_dir, out, "--mrr", str(fixtures / "files" / "mrr_37m.csv"))
    assert result.returncode == 0, result.stderr
    data = {item["key"]: item for item in json.loads(out.read_text(encoding="utf-8"))["metrics"]}
    for key in UNIT_KEYS:
        assert data[key]["value"] is None and "P&L file" in data[key]["reason"]
