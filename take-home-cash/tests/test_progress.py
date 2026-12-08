import copy
import json
from pathlib import Path

import pytest

import deal
import engine
import estimates
import progress

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "skill" / "data"
FIXTURES = Path(__file__).parent / "fixtures"
GATED = (1, 2, 3, 4, 5, 6)


def _sample():
    with open(FIXTURES / "sample_state.json", encoding="utf-8") as handle:
        return json.load(handle)


def _read(state, key):
    node = state
    for part in key.split("."):
        node = node[int(part)] if isinstance(node, list) else node[part]
    return node


def _approve_all(state):
    for key in progress.approval_keys(state):
        state = progress.approve(state, key, _read(state, key))
    return state


def _ready():
    """The sample state with every gate key set."""
    state = _approve_all(_sample())
    state = dict(state, start_shown=True, results_shown=True)
    for file_id in ("F1", "F2", "F3", "F4", "F5", "F6"):
        state = progress.set_file(state, file_id, "uploaded")
    return state


def _unapprove(state, key):
    approvals = {k: v for k, v in state["approvals"].items() if k != key}
    return dict(state, approvals=approvals)


def test_stages():
    assert progress.STAGES == (1, 2, 3, 4, 5, 6, 7)


def test_fact_keys_match_questions():
    questions = json.loads((DATA / "questions.json").read_text(encoding="utf-8"))
    keys = ["facts." + q["key"] for q in questions]
    assert sorted(keys) == sorted(progress.FACT_APPROVAL_KEYS)
    assert len(keys) == len(set(keys))
    assert keys[0] == "facts.country"
    tops = {key.split(".")[1] for key in progress.FACT_APPROVAL_KEYS}
    assert tops == set(deal.FACT_KEYS)


@pytest.mark.parametrize("stage", GATED)
def test_gate_false_on_empty_state(stage):
    assert progress.gate_passed(progress.new_state(), stage, DATA) is False
    assert progress.gate_passed({}, stage, DATA) is False


@pytest.mark.parametrize("stage", GATED)
def test_gate_true_on_sample_state(stage):
    assert progress.gate_passed(_ready(), stage, DATA) is True


def test_gate_7_has_no_items():
    assert progress.gate_checklist(progress.new_state(), 7, DATA) == []
    assert progress.gate_passed(progress.new_state(), 7, DATA) is True


def test_unknown_stage():
    with pytest.raises(ValueError):
        progress.gate_checklist(_ready(), 8, DATA)


def test_checklist_items_are_text_and_bool():
    for stage in progress.STAGES:
        for text, passed in progress.gate_checklist(_ready(), stage, DATA):
            assert isinstance(text, str) and text
            assert isinstance(passed, bool)


def test_approve_returns_new_dict():
    state = _sample()
    before = copy.deepcopy(state)
    new = progress.approve(state, "offers.0.price", 5000000)
    assert new is not state
    assert state == before
    assert new["approvals"]["offers.0.price"] == "approved"
    assert new["offers"][0]["price"] == 5000000


def test_approve_sets_nested_values_without_mutation():
    state = _sample()
    before = copy.deepcopy(state)
    new = progress.approve(state, "facts.qsbs.original_issuance", True)
    new = progress.approve(new, "offers.0.legal", 1)
    new = progress.approve(new, "business.growth_rate", 0.1)
    assert state == before
    assert new["facts"]["qsbs"]["original_issuance"] is True
    assert new["offers"][0]["legal"] == 1
    assert new["business"]["growth_rate"] == 0.1


def test_approve_accepts_none_for_an_override():
    new = progress.approve(_sample(), "facts.overrides.federal_cg_rate", None)
    assert new["facts"]["overrides"]["federal_cg_rate"] is None
    assert new["approvals"]["facts.overrides.federal_cg_rate"] == "approved"


@pytest.mark.parametrize("key", ["facts.nothing", "offers.3.price", "offers.0.nothing",
                                 "business.nothing", "other.price", "facts.qsbs.nothing"])
def test_approve_rejects_unknown_keys(key):
    with pytest.raises(ValueError):
        progress.approve(_sample(), key, 1)


def test_set_file_rejects_unknown_status():
    with pytest.raises(ValueError):
        progress.set_file(progress.new_state(), "F1", "partial")
    with pytest.raises(ValueError):
        progress.set_file(progress.new_state(), "F9", "uploaded")


def test_add_offer_returns_new_dict():
    state = progress.new_state()
    new = progress.add_offer(state, {"name": "Offer 1"})
    assert state["offers"] == []
    assert new["offers"] == [{"name": "Offer 1"}]


