import copy
import json
from pathlib import Path

import pytest

import engine
from deal import InputError

FIXTURES = Path(__file__).parent / "fixtures"
REAL_RULES = Path(__file__).parent.parent / "skill" / "data" / "tax_rules.json"
CENTS = 0.01


def approx(value):
    return pytest.approx(value, abs=CENTS)


def load_sample():
    """Return (facts, offer, business) from the sample state file."""
    with open(FIXTURES / "sample_state.json", encoding="utf-8") as handle:
        state = json.load(handle)
    return state["facts"], state["offers"][0], state["business"]


def simple_sample():
    """The sample with state AA and fixed owner rates: 20% federal capital gain, 5% state."""
    facts, offer, business = load_sample()
    facts["state"] = "AA"
    facts["overrides"]["federal_cg_rate"] = 0.20
    facts["overrides"]["state_rate"] = 0.05
    return facts, offer, business


def plain_facts(**changes):
    """S corp owner in state AA with no overrides and no other income."""
    facts, _, _ = load_sample()
    facts["state"] = "AA"
    facts["other_income"] = 0
    facts["overrides"] = {"federal_cg_rate": None, "state_rate": None, "ordinary_rate": None}
    facts.update(changes)
    return facts


def cash_offer(amount, **changes):
    """An all-cash offer with no adjustments and no costs."""
    _, offer, _ = load_sample()
    offer.update({
        "price": amount, "cash_at_close": amount, "holdback_amount": 0, "earnout_max": 0,
        "earnout_years": 0, "wc_peg": 0, "wc_actual": 0, "dr_balance": 0, "dr_treatment": "none",
        "fee_rate": 0, "legal": 0, "accounting": 0,
    })
    offer.update(changes)
    return offer


def total(result, line):
    return sum(year[line] for year in result.years)


def test_sample_matches_newsletter():
    with open(REAL_RULES, encoding="utf-8") as handle:
        rules = json.load(handle)
    facts, offer, _ = load_sample()
    result = engine.evaluate(offer, facts, rules)
    assert result.closing_cash == approx(2300000)
    assert result.years[0]["fees"] == approx(300000)
    assert result.years[0]["tax"] == approx(600000)
    results = engine.cases(offer, facts, rules)
    assert results["worst"].total_cash == approx(2300000)
    assert results["likely"].total_cash == approx(3012500)
    assert results["best"].total_cash == approx(3368750)


def test_sample_math_with_simple_rules(simple_rules):
    facts, offer, _ = simple_sample()
    result = engine.evaluate(offer, facts, simple_rules)
    assert result.closing_cash == approx(2300000)
    assert result.years[0]["fees"] == approx(300000)
    assert result.years[0]["gain"] == approx(2400000)
    assert result.years[0]["tax"] == approx(600000)
    results = engine.cases(offer, facts, simple_rules)
    assert set(results) == {"worst", "likely", "best"}
    assert results["worst"].total_cash == approx(2300000)
    assert results["likely"].total_cash == approx(3012500)
    assert results["best"].total_cash == approx(3368750)


def test_niit_gate_on_brackets(simple_rules):
    facts, offer, _ = simple_sample()
    facts["overrides"]["federal_cg_rate"] = None
    result = engine.evaluate(offer, facts, simple_rules)
    assert result.years[0]["fed_cg"] == approx(480000)
    assert result.years[0]["niit"] == approx(0)
    assert result.years[0]["tax"] == approx(600000)
    facts["material_participation"] = False
    passive = engine.evaluate(offer, facts, simple_rules)
    assert passive.years[0]["niit"] == approx(0.038 * 2400000)


def test_years_carry_every_line(simple_rules):
    facts, offer, _ = simple_sample()
    result = engine.evaluate(offer, facts, simple_rules)
    assert len(result.years) == 6
    for year in result.years:
        assert tuple(year) == engine.YEAR_LINES
    assert result.total_tax == approx(total(result, "tax"))
    assert result.total_fees == approx(total(result, "fees"))
    assert result.total_cash == approx(total(result, "cash"))


