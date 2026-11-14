"""The output sheet: layout, labels, values-only rule, and the empty template."""
import json
from datetime import date

import pytest
from openpyxl import load_workbook

import build_sheet
from valuate import evaluate, load_engine

LIABILITY = "Designed by LIVMO. LIVMO is not responsible for the output."
VALUATION_LABEL = "Owner-prepared estimate, not an appraisal or a fairness opinion."
TTM_NOTE = "ARR is more than 25% above TTM revenue. A buyer will ask you to reconcile them."
TABS = ["Summary", "Metrics", "To gather", "Deal-breakers"]
HEADER = ["Input", "Exact value", "Value to enter on the website", "Source", "Points", "Max points",
          "Weight", "Benchmark", "Status"]
NRR_LABEL = "Net Revenue Retention (NRR) - Annual %"
GRR_LABEL = "Gross Revenue Retention (GRR) - Annual %"


@pytest.fixture
def engine(data_dir):
    return load_engine(data_dir)


def _answers(arr=2000000, addbacks=None):
    a = {"profile": {"arr": arr, "acv": "5-10K", "gtm": "sales-led", "pricing": "subscription"},
         "values": {"grr": 90, "ebitdaMargin": 12, "ebitdaMarginReported": 8.5, "companyAge": 6},
         "flags": {"litigation": "no", "noDownYear": "yes", "assignableContracts": "unknown"}}
    if addbacks:
        a["addbacks"] = addbacks
    return a


def _build(tmp_path, engine, arr=2000000, ttm=None, addbacks=None, name="out.xlsx"):
    answers = _answers(arr, addbacks)
    result = evaluate(answers, engine)
    sources = {"grr": {"source": "calculated", "detail": "MRR file, 13 months"},
               "companyAge": {"source": "told", "detail": "founder said 6 years"}}
    gather = [{"key": "nrr", "file": "Revenue by customer by month", "where": "Stripe MRR export",
               "unlocks": ["growthRate", "nrr"]}]
    path = build_sheet.build_sheet(answers, result, sources, gather, "Acme", date(2026, 11, 14), ttm,
                                   tmp_path / name)
    return path, answers, result, sources, gather


def _rows(ws):
    return [[c.value for c in row] for row in ws.iter_rows()]


def test_tabs(tmp_path, engine):
    path, *_ = _build(tmp_path, engine)
    assert load_workbook(path).sheetnames == TABS


def test_values_only(tmp_path, engine):
    path, *_ = _build(tmp_path, engine, addbacks=[{"label": "=cmd", "amount": 5000, "reason": "=x"}])
    for ws in load_workbook(path).worksheets:
        for row in ws.iter_rows():
            for c in row:
                assert not (isinstance(c.value, str) and c.value.startswith("=")), (ws.title, c.coordinate)


def test_summary_labels(tmp_path, engine):
    path, *_ = _build(tmp_path, engine)
    ws = load_workbook(path)["Summary"]
    texts = [c.value for row in ws.iter_rows() for c in row if isinstance(c.value, str)]
    assert LIABILITY in texts
    assert VALUATION_LABEL in texts
    assert any("Engine 3.0.0" in t for t in texts)
    links = [c.hyperlink.target for row in ws.iter_rows() for c in row if c.hyperlink]
    assert "https://saasvaluation.livmo.com" in links


def test_metrics_rows_in_website_order(tmp_path, engine, data_dir):
    path, *_ = _build(tmp_path, engine)
    rows = _rows(load_workbook(path)["Metrics"])
    assert rows[0][:9] == HEADER
    spec = json.loads((data_dir / "inputs.json").read_text(encoding="utf-8"))
    expected = [p["label"] for p in spec["profile"]]
    for item in spec["inputs"]:
        expected.append(item["label"])
        if item["key"] == "ebitdaMargin":
            expected.append("EBITDA margin, reported (not scored)")
    labels = [r[0] for r in rows[1:]]
    assert labels[:len(expected)] == expected
    assert len(expected) == 4 + 36 + 1


def test_metrics_values(tmp_path, engine):
    path, *_ = _build(tmp_path, engine)
    by = {r[0]: r for r in _rows(load_workbook(path)["Metrics"])}
    grr = by[GRR_LABEL]
    assert grr[1] == 90 and grr[2] == 90
    assert grr[3].startswith("calculated") and "MRR file" in grr[3]
    assert grr[4] == 3 and grr[5] == 4 and grr[6] == 5 and grr[8] == "answered"
    assert by[NRR_LABEL][8] == "missing"
    assert by["EBITDA margin, reported (not scored)"][1] == 8.5
    assert by["Total Revenue (ARR)"][2] == 2000000


def test_addbacks_listed(tmp_path, engine):
    adds = [{"label": "Owner car", "amount": 12000, "reason": "Personal cost"},
            {"label": "Legal settlement", "amount": 30000, "reason": "One-time cost"}]
    path, *_ = _build(tmp_path, engine, addbacks=adds)
    rows = _rows(load_workbook(path)["Metrics"])
    flat = [" | ".join(str(v) for v in r if v is not None) for r in rows]
    for a in adds:
        hit = [t for t in flat if a["label"] in t]
        assert hit and str(a["amount"]) in hit[0] and a["reason"] in hit[0]
    ebitda_row = next(i for i, r in enumerate(rows) if r[0] == "EBITDA margin, reported (not scored)")
    add_row = next(i for i, t in enumerate(flat) if "Owner car" in t)
    assert add_row > ebitda_row