@pytest.mark.parametrize("key,stage", [
    ("facts.state", 2),
    ("offers.0.cash_at_close", 4),
    ("offers.0.wc_peg", 5),
    ("facts.filing_status", 5),
    ("business.ttm_ebitda", 5),
])
def test_one_missing_approval_fails_the_gate(key, stage):
    assert progress.gate_passed(_unapprove(_ready(), key), stage, DATA) is False


def test_stage_4_parts_only():
    state = _ready()
    state = _unapprove(state, "offers.0.wc_peg")
    assert progress.gate_passed(state, 4, DATA) is True


def test_unknown_basis_waits_for_stage_5():
    state = _ready()
    state = dict(state, facts=dict(state["facts"], basis=None))
    state = _unapprove(state, "facts.basis")
    assert progress.gate_passed(state, 2, DATA) is True
    assert progress.gate_passed(state, 5, DATA) is False


def test_non_c_corp_qsbs_must_be_false():
    state = progress.approve(_ready(), "facts.qsbs.original_issuance", True)
    assert progress.gate_passed(state, 2, DATA) is False


def test_c_corp_needs_qsbs_approvals():
    state = progress.approve(_ready(), "facts.formation", "c_corp")
    assert progress.gate_passed(state, 2, DATA) is True
    state = _unapprove(state, "facts.qsbs.gross_assets_ok")
    assert progress.gate_passed(state, 2, DATA) is False


def test_keep_number_not_used_without_ebitda():
    state = _ready()
    state = dict(state, business=dict(state["business"], ttm_ebitda=None))
    state = _unapprove(_unapprove(state, "business.ttm_ebitda"), "business.growth_rate")
    assert progress.keep_used(state) is False
    assert progress.gate_passed(state, 5, DATA) is True


def test_stage_3_needs_every_file():
    state = _ready()
    files = {k: v for k, v in state["files"].items() if k != "F4"}
    assert progress.gate_passed(dict(state, files=files), 3, DATA) is False
    state = progress.set_file(state, "F4", "not_applicable")
    assert progress.gate_passed(state, 3, DATA) is True


def test_stage_4_rejects_a_bad_offer():
    state = _ready()
    offer = dict(state["offers"][0], price=6000000)
    assert progress.gate_passed(dict(state, offers=[offer]), 4, DATA) is False
    assert progress.gate_passed(dict(state, offers=["bad"]), 4, DATA) is False


def test_pending_lists_open_keys():
    state = _unapprove(_ready(), "offers.0.legal")
    assert progress.pending(state) == ["offers.0.legal"]
    assert progress.pending(_ready()) == []


def _answer_facts(state, facts, basis_known):
    """Stage 2 in questions.json order. A non-C corp gets QSBS false without a question."""
    questions = json.loads((DATA / "questions.json").read_text(encoding="utf-8"))
    for question in questions:
        key = "facts." + question["key"]
        if key == "facts.basis" and not basis_known:
            continue
        if key.startswith("facts.qsbs.") and facts["formation"] != "c_corp":
            state = progress.approve(state, key, False)
            continue
        state = progress.approve(state, key, _read({"facts": facts}, key))
    return state


def _record_offer(state, target):
    """Stage 4 offer record: start values, the buyer's parts on top, add, then approve the parts."""
    structure = json.loads((DATA / "structure.json").read_text(encoding="utf-8"))
    offer = estimates.starting_offer(target["price"], structure)
    offer = dict(offer, name=target["name"], **{k: target[k] for k in progress.OFFER_PART_KEYS})
    deal.check_offer(offer)
    state = progress.add_offer(state, offer)
    index = len(state["offers"]) - 1
    for key in progress.OFFER_PART_KEYS:
        state = progress.approve(state, f"offers.{index}.{key}", offer[key])
    return state, index


@pytest.mark.parametrize("basis_known", [True, False])
@pytest.mark.parametrize("ebitda", [1000000, None])
def test_flow_from_new_state(basis_known, ebitda, rules):
    sample = _sample()
    state = dict(progress.new_state(), start_shown=True)
    assert progress.gate_passed(state, 1, DATA)

    state = _answer_facts(state, sample["facts"], basis_known)
    assert progress.gate_passed(state, 2, DATA)
    assert ("facts.basis" in progress.pending(state)) is not basis_known

    for file_id in progress.FILE_IDS:
        state = progress.set_file(state, file_id, "missing")
    assert progress.gate_passed(state, 3, DATA)

    target = sample["offers"][0]
    state, index = _record_offer(state, target)
    assert progress.gate_passed(state, 4, DATA)
    assert not progress.gate_passed(state, 5, DATA)

    for key in deal.OFFER_KEYS:
        if key not in progress.OFFER_PART_KEYS:
            state = progress.approve(state, f"offers.{index}.{key}", target[key])
    if not basis_known:
        bs = estimates.read_rows(FIXTURES / "bs.csv")
        latest = max(row["period"] for row in bs)
        estimate = estimates.basis_estimate(bs, latest, state["facts"]["formation"])
        state = progress.approve(state, "facts.basis", estimate)
    if ebitda is not None:
        state = progress.approve(state, "business.ttm_ebitda", ebitda)
        assert not progress.gate_passed(state, 5, DATA)
        state = progress.approve(state, "business.growth_rate", 0.05)
        assert not progress.gate_passed(state, 5, DATA)
        state = progress.approve(state, "business.include_exit_value", True)
    assert progress.pending(state) == []
    assert progress.gate_passed(state, 5, DATA)

    result = engine.evaluate(state["offers"][0], state["facts"], rules, "likely")
    if basis_known:
        assert result.closing_cash == pytest.approx(2300000)
    state = dict(state, results_shown=True)
    assert all(progress.gate_passed(state, stage, DATA) for stage in progress.STAGES)