def test_basis_carries_forward(simple_rules):
    facts, offer, _ = simple_sample()
    base = engine.evaluate(offer, facts, simple_rules, case="best")
    facts["basis"] = 4000000
    result = engine.evaluate(offer, facts, simple_rules, case="best")
    assert result.years[0]["owner_sale"] == approx(2900000)
    assert result.years[0]["gain"] == approx(0)
    assert base.years[1]["gain"] == approx(1425000)
    assert base.years[1]["gain"] - result.years[1]["gain"] == approx(1100000)


def test_no_negative_tax(simple_rules):
    facts, offer, _ = simple_sample()
    offer["debt_payoff"] = 4000000
    result = engine.evaluate(offer, facts, simple_rules, case="best")
    assert result.years[0]["proceeds"] == approx(-800000)
    for year in result.years:
        for line in ("tax", "fed_ord", "fed_cg", "niit", "state", "gain"):
            assert year[line] >= 0
    # The negative year 0 uses no basis, so all 500,000 of basis reduces year 1.
    assert result.years[1]["gain"] == approx(1425000 - 500000)


def test_c_corp_asset_double_tax(simple_rules):
    facts, offer, _ = simple_sample()
    facts["formation"] = "c_corp"
    facts["sale_type"] = "asset"
    asset = engine.evaluate(offer, facts, simple_rules)
    facts["sale_type"] = "stock"
    stock = engine.evaluate(offer, facts, simple_rules)
    # Corporate rate 21% federal plus 5% for state AA on a 2,900,000 corporate gain.
    assert asset.years[0]["corp_tax"] == approx(2900000 * 0.26)
    assert asset.years[0]["corp_tax"] > 0
    assert asset.total_cash < stock.total_cash
    assert any("two levels of tax" in flag for flag in asset.flags)


def test_c_corp_asset_needs_state_corporate_rate(simple_rules):
    facts, offer, _ = simple_sample()
    facts["state"] = "CC"
    engine.evaluate(offer, facts, simple_rules)
    facts["formation"] = "c_corp"
    facts["sale_type"] = "asset"
    with pytest.raises(InputError, match="CC"):
        engine.evaluate(offer, facts, simple_rules)


def test_qsbs_cap(simple_rules):
    facts = plain_facts(formation="c_corp", basis=100000)
    facts["qsbs"] = {"original_issuance": True, "gross_assets_ok": True, "qualified_business": True}
    offer = cash_offer(12100000)
    result = engine.evaluate(offer, facts, simple_rules)
    assert total(result, "gain") == approx(12000000)
    assert total(result, "excl") == approx(10000000)
    assert total(result, "normal") == approx(2000000)
    assert total(result, "rate28") == approx(0)
    assert any("QSBS" in flag for flag in result.flags)


def test_dr_counted_once(simple_rules):
    facts, offer, _ = simple_sample()
    expected = {"debt": -300000, "working_capital": -100000, "none": -100000}
    for treatment, adj in expected.items():
        changed = dict(offer, dr_treatment=treatment)
        result = engine.evaluate(changed, facts, simple_rules)
        assert result.years[0]["adj"] == approx(adj)
        assert all(year["adj"] == 0 for year in result.years[1:])
    base = engine.evaluate(offer, facts, simple_rules)
    new_offer, new_facts = engine.apply_term("dr_not_debt", offer, facts)
    term = engine.evaluate(new_offer, new_facts, simple_rules)
    assert term.years[0]["proceeds"] - base.years[0]["proceeds"] == approx(200000)


def test_term_effects_sorted_and_sample_dr(simple_rules):
    facts, offer, _ = simple_sample()
    effects = engine.term_effects(offer, facts, simple_rules)
    totals = [effect.total_delta for effect in effects]
    assert totals == sorted(totals, reverse=True)
    ids = {effect.id for effect in effects}
    assert ids == {
        "stock_to_asset", "holdback_half", "earnout_half_to_cash", "dr_not_debt",
        "peg_to_actual", "fee_cash_only",
    }
    by_id = {effect.id: effect for effect in effects}
    assert by_id["dr_not_debt"].closing_delta == approx(150000)
    assert by_id["peg_to_actual"].closing_delta == approx(75000)
    assert by_id["fee_cash_only"].total_delta == approx(37500)
    base = engine.evaluate(offer, facts, simple_rules)
    new_offer, new_facts = engine.apply_term("peg_to_actual", offer, facts)
    term = engine.evaluate(new_offer, new_facts, simple_rules)
    assert term.years[0]["proceeds"] - base.years[0]["proceeds"] == approx(100000)


