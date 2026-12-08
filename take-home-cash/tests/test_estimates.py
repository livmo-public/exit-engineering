import json
from pathlib import Path

import pytest

import deal
import estimates

FIXTURES = Path(__file__).parent / "fixtures"
DATA = Path(__file__).parent.parent / "skill" / "data"


@pytest.fixture
def bs():
    return estimates.read_rows(FIXTURES / "bs.csv")


@pytest.fixture
def pl():
    return estimates.read_rows(FIXTURES / "pl.csv")


@pytest.fixture
def comps():
    return json.loads((DATA / "comps.json").read_text(encoding="utf-8"))


@pytest.fixture
def structure():
    return json.loads((DATA / "structure.json").read_text(encoding="utf-8"))


def test_read_rows_numbers_are_float(bs, pl):
    assert len(bs) == 13 * 14
    assert isinstance(bs[0]["balance"], float)
    assert isinstance(pl[0]["amount"], float)
    assert bs[0]["account"] == "Cash"


def test_balances(bs):
    b = estimates.balances(bs, "2025-01")
    assert b["cash"] == 50000
    assert b["ar"] == 100000
    assert b["inventory"] == 30000
    assert b["wip"] == 10000
    assert b["ap"] == 20000
    assert b["accrued"] == 15000
    assert b["deferred_revenue"] == 25000
    assert b["debt"] == 60000
    assert b["accumulated_depreciation"] == 9600
    assert b["paid_in_capital"] == 10000
    assert b["total_equity"] == 70000


def test_balances_unknown_period(bs):
    with pytest.raises(deal.InputError, match="2030-01"):
        estimates.balances(bs, "2030-01")


def test_working_capital_each_treatment(bs):
    base = 100000 + 30000 + 10000 - 20000 - 15000
    assert estimates.working_capital(bs, "2025-01", "none") == base
    assert estimates.working_capital(bs, "2025-01", "debt") == base
    assert estimates.working_capital(bs, "2025-01", "working_capital") == base - 25000


def test_average_needs_12_months(bs):
    with pytest.raises(deal.InputError, match="11"):
        estimates.average_working_capital([r for r in bs if r["period"] < "2025-12"], "none")
    last12 = [f"2025-{m:02d}" for m in range(2, 13)] + ["2026-01"]
    expected = sum(estimates.working_capital(bs, p, "none") for p in last12) / 12
    assert estimates.average_working_capital(bs, "none") == pytest.approx(expected)


def test_ttm(pl):
    t = estimates.ttm(pl)
    assert t == {"revenue": 1200000, "ebitda": 12 * 30000}


def test_ttm_needs_12_periods(pl):
    with pytest.raises(deal.InputError, match="11"):
        estimates.ttm([r for r in pl if r["period"] < "2025-12"])


def test_basis_estimate_by_formation(bs):
    assert estimates.basis_estimate(bs, "2025-01", "c_corp") == 10000
    assert estimates.basis_estimate(bs, "2025-01", "s_corp") == 70000


def test_rough_valuation_bracket(comps):
    v = estimates.rough_valuation(3000000, True, comps)
    assert v["low"] == 3000000 * 1.57
    assert v["mid"] == 3000000 * 2.18
    assert v["high"] == 3000000 * 3.84
    assert v["bracket"] == "$2M to $5M"
    assert v["method"] == "Revenue"
    assert v["source"] == comps["source"]


def test_rough_valuation_edges(comps):
    assert estimates.rough_valuation(2000000, True, comps)["bracket"] == "$2M to $5M"
    assert estimates.rough_valuation(0, True, comps) is None
    assert estimates.rough_valuation(-5, True, comps) is None
    assert estimates.rough_valuation(10**10, True, comps) is None


def test_rough_valuation_none_for_non_saas(comps):
    assert estimates.rough_valuation(3000000, False, comps) is None


def test_starting_offer_newsletter(structure):
    o = estimates.starting_offer(5000000, structure)
    assert (o["cash_at_close"], o["holdback_amount"], o["earnout_max"]) == (3500000, 500000, 1000000)
    assert o["holdback_months"] == 12
    assert o["earnout_years"] == 1
    assert set(deal.OFFER_KEYS) <= set(o)
    deal.check_offer(o)


def test_starting_offer_rounding_sums_to_price(structure):
    o = estimates.starting_offer(1000001, structure)
    parts = o["cash_at_close"] + o["holdback_amount"] + o["earnout_max"]
    assert parts == 1000001
    deal.check_offer(o)


def test_inputs_not_changed(bs, pl, structure):
    bs_copy = [dict(r) for r in bs]
    s_copy = json.loads(json.dumps(structure))
    estimates.balances(bs, "2025-01")
    estimates.ttm(pl)
    estimates.starting_offer(5000000, structure)
    assert bs == bs_copy and structure == s_copy