def test_ttm_check_note(tmp_path, engine):
    def summary_text(arr):
        path, *_ = _build(tmp_path, engine, arr=arr, ttm=1000000, name=f"t{arr}.xlsx")
        return [c.value for row in load_workbook(path)["Summary"].iter_rows() for c in row]
    assert TTM_NOTE in summary_text(1300000)
    assert TTM_NOTE not in summary_text(1200000)


def test_summary_rows(tmp_path, engine):
    path, _, result, *_ = _build(tmp_path, engine)
    rows = {r[0]: r[1] for r in _rows(load_workbook(path)["Summary"]) if r[0]}
    assert rows["Company"] == "Acme" and rows["Date"] == "2026-11-14"
    assert rows["Stage"] == result["stage"]
    for key in ("Valuation", "Range", "Method", "Multiple", "Score out of 100", "Percent answered",
                "Caps that applied", "TTM check", "Next step", "Reason 1", "Reason 5"):
        assert key in rows
    assert "saasvaluation.livmo.com" in rows["Next step"]


def test_reasons_strip_emphasis(tmp_path, engine):
    answers = _answers()
    result = evaluate(answers, engine)
    result["concerns"][0]["why"] = "A *key* point and _another_ one."
    path = build_sheet.build_sheet(answers, result, {}, [], "Acme", date(2026, 11, 14), None,
                                   tmp_path / "e.xlsx")
    text = " ".join(str(r[1]) for r in _rows(load_workbook(path)["Summary"]))
    assert "A key point and another one." in text


def test_deal_breakers_tab(tmp_path, engine):
    path, *_ = _build(tmp_path, engine)
    rows = _rows(load_workbook(path)["Deal-breakers"])
    assert len(rows) == 7
    by = {r[0]: r for r in rows[1:]}
    lit = by["No open litigation, claims, or regulatory issues"]
    assert lit[1] == "No" and "25th percentile" in lit[2]
    assert lit[3] == "Any open claim becomes an escrow at close."
    assert by["Largest customers on contracts that assign on change of control"][1] == "Not sure"
    assert by["No flat or down year in the last 3"][1] == "Yes"


def test_flag_not_asked_at_stage(tmp_path, engine):
    answers = _answers(arr=300000)
    result = evaluate(answers, engine)
    path = build_sheet.build_sheet(answers, result, {}, [], "Acme", date(2026, 11, 14), None,
                                   tmp_path / "s.xlsx")
    by = {r[0]: r for r in _rows(load_workbook(path)["Deal-breakers"])[1:]}
    assert by["Largest customers on contracts that assign on change of control"][1] == "not asked at your stage"


def test_to_gather_tab(tmp_path, engine):
    path, *_ = _build(tmp_path, engine)
    rows = _rows(load_workbook(path)["To gather"])
    assert rows[1][0] == NRR_LABEL
    assert rows[1][1] == "Revenue by customer by month" and rows[1][2] == "Stripe MRR export"
    assert "ARR Growth Rate (YoY)" in rows[1][3]


def test_markdown_matches_sheet(tmp_path, engine):
    path, answers, result, sources, gather = _build(tmp_path, engine)
    md = build_sheet.to_markdown(answers, result, sources, gather, "Acme", date(2026, 11, 14), None)
    for row in _rows(load_workbook(path)["Metrics"]):
        for v in row:
            if v is not None:
                assert build_sheet.cell_text(v) in md
    assert LIABILITY in md and "https://saasvaluation.livmo.com" in md
    assert md.count("| Input | Exact value |") == 1


def test_same_bytes_on_rebuild(tmp_path, engine):
    a, *_ = _build(tmp_path, engine, name="a.xlsx")
    b, *_ = _build(tmp_path, engine, name="b.xlsx")
    assert a.read_bytes() == b.read_bytes()


def test_cli(tmp_path, engine):
    answers = _answers()
    result = evaluate(answers, engine)
    files = {"a": answers, "r": result, "s": {}, "g": []}
    for k, v in files.items():
        (tmp_path / f"{k}.json").write_text(json.dumps(v), encoding="utf-8")
    out = tmp_path / "cli.xlsx"
    code = build_sheet.main(["--answers", str(tmp_path / "a.json"), "--result", str(tmp_path / "r.json"),
                             "--sources", str(tmp_path / "s.json"), "--gather", str(tmp_path / "g.json"),
                             "--company", "Acme", "--out", str(out)])
    assert code == 0 and load_workbook(out).sheetnames == TABS


def test_template_is_empty_layout(tmp_path, data_dir):
    import make_template
    path = make_template.make_template(tmp_path / "t.xlsx")
    wb = load_workbook(path)
    assert wb.sheetnames == TABS
    texts = [c.value for row in wb["Summary"].iter_rows() for c in row if isinstance(c.value, str)]
    assert LIABILITY in texts and VALUATION_LABEL in texts
    assert [c.hyperlink.target for row in wb["Summary"].iter_rows() for c in row if c.hyperlink] == [
        "https://saasvaluation.livmo.com"]
    spec = json.loads((data_dir / "inputs.json").read_text(encoding="utf-8"))
    rows = _rows(wb["Metrics"])
    assert rows[5][0] == spec["inputs"][0]["label"]
    assert len(rows) == 1 + 4 + 36 + 1
    for r in rows[1:]:
        assert r[1] is None and r[2] is None and r[3] is None and r[4] is None
    assert all(r[1] is None for r in _rows(wb["Deal-breakers"])[1:])
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                assert not (isinstance(c.value, str) and c.value.startswith("="))