def test_apply_term_does_not_change_inputs():
    facts, offer, _ = simple_sample()
    facts["formation"] = "c_corp"
    facts_before, offer_before = copy.deepcopy(facts), copy.deepcopy(offer)
    for term_id, _ in engine.TERM_CHANGES:
        new_offer, new_facts = engine.apply_term(term_id, offer, facts)
        assert new_offer["price"] == offer["price"]
    assert facts == facts_before
    assert offer == offer_before
    _, qsbs_facts = engine.apply_term("qsbs_met", offer, facts)
    assert all(qsbs_facts["qsbs"].values())
    assert not any(facts["qsbs"].values())
    with pytest.raises(InputError):
        engine.apply_term("no_such_term", offer, facts)


def test_qsbs_term_only_for_c_corp_stock(simple_rules):
    facts, offer, _ = simple_sample()
    facts["formation"] = "c_corp"
    ids = {effect.id for effect in engine.term_effects(offer, facts, simple_rules)}
    assert "qsbs_met" in ids
    facts["sale_type"] = "asset"
    ids = {effect.id for effect in engine.term_effects(offer, facts, simple_rules)}
    assert "qsbs_met" not in ids
    assert "asset_to_stock" in ids
    assert "stock_to_asset" not in ids


def test_term_effects_skip_term_without_data(simple_rules):
    facts, offer, _ = simple_sample()
    facts["formation"] = "c_corp"
    facts["state"] = "CC"
    new_offer, new_facts = engine.apply_term("stock_to_asset", offer, facts)
    with pytest.raises(InputError, match="CC"):
        engine.evaluate(new_offer, new_facts, simple_rules)
    ids = {effect.id for effect in engine.term_effects(offer, facts, simple_rules)}
    assert "stock_to_asset" not in ids
    assert {"qsbs_met", "dr_not_debt", "peg_to_actual"} <= ids


def test_rollover_and_cash_kept_outside_totals(simple_rules):
    facts, offer, _ = simple_sample()
    base = engine.evaluate(offer, facts, simple_rules)
    changed = dict(offer, price=5500000, rollover_value=500000, cash_kept=100000)
    result = engine.evaluate(changed, facts, simple_rules)
    assert result.closing_cash == approx(base.closing_cash)
    assert result.total_cash == approx(base.total_cash)
    assert result.rollover_value == approx(500000)
    assert result.cash_kept == approx(100000)
    assert any("Rollover" in flag for flag in result.flags)
    facts["ownership_pct"] = 0.5
    half = engine.evaluate(changed, facts, simple_rules)
    assert half.rollover_value == approx(250000)
    assert half.cash_kept == approx(50000)


def test_note_interest_and_holdback_year(simple_rules):
    facts = plain_facts(ownership_pct=0.5, basis=0)
    offer = cash_offer(
        2500000, cash_at_close=1000000, note_amount=1000000, note_years=2, note_rate=0.1,
        holdback_amount=500000, holdback_months=18, note_after_bank=True,
    )
    result = engine.evaluate(offer, facts, simple_rules, case="best")
    assert [year["interest"] for year in result.years] == [
        approx(0), approx(100000), approx(50000), approx(0), approx(0), approx(0)]
    assert result.years[1]["ordinary"] == approx(50000)
    assert result.years[1]["gross"] == approx(500000)
    assert result.years[2]["gross"] == approx(1000000)
    assert result.years[0]["owner_sale"] == approx(500000)
    assert any("after the bank loan" in flag for flag in result.flags)


