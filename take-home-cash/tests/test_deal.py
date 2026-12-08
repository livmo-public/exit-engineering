import copy
import re

import pytest

import deal
from deal import InputError


def good_facts():
    return {
        "formation": "s_corp",
        "sale_type": "stock",
        "country": "US",
        "state": "AA",
        "filing_status": "single",
        "other_income": 0,
        "ownership_pct": 1.0,
        "acquired": "2019-03-01",
        "close_date": "2027-03-31",
        "basis": 100000,
        "material_participation": True,
        "c_to_s_recent": False,
        "qsbs": {"original_issuance": False, "gross_assets_ok": False, "qualified_business": False},
        "overrides": {"federal_cg_rate": None, "state_rate": None, "ordinary_rate": None},
    }


def good_offer():
    return {
        "name": "Offer 1",
        "price": 5000000,
        "cash_at_close": 3000000,
        "holdback_amount": 500000,
        "holdback_months": 12,
        "holdback_likely_pct": 0.8,
        "earnout_max": 800000,
        "earnout_years": 2,
        "earnout_likely_pct": 0.5,
        "note_amount": 400000,
        "note_years": 4,
        "note_rate": 0.06,
        "note_after_bank": False,
        "rollover_value": 300000,
        "retention_amount": 0,
        "retention_years": 0,
        "wc_peg": 100000,
        "wc_actual": 100000,
        "dr_balance": 0,
        "dr_treatment": "none",
        "debt_payoff": 0,
        "cash_kept": 0,
        "fee_rate": 0.03,
        "fee_base": "headline",
        "legal": 20000,
        "accounting": 10000,
        "other_costs": 0,
        "ordinary_part": 0,
        "corp_asset_basis": 0,
    }


def test_good_inputs_pass(simple_rules):
    deal.check_facts(good_facts(), simple_rules)
    deal.check_offer(good_offer())


def test_price_must_equal_parts():
    offer = good_offer()
    offer["price"] = 5000000
    offer["rollover_value"] = 200000  # parts now sum to 4,900,000
    with pytest.raises(InputError) as err:
        deal.check_offer(offer)
    assert "100,000" in str(err.value)


def test_missing_fact_named(simple_rules):
    facts = good_facts()
    del facts["basis"]
    with pytest.raises(InputError, match="basis"):
        deal.check_facts(facts, simple_rules)


def test_none_fact_named(simple_rules):
    facts = good_facts()
    facts["other_income"] = None
    with pytest.raises(InputError, match="other_income"):
        deal.check_facts(facts, simple_rules)


def test_negative_working_capital_allowed():
    offer = good_offer()
    offer["wc_peg"] = -50000
    offer["wc_actual"] = -120000
    deal.check_offer(offer)
    offer["dr_balance"] = -1
    with pytest.raises(InputError, match="dr_balance"):
        deal.check_offer(offer)
    offer["dr_balance"] = 0
    offer["wc_actual"] = float("nan")
    with pytest.raises(InputError, match="wc_actual"):
        deal.check_offer(offer)


def test_missing_offer_key_named():
    offer = good_offer()
    del offer["legal"]
    with pytest.raises(InputError, match="legal"):
        deal.check_offer(offer)


def test_years_past_horizon_refused():
    offer = good_offer()
    offer["earnout_years"] = 6
    with pytest.raises(InputError, match="earnout_years"):
        deal.check_offer(offer)


def test_amount_needs_years():
    offer = good_offer()
    offer["note_years"] = 0
    with pytest.raises(InputError, match="note_years"):
        deal.check_offer(offer)


def test_unknown_enum_refused(simple_rules):
    offer = good_offer()
    offer["dr_treatment"] = "other"
    with pytest.raises(InputError, match="dr_treatment"):
        deal.check_offer(offer)
    facts = good_facts()
    facts["formation"] = "llc"
    with pytest.raises(InputError, match="formation"):
        deal.check_facts(facts, simple_rules)


def test_ownership_range(simple_rules):
    facts = good_facts()
    facts["ownership_pct"] = 0
    with pytest.raises(InputError, match="ownership_pct"):
        deal.check_facts(facts, simple_rules)


def test_dates(simple_rules):
    facts = good_facts()
    facts["acquired"] = "2028-01-01"
    with pytest.raises(InputError, match="acquired"):
        deal.check_facts(facts, simple_rules)
    facts["acquired"] = "not a date"
    with pytest.raises(InputError, match="acquired"):
        deal.check_facts(facts, simple_rules)


def test_unknown_state_refused(simple_rules):
    facts = good_facts()
    facts["state"] = "ZZ"
    with pytest.raises(InputError, match="state"):
        deal.check_facts(facts, simple_rules)


