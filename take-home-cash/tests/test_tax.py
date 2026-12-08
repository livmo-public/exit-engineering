import copy

import pytest

import tax
from deal import InputError


def qsbs_facts(**changes):
    facts = {
        "formation": "c_corp",
        "sale_type": "stock",
        "country": "US",
        "state": "AA",
        "acquired": "2015-01-01",
        "close_date": "2027-01-01",
        "qsbs": {"original_issuance": True, "gross_assets_ok": True, "qualified_business": True},
        "overrides": {"federal_cg_rate": None, "state_rate": None, "ordinary_rate": None},
    }
    facts.update(changes)
    return facts


def test_bracket_tax():
    assert tax.bracket_tax(150000, [[0, 0.1], [100000, 0.3]]) == pytest.approx(25000)


def test_cg_stacks_on_income(simple_rules):
    assert tax.federal_cg(50000, 0, 80000, "single", simple_rules) == pytest.approx(6000)


def test_rate28_added(simple_rules):
    assert tax.federal_cg(0, 100000, 0, "single", simple_rules) == pytest.approx(28000)


def test_federal_ordinary_stacks(simple_rules):
    # 90,000 to 130,000: 10,000 at 10% plus 30,000 at 30%.
    assert tax.federal_ordinary(40000, 90000, "single", simple_rules) == pytest.approx(10000)


def test_niit_threshold(simple_rules):
    assert tax.niit(100000, 250000, "single", simple_rules) == pytest.approx(0.038 * 50000)


def test_niit_capped_by_nii(simple_rules):
    assert tax.niit(10000, 500000, "single", simple_rules) == pytest.approx(380)


def test_niit_below_threshold_is_zero(simple_rules):
    assert tax.niit(100000, 150000, "single", simple_rules) == 0


def test_qsbs_old_window_full(simple_rules):
    assert tax.qsbs_percent(qsbs_facts(), simple_rules) == (1.0, 10000000)


def test_qsbs_new_window_partial(simple_rules):
    facts = qsbs_facts(acquired="2025-08-01", close_date="2029-01-01")
    assert tax.qsbs_percent(facts, simple_rules) == (0.5, 15000000)
    facts = qsbs_facts(acquired="2025-08-01", close_date="2028-06-01")
    assert tax.qsbs_percent(facts, simple_rules) == (0.0, 0.0)


def test_qsbs_needs_stock_sale_and_c_corp(simple_rules):
    assert tax.qsbs_percent(qsbs_facts(sale_type="asset"), simple_rules) == (0.0, 0.0)
    assert tax.qsbs_percent(qsbs_facts(formation="s_corp"), simple_rules) == (0.0, 0.0)


def test_qsbs_needs_all_three_flags(simple_rules):
    for key in ("original_issuance", "gross_assets_ok", "qualified_business"):
        flags = {"original_issuance": True, "gross_assets_ok": True, "qualified_business": True}
        flags[key] = False
        assert tax.qsbs_percent(qsbs_facts(qsbs=flags), simple_rules) == (0.0, 0.0)


def test_qsbs_before_first_window(simple_rules):
    facts = qsbs_facts(acquired="2009-01-01")
    assert tax.qsbs_percent(facts, simple_rules) == (0.0, 0.0)


def test_state_cg_only_exemption(simple_rules):
    bb = simple_rules["states"]["BB"]
    result = tax.state_tax(400000, 0, 0, 250000, bb)
    assert result == (pytest.approx(0.07 * 150000), 0)


def test_state_exemption_partly_used(simple_rules):
    bb = simple_rules["states"]["BB"]
    result = tax.state_tax(100000, 0, 0, 250000, bb)
    assert result == (0, 150000)


def test_state_surtax_on_capital_gains(simple_rules):
    bb = simple_rules["states"]["BB"]
    result, _ = tax.state_tax(1500000, 0, 0, 0, bb)
    assert result == pytest.approx(0.07 * 1500000 + 0.029 * 500000)


def test_state_flat_rate_on_income_and_gain(simple_rules):
    aa = simple_rules["states"]["AA"]
    result = tax.state_tax(100000, 50000, 0, 0, aa)
    assert result == (pytest.approx(0.05 * 150000), 0)