def test_part_owner_sample(simple_rules):
    facts, offer, _ = simple_sample()
    facts["ownership_pct"] = 0.5
    result = engine.evaluate(offer, facts, simple_rules)
    assert result.years[0]["fees"] == approx(300000)
    assert result.years[0]["owner_sale"] == approx(1450000)
    assert result.years[0]["gain"] == approx(950000)
    assert result.closing_cash == approx(1450000 - 0.25 * 950000)


def test_flags(simple_rules):
    facts, offer, _ = simple_sample()
    facts["c_to_s_recent"] = True
    result = engine.evaluate(offer, facts, simple_rules)
    assert any("C to S" in flag for flag in result.flags)
    assert any("Owner rate" in flag for flag in result.flags)
    plain = engine.evaluate(offer, plain_facts(), simple_rules)
    assert plain.flags == ()


def test_keep_number_pass_through(simple_rules):
    facts = plain_facts()
    _, offer, _ = load_sample()
    business = {"is_saas": True, "ttm_revenue": 400000, "ttm_ebitda": 100000,
                "growth_rate": 0.0, "include_exit_value": False}
    keep = engine.keep_number(business, offer, facts, simple_rules)
    assert len(keep.profit_after_tax) == 5
    for value in keep.profit_after_tax:
        assert value == approx(100000 - 10000 - 5000)
    assert keep.total == approx(5 * 85000)
    assert keep.exit_value_after_tax is None
    half = engine.keep_number(business, offer, dict(facts, ownership_pct=0.5), simple_rules)
    # Owner share 50,000: 10% federal and 5% state.
    for value in half.profit_after_tax:
        assert value == approx(50000 - 5000 - 2500)


def test_keep_number_c_corp(simple_rules):
    facts = plain_facts(formation="c_corp")
    _, offer, _ = load_sample()
    business = {"is_saas": True, "ttm_revenue": 400000, "ttm_ebitda": 100000,
                "growth_rate": 0.0, "include_exit_value": False}
    keep = engine.keep_number(business, offer, facts, simple_rules)
    # 26% corporate tax, then a 74,000 dividend: 0% federal bracket, no NIIT, 5% state.
    for value in keep.profit_after_tax:
        assert value == approx(74000 - 3700)
    half = engine.keep_number(business, offer, dict(facts, ownership_pct=0.5), simple_rules)
    # Owner share 50,000: 13,000 corporate tax, then a 37,000 dividend at 5% state.
    for value in half.profit_after_tax:
        assert value == approx(37000 - 1850)


def test_keep_number_exit_value(simple_rules):
    facts, offer, _ = simple_sample()
    business = {"is_saas": True, "ttm_revenue": 4000000, "ttm_ebitda": 1000000,
                "growth_rate": 0.0, "include_exit_value": True}
    keep = engine.keep_number(business, offer, facts, simple_rules)
    # 5x multiple on 1,000,000 gives 5,000,000; gain 4,500,000 at 25%.
    assert keep.exit_value_after_tax == approx(5000000 - 0.25 * 4500000)
    business["ttm_ebitda"] = 0
    assert engine.keep_number(business, offer, facts, simple_rules).exit_value_after_tax is None


def canada_c_corp():
    """The sample offer for a Canadian C corp owner who answered yes to the 3 QSBS questions."""
    facts, offer, _ = load_sample()
    facts.update(formation="c_corp", country="Canada", state="NA")
    facts["qsbs"] = {"original_issuance": True, "gross_assets_ok": True, "qualified_business": True}
    facts["overrides"] = {"federal_cg_rate": 0.20, "state_rate": 0.05, "ordinary_rate": 0.30}
    return facts, offer


def test_no_qsbs_outside_the_us():
    """Probe C1: a non-US owner gets no QSBS exclusion and no QSBS term."""
    with open(REAL_RULES, encoding="utf-8") as handle:
        rules = json.load(handle)
    facts, offer = canada_c_corp()
    result = engine.evaluate(offer, facts, rules)
    assert result.closing_cash == approx(2300000)
    assert result.years[0]["excl"] == approx(0)
    assert engine.FLAG_QSBS not in result.flags
    ids = {effect.id for effect in engine.term_effects(offer, facts, rules)}
    assert "qsbs_met" not in ids