def test_null_state_rate_needs_override(simple_rules):
    facts = good_facts()
    facts["state"] = "CC"
    with pytest.raises(InputError, match="state"):
        deal.check_facts(facts, simple_rules)
    facts["overrides"]["state_rate"] = 0.05
    deal.check_facts(facts, simple_rules)


def test_non_us_needs_all_overrides(simple_rules):
    facts = good_facts()
    facts["country"] = "CA"
    facts["state"] = ""
    with pytest.raises(InputError, match="overrides"):
        deal.check_facts(facts, simple_rules)
    facts["overrides"] = {"federal_cg_rate": 0.2, "state_rate": 0.05, "ordinary_rate": 0.3}
    deal.check_facts(facts, simple_rules)


def test_case_rules():
    offer = good_offer()
    before = copy.deepcopy(offer)
    worst = deal.case_offer(offer, "worst")
    likely = deal.case_offer(offer, "likely")
    best = deal.case_offer(offer, "best")
    keys = ("release_pct", "earnout_pct", "retention_pct")
    assert tuple(worst[k] for k in keys) == (0, 0, 0)
    assert tuple(likely[k] for k in keys) == (0.8, 0.5, 1)
    assert tuple(best[k] for k in keys) == (1, 1, 1)
    assert offer == before
    assert "release_pct" not in offer
    with pytest.raises(InputError):
        deal.case_offer(offer, "median")


def test_holding_years():
    facts = good_facts()
    facts["acquired"] = "2020-03-31"
    facts["close_date"] = "2027-03-31"
    assert deal.holding_years(facts) == pytest.approx(2556 / 365.25)


def test_state_round_trip(tmp_path):
    state = {"version": 1, "stage": 1, "facts": good_facts(), "offers": [good_offer()], "approvals": {}}
    path = deal.save_state(state, tmp_path / "progress.json")
    assert deal.load_state(path) == state
    assert b"\r\n" not in path.read_bytes()


@pytest.mark.parametrize("value", ["US", "us", " USA ", "usa", "United States", "united states",
                                   "U.S.", "u.s.", "  US  "])
def test_country_aliases_count_as_us(value):
    assert deal.normalize_country(value) == "US"
    assert deal.is_us({"country": value}) is True


@pytest.mark.parametrize("value", ["Canada", " Canada ", "CA", "UK", "Mexico"])
def test_other_countries_are_not_us(value):
    assert deal.normalize_country(value) == value.strip()
    assert deal.is_us({"country": value}) is False


def test_us_alias_takes_the_us_path(simple_rules):
    facts = good_facts()
    facts["country"] = "usa"
    before = copy.deepcopy(facts)
    deal.check_facts(facts, simple_rules)
    assert facts == before
    facts["state"] = "ZZ"
    with pytest.raises(InputError, match="state"):
        deal.check_facts(facts, simple_rules)


@pytest.mark.parametrize("acquired", ["2026-08-31", "2026-03-31", "2024-03-31"])
def test_short_hold_needs_a_capital_gain_rate(simple_rules, acquired):
    """I1: the tool estimates long-term gain only (held more than 1 year at closing)."""
    facts = good_facts()
    facts["acquired"], facts["close_date"] = acquired, "2027-03-31"
    if acquired == "2024-03-31":
        deal.check_facts(facts, simple_rules)
        return
    with pytest.raises(InputError, match="long-term gain only"):
        deal.check_facts(facts, simple_rules)
    facts["overrides"]["federal_cg_rate"] = 0.37
    # P-3: the state tax also needs a short-term rate, so the federal rate alone is not enough.
    with pytest.raises(InputError, match="overrides.state_rate") as error:
        deal.check_facts(facts, simple_rules)
    assert "overrides.federal_cg_rate" in str(error.value)
    facts["overrides"]["state_rate"] = 0.06
    deal.check_facts(facts, simple_rules)
    facts["overrides"]["federal_cg_rate"] = None
    with pytest.raises(InputError, match="overrides.federal_cg_rate"):
        deal.check_facts(facts, simple_rules)


def test_short_hold_message_is_plain():
    """P-3: the message names both rates in sentences of 20 words or fewer."""
    facts = good_facts()
    facts["acquired"], facts["close_date"] = "2026-08-31", "2027-03-31"
    with pytest.raises(InputError) as error:
        deal.check_facts(facts, {"states": {}})
    text = str(error.value)
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        assert len(sentence.split()) <= 20, sentence
    assert "federal capital gain rate" in text and "state rate" in text


def test_long_term_needs_more_than_1_year():
    assert deal.long_term({"acquired": "2026-03-31", "close_date": "2027-03-31"}) is False
    assert deal.long_term({"acquired": "2026-03-31", "close_date": "2027-04-01"}) is True
    assert deal.long_term({"acquired": "2024-02-29", "close_date": "2025-02-28"}) is False
    assert deal.long_term({"acquired": "2024-02-29", "close_date": "2025-03-01"}) is True