NON_US_OVERRIDES = {"federal_cg_rate": 0.2, "state_rate": 0.05, "ordinary_rate": 0.3}


def _non_us(overrides):
    state = _ready()
    state = progress.approve(state, "facts.country", "Canada")
    state = progress.approve(state, "facts.state", "NA")
    for key, value in overrides.items():
        state = progress.approve(state, f"facts.overrides.{key}", value)
    return state


def test_non_us_owner_passes_gate_2():
    state = _non_us(NON_US_OVERRIDES)
    assert progress.gate_passed(state, 2, DATA) is True
    assert progress.gate_passed(state, 5, DATA) is True


@pytest.mark.parametrize("missing", sorted(NON_US_OVERRIDES))
def test_non_us_owner_needs_all_3_overrides(missing):
    state = _non_us(dict(NON_US_OVERRIDES, **{missing: None}))
    assert progress.gate_passed(state, 2, DATA) is False


def test_us_owner_may_leave_overrides_blank():
    state = _ready()
    for key in NON_US_OVERRIDES:
        state = progress.approve(state, f"facts.overrides.{key}", None)
    assert progress.gate_passed(state, 2, DATA) is True


def _non_us_c_corp(sale_type, ebitda):
    state = _non_us(NON_US_OVERRIDES)
    state = progress.approve(state, "facts.formation", "c_corp")
    state = progress.approve(state, "facts.sale_type", sale_type)
    business = dict(state["business"], ttm_ebitda=ebitda)
    return dict(state, business=business)


def _engine_error(state, rules):
    """True when the engine raises InputError for the first offer or the keep number."""
    try:
        engine.cases(state["offers"][0], state["facts"], rules)
        if progress.keep_used(state):
            engine.keep_number(state["business"], state["offers"][0], state["facts"], rules)
    except deal.InputError:
        return True
    return False


@pytest.mark.parametrize("sale_type,ebitda", [("asset", None), ("stock", 1000000)])
def test_non_us_c_corp_that_the_engine_rejects_fails_gate_5(sale_type, ebitda, rules):
    state = _non_us_c_corp(sale_type, ebitda)
    assert progress.pending(state) == []
    assert _engine_error(state, rules)
    assert progress.gate_passed(state, 5, DATA) is False
    texts = [text for text, passed in progress.gate_checklist(state, 5, DATA) if not passed]
    assert any("corporate rate" in text for text in texts), texts


def test_non_us_c_corp_stock_sale_without_keep_passes_gate_5(rules):
    state = _non_us_c_corp("stock", None)
    assert not _engine_error(state, rules)
    assert progress.gate_passed(state, 5, DATA) is True


def test_keep_number_needs_include_exit_value():
    state = _unapprove(_ready(), "business.include_exit_value")
    assert "business.include_exit_value" in progress.pending(state)
    assert progress.gate_passed(state, 5, DATA) is False


def test_blank_include_exit_value_fails_gate_5():
    state = progress.approve(_ready(), "business.include_exit_value", None)
    assert progress.pending(state) == []
    assert progress.gate_passed(state, 5, DATA) is False


def test_non_us_c_corp_qsbs_must_be_false():
    """Outside the US, stage 2 records the QSBS facts as false and does not ask them."""
    state = _non_us_c_corp("stock", None)
    assert progress.gate_passed(state, 2, DATA) is True
    state = progress.approve(state, "facts.qsbs.original_issuance", True)
    failed = [text for text, passed in progress.gate_checklist(state, 2, DATA) if not passed]
    assert failed == [progress.TEXT_QSBS]


@pytest.mark.parametrize("country", ["usa", "United States", "U.S."])
def test_us_alias_may_leave_overrides_blank(country):
    state = progress.approve(_ready(), "facts.country", country)
    assert progress.gate_passed(state, 2, DATA) is True