def test_seven_month_hold(simple_rules):
    """I1: a 7-month hold needs an owner capital gain rate from a tax advisor."""
    facts, offer, _ = load_sample()
    facts["state"] = "AA"
    facts["acquired"], facts["close_date"] = "2026-08-31", "2027-03-31"
    with pytest.raises(InputError, match="tax advisor"):
        engine.evaluate(offer, facts, simple_rules)
    facts["overrides"]["federal_cg_rate"] = 0.37
    result = engine.evaluate(offer, facts, simple_rules)
    assert result.years[0]["fed_cg"] == approx(0.37 * result.years[0]["cg"])


def test_partial_qsbs_above_the_cap_stacks(simple_rules):
    """M2: a 50% QSBS window and a gain above the 15,000,000 cap."""
    facts = plain_facts(formation="c_corp", acquired="2025-08-01", close_date="2029-01-01",
                        basis=0)
    facts["qsbs"] = {"original_issuance": True, "gross_assets_ok": True, "qualified_business": True}
    result = engine.evaluate(cash_offer(20000000), facts, simple_rules)
    year = result.years[0]
    assert year["excl"] == approx(7500000)
    assert year["rate28"] == approx(7500000)
    assert year["normal"] == approx(5000000)
    # The 28% gain fills the 0% band, so all of the normal gain takes 20%.
    assert year["fed_cg"] == approx(0.28 * 7500000 + 0.2 * 5000000)


def test_wisconsin_deduction_applies():
    """I3 probe: Wisconsin taxes 70% of the long-term gain (30% deduction)."""
    with open(REAL_RULES, encoding="utf-8") as handle:
        rules = json.load(handle)
    facts = plain_facts(state="WI", basis=0)
    year = engine.evaluate(cash_offer(1000000), facts, rules).years[0]
    assert year["state"] == approx(0.0765 * 0.7 * 1000000)


def test_arkansas_taxes_half_of_the_gain():
    """P-4b: Arkansas taxes 50% of the net capital gain."""
    facts = plain_facts(state="AR", basis=0)
    year = engine.evaluate(cash_offer(1000000), facts, _real_rules()).years[0]
    assert year["state"] == approx(0.037 * 0.5 * 1000000)


@pytest.mark.parametrize("acquired, share", [
    ("2010-06-01", 1.0), ("2011-12-31", 1.0), ("2012-01-01", 0.75), ("2015-06-01", 0.75)])
def test_arizona_deduction_needs_assets_acquired_after_2011(acquired, share):
    """P-4c: the Arizona 25% subtraction applies only to assets acquired after 2011-12-31."""
    facts = plain_facts(state="AZ", basis=0, acquired=acquired)
    year = engine.evaluate(cash_offer(1000000), facts, _real_rules()).years[0]
    assert year["state"] == approx(0.025 * share * 1000000)


def _real_rules():
    with open(REAL_RULES, encoding="utf-8") as handle:
        return json.load(handle)


def test_state_note_flag():
    """I3 and P-2: the state note flag shows the owner_note, not the research note."""
    rules = _real_rules()
    facts = plain_facts(state="WI")
    flags = engine.evaluate(cash_offer(1000000), facts, rules).flags
    note = rules["states"]["WI"]["owner_note"]
    assert note and note != rules["states"]["WI"]["note"]
    assert engine.FLAG_STATE_NOTE + note + " " + engine.TAX_LABEL in flags
    assert not any(rules["states"]["WI"]["note"] in flag for flag in flags)
    # AK has a research note and an empty owner_note: no flag.
    for code in ("CA", "AK"):
        flags = engine.evaluate(cash_offer(1000000), plain_facts(state=code), rules).flags
        assert not any(flag.startswith(engine.FLAG_STATE_NOTE) for flag in flags), code