def test_state_income_surtax_stacks_on_other(simple_rules):
    row = dict(simple_rules["states"]["AA"], surtax_rate=0.02, surtax_threshold=100000)
    result, _ = tax.state_tax(60000, 0, 80000, 0, row)
    # base 60,000 on top of 80,000 other: 40,000 lies above the threshold.
    assert result == pytest.approx(0.05 * 60000 + 0.02 * 40000)


def test_state_null_rate_raises(simple_rules):
    with pytest.raises(InputError):
        tax.state_tax(1000, 0, 0, 0, simple_rules["states"]["CC"])


def test_override_row(simple_rules):
    facts = qsbs_facts(state="AA")
    facts["overrides"]["state_rate"] = 0.05
    row = tax.state_rules_for(facts, simple_rules)
    assert row["rate"] == 0.05
    assert row["cg_share"] == 1.0
    assert row["surtax_rate"] == 0
    assert row["cg_only_rate"] == 0
    assert row["cg_only_exemption"] == 0
    assert row["surtax_threshold"] == 0
    assert row["surtax_base"] == "income"
    assert row["qsbs_conforms"] is False
    assert row["corporate_rate"] == 0.05


def test_override_row_unknown_state_has_zero_corporate(simple_rules):
    facts = qsbs_facts(state="ZZ", country="MX")
    facts["overrides"]["state_rate"] = 0.1
    assert tax.state_rules_for(facts, simple_rules)["corporate_rate"] == 0


def test_state_row_is_a_copy(simple_rules):
    row = tax.state_rules_for(qsbs_facts(state="BB"), simple_rules)
    row["rate"] = 0.99
    assert simple_rules["states"]["BB"]["rate"] == 0.0


def test_unknown_state_without_override_raises(simple_rules):
    with pytest.raises(InputError):
        tax.state_rules_for(qsbs_facts(state="ZZ"), simple_rules)


def test_functions_do_not_change_inputs(simple_rules):
    before = copy.deepcopy(simple_rules)
    facts = qsbs_facts()
    facts_before = copy.deepcopy(facts)
    tax.federal_cg(10, 10, 10, "single", simple_rules)
    tax.qsbs_percent(facts, simple_rules)
    tax.state_rules_for(facts, simple_rules)
    assert simple_rules == before
    assert facts == facts_before


def test_negative_inputs_give_zero_tax(simple_rules):
    bb = simple_rules["states"]["BB"]
    assert tax.bracket_tax(-5, [[0, 0.1]]) == 0
    assert tax.federal_ordinary(-100, 50000, "single", simple_rules) == 0
    assert tax.federal_cg(-100, -100, 50000, "single", simple_rules) == 0
    assert tax.niit(-100, 500000, "single", simple_rules) == 0
    assert tax.niit(100, -500000, "single", simple_rules) == 0
    assert tax.state_tax(-100, -100, -100, 0, bb) == (0, 0)
    assert tax.state_tax(-100, 0, 0, 250000, bb) == (0, 250000)


def test_load_rules(tmp_path):
    path = tmp_path / "rules.json"
    path.write_text('{"tax_year": 2026}', encoding="utf-8")
    assert tax.load_rules(path) == {"tax_year": 2026}


@pytest.mark.parametrize("country", ["Canada", "CA", "UK"])
def test_qsbs_only_in_the_us(simple_rules, country):
    facts = qsbs_facts(country=country)
    assert tax.qsbs_percent(facts, simple_rules) == tax.NO_QSBS


@pytest.mark.parametrize("country", ["usa", " United States ", "U.S."])
def test_qsbs_us_aliases(simple_rules, country):
    assert tax.qsbs_percent(qsbs_facts(country=country), simple_rules) == (1.0, 10000000)


def test_normal_gain_stacks_on_the_28_percent_gain(simple_rules):
    """M2: IRC 1(h)(1): the normal gain stacks on ordinary income plus the 28% gain."""
    # Normal gain from 60,000 to 110,000: 10,000 above the 100,000 bound at 20%.
    got = tax.federal_cg(50000, 60000, 0, "single", simple_rules)
    assert got == pytest.approx(0.2 * 10000 + 0.28 * 60000)