def test_state_rate_override_note_flag():
    """P-2: with an owner state rate, the flag shows the override note."""
    facts = plain_facts(state="NY")
    facts["overrides"]["state_rate"] = 0.05
    flags = engine.evaluate(cash_offer(1000000), facts, _real_rules()).flags
    import tax
    assert engine.FLAG_STATE_NOTE + tax.OVERRIDE_NOTE + " " + engine.TAX_LABEL in flags


def _qsbs_owner(state):
    facts = plain_facts(state=state, formation="c_corp", acquired="2015-01-01")
    facts["qsbs"] = {"original_issuance": True, "gross_assets_ok": True, "qualified_business": True}
    return facts


@pytest.mark.parametrize("state, shown", [("NY", True), ("WA", True), ("NJ", False), ("TX", False)])
def test_state_qsbs_flag(state, shown):
    """I3: QSBS applies federally, and the state does not follow QSBS or is not confirmed."""
    flags = engine.evaluate(cash_offer(1000000), _qsbs_owner(state), _real_rules()).flags
    assert (engine.FLAG_STATE_QSBS in flags) is shown
    assert "Your state may tax the gain that the federal QSBS rule excludes." in engine.FLAG_STATE_QSBS


def test_no_state_qsbs_flag_without_qsbs():
    facts = plain_facts(state="NY")
    assert engine.FLAG_STATE_QSBS not in engine.evaluate(cash_offer(1000000), facts, _real_rules()).flags


@pytest.mark.parametrize("formation, participates, shown", [
    ("c_corp", True, True), ("s_corp", False, True), ("s_corp", True, False)])
def test_override_niit_flag(formation, participates, shown):
    """I4: with a federal capital gain override, the tool adds no NIIT, so a flag says so."""
    facts = plain_facts(state="TX", formation=formation, material_participation=participates)
    facts["overrides"]["federal_cg_rate"] = 0.2
    result = engine.evaluate(cash_offer(1000000), facts, _real_rules())
    assert result.years[0]["niit"] == 0
    assert (engine.FLAG_OVERRIDE_NIIT in result.flags) is shown
    assert "3.8%" in engine.FLAG_OVERRIDE_NIIT
    facts["overrides"]["federal_cg_rate"] = None
    assert engine.FLAG_OVERRIDE_NIIT not in engine.evaluate(cash_offer(1000000), facts, _real_rules()).flags


@pytest.mark.parametrize("name", ["FLAG_C_CORP_ASSET", "FLAG_QSBS", "FLAG_C_TO_S", "FLAG_ROLLOVER",
                                  "FLAG_OVERRIDE", "FLAG_OVERRIDE_NIIT", "FLAG_STATE_QSBS"])
def test_tax_flags_carry_the_tax_label(name):
    """Every flag that states a tax effect ends with the tax label."""
    assert getattr(engine, name).endswith(" " + engine.TAX_LABEL), name


def test_note_after_bank_flag_has_no_tax_label():
    """The seller note flag is about payment risk, not tax."""
    assert engine.TAX_LABEL not in engine.FLAG_NOTE_AFTER_BANK


def test_override_flag_carries_the_tax_label():
    """P-4a: the owner rate override flag ends with the tax label."""
    assert engine.FLAG_OVERRIDE.endswith(" " + engine.TAX_LABEL)
    facts = plain_facts(state="TX")
    facts["overrides"]["state_rate"] = 0.05
    flags = engine.evaluate(cash_offer(1000000), facts, _real_rules()).flags
    assert engine.FLAG_OVERRIDE in flags


def test_no_override_niit_flag_outside_the_us():
    facts, offer = canada_c_corp()
    assert engine.FLAG_OVERRIDE_NIIT not in engine.evaluate(offer, facts, _real_rules()).flags


def test_sample_asset_sale_term_is_not_zero():
    """I2: the sample carries an ordinary part, so the asset-sale term shows its cost."""
    facts, offer, _ = load_sample()
    assert offer["ordinary_part"] == 40000
    effects = {effect.id: effect for effect in engine.term_effects(offer, facts, _real_rules())}
    assert effects["stock_to_asset"].closing_delta < 0
    assert effects["stock_to_asset"].total_delta < 0
