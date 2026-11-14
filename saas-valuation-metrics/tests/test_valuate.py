"""Parity of valuate.py with the website engine 3.0.0, plus input checks."""
import json
import subprocess
import sys

import pytest

from valuate import InputError, evaluate, load_engine, prepare, valuate


def load_cases():
    path = __import__("pathlib").Path(__file__).resolve().parent / "fixtures" / "engine_cases.json"
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def engine():
    from conftest import ROOT
    return load_engine(ROOT / "skill" / "data")


def _case(cid):
    return next(c for c in load_cases() if c["id"] == cid)


def _answers(case):
    return {"profile": case["profile"], "values": case["values"], "flags": case["flags"]}


@pytest.mark.parametrize("case", load_cases(), ids=lambda c: c["id"])
def test_matches_engine(case, engine):
    r = valuate(_answers(case), engine)
    e = case["expected"]
    assert r["stage"] == e["stage"]
    assert r["rank"] == e["rank"]
    assert r["method"] == e["method"]
    assert [g["kind"] for g in r["binding_gates"]] == e["binding_gates"]
    assert [c["key"] for c in r["concerns"]] == e["concerns"]
    assert abs(r["valuation"] - e["valuation"]) <= 1
    assert abs(r["low"] - e["low"]) <= 1 and abs(r["high"] - e["high"]) <= 1
    # Tolerance 1e-6, not 1e-9: the fixture rounds coverage to 6 places (controller ruling).
    assert abs(r["coverage"] - e["coverage"]) < 1e-6
    assert abs(r["multiple"] - e["multiple"]) < 1e-5


def test_result_shape(engine):
    r = valuate(_answers(_case("pocket-ledger")), engine)
    for key in ("stage", "rank", "coverage", "method", "multiple", "valuation", "low", "high",
                "binding_gates", "concerns", "inputs", "blend", "entered", "warnings"):
        assert key in r
    assert len(r["inputs"]) == 36
    assert set(r["inputs"][0]) >= {"key", "label", "weight", "applicable", "answered", "points",
                                   "max_points", "tier_label", "benchmark"}
    assert set(r["concerns"][0]) == {"key", "kind", "title", "detail", "why", "fix", "points_at_stake"}


def test_blend_present_between_0_and_25_margin(engine):
    case = _case("pocket-ledger")
    a = _answers(case)
    a["values"] = {**a["values"], "ownerDependence": 3, "ebitdaMargin": 10}
    r = valuate(a, engine)
    assert r["blend"] is not None
    assert abs(r["blend"]["profit_weight"] - 0.4) < 1e-9


def test_rejects_out_of_range(engine):
    a = _answers(_case("pocket-ledger"))
    a["values"] = {**a["values"], "grr": 120}
    with pytest.raises(InputError) as exc:
        prepare(a, engine)
    assert "grr" in str(exc.value)
    assert "0 to 100" in str(exc.value)


def test_warns_percent_as_fraction(engine):
    a = _answers(_case("pocket-ledger"))
    a["values"] = {**a["values"], "grr": 0.92}
    p = prepare(a, engine)
    assert any("0.92" in w and "92" in w for w in p.warnings)
    # GRR steps by 1, so the website records 1, not 0.92 (T2-53).
    warning = next(w for w in p.warnings if "fraction" in w)
    assert p.entered["grr"] == 1
    assert "The website records 1 percent" in warning
    assert "0.92 means 0.92 percent" not in warning


def test_snaps_to_step(engine):
    a = _answers(_case("pocket-ledger"))
    a["profile"] = {**a["profile"], "arr": 1_960_000}
    p = prepare(a, engine)
    assert p.entered["arr"] == 2_000_000
    r = evaluate(a, engine)
    assert r["stage"] == 3
    assert r["entered"]["arr"] == 2_000_000


def test_snap_rounds_half_up(engine):
    a = _answers(_case("pocket-ledger"))
    a["profile"] = {**a["profile"], "arr": 350_000}
    assert prepare(a, engine).entered["arr"] == 400_000


def test_select_zero_means_unanswered(engine):
    a = _answers(_case("pocket-ledger"))
    a["values"] = {**a["values"], "deliveryModel": 0}
    p = prepare(a, engine)
    assert p.answers["values"]["deliveryModel"] is None
    assert p.entered["deliveryModel"] is None


def test_ladder_out_of_range_rejected(engine):
    a = _answers(_case("pocket-ledger"))
    a["values"] = {**a["values"], "financialQuality": 9}
    with pytest.raises(InputError, match="financialQuality"):
        prepare(a, engine)


def test_unknown_profile_option_warns_never_rejects(engine):
    for cid in ("golden-a", "golden-c"):
        case = _case(cid)
        p = prepare(_answers(case), engine)
        assert any("5-25K" in w for w in p.warnings)
        evaluate(_answers(case), engine)


def test_total_revenue_is_ignored(engine):
    case = _case("pocket-ledger")
    a = _answers(case)
    base = valuate(a, engine)
    a["values"] = {**a["values"], "totalRevenue": 999_999_999}
    assert valuate(a, engine)["valuation"] == base["valuation"]
    assert not any("totalRevenue" in w for w in prepare(a, engine).warnings)


def test_reported_ebitda_margin_is_accepted_without_a_warning(engine):
    """The skill saves values.ebitdaMarginReported for the sheet. It is not scored and gives no warning."""
    a = _answers(_case("pocket-ledger"))
    base = evaluate(a, engine)
    a["values"] = {**a["values"], "ebitdaMarginReported": -2.9}
    result = evaluate(a, engine)
    assert result["valuation"] == base["valuation"]
    assert not any("ebitdaMarginReported" in w for w in result["warnings"])
    a["values"] = {**a["values"], "notAnInput": 1}
    assert any("Ignored notAnInput" in w for w in prepare(a, engine).warnings)


def test_unknown_flag_never_caps(engine):
    case = _case("pocket-ledger")
    unknown = {k: "unknown" for k in case["flags"]}
    base = valuate({"profile": case["profile"], "values": case["values"], "flags": unknown}, engine)
    missing = valuate({"profile": case["profile"], "values": case["values"], "flags": {}}, engine)
    assert base["binding_gates"] == [] and missing["binding_gates"] == []
    assert base["multiple"] == missing["multiple"]
    no = valuate({"profile": case["profile"], "values": case["values"],
                  "flags": {**unknown, "litigation": "no"}}, engine)
    assert no["multiple"] <= base["multiple"]


def test_cli_writes_result_and_exits_2_on_input_error(tmp_path, svm_root):
    case = _case("pocket-ledger")
    ans = tmp_path / "answers.json"
    out = tmp_path / "result.json"
    ans.write_text(json.dumps(_answers(case)), encoding="utf-8")
    script = svm_root / "skill" / "scripts" / "valuate.py"
    run = subprocess.run([sys.executable, str(script), str(ans), "--data", str(svm_root / "skill" / "data"),
                          "--out", str(out)], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    assert json.loads(out.read_text(encoding="utf-8"))["stage"] == 1
    bad = _answers(case)
    bad["values"] = {**bad["values"], "grr": 120}
    ans.write_text(json.dumps(bad), encoding="utf-8")
    run = subprocess.run([sys.executable, str(script), str(ans), "--data", str(svm_root / "skill" / "data"),
                          "--out", str(out)], capture_output=True, text=True)
    assert run.returncode == 2
    assert "grr" in run.stderr


def test_clamps_possible_out_of_range(engine):
    case = _case("lumen-ai")
    p = prepare(_answers(case), engine)
    assert p.answers["values"]["ebitdaMargin"] == -30
    assert any("ebitdaMargin" in w and "-60" in w and "-30" in w and "-30 to" in w for w in p.warnings)


@pytest.mark.parametrize("cid", ["lumen-ai", "harbor-studio"])
def test_fixture_cases_run_through_evaluate(cid, engine):
    r = evaluate(_answers(_case(cid)), engine)
    assert r["warnings"]


def test_negative_on_nonnegative_input_raises(engine):
    a = _answers(_case("pocket-ledger"))
    a["values"] = {**a["values"], "logoChurn": -1}
    with pytest.raises(InputError, match="logoChurn"):
        prepare(a, engine)


def test_ladder_rung_below_zero_raises(engine):
    a = _answers(_case("pocket-ledger"))
    a["values"] = {**a["values"], "financialQuality": -1}
    with pytest.raises(InputError, match="financialQuality"):
        prepare(a, engine)


def test_select_outside_options_raises(engine):
    a = _answers(_case("pocket-ledger"))
    a["values"] = {**a["values"], "deliveryModel": 9}
    with pytest.raises(InputError, match="deliveryModel"):
        prepare(a, engine)


def test_low_percent_with_small_max_never_warns(engine):
    a = _answers(_case("pocket-ledger"))
    a["values"] = {**a["values"], "logoChurn": 1.0}
    assert not any("logoChurn" in w for w in prepare(a, engine).warnings)


def test_concerns_carry_why_and_fix(engine):
    r = valuate(_answers(_case("lumen-ai")), engine)
    gaps = [c for c in r["concerns"] if c["kind"] == "gap"]
    assert gaps and all(c["why"] and c["fix"] for c in gaps)


def test_snap_matches_website_on_ties(engine):
    for key, given, recorded in (("ltvCacRatio", 1.95, 1.9), ("newCacRatio", 0.85, 0.8)):
        a = _answers(_case("pocket-ledger"))
        a["values"] = {**a["values"], key: given}
        assert prepare(a, engine).entered[key] == recorded, key


def _web_to_fixed(x, decimals):
    """Number.prototype.toFixed written from the spec: n/10^f - x closest to zero, a tie takes the larger n."""
    from fractions import Fraction
    neg = x < 0
    exact = abs(Fraction(x))
    scale = 10 ** decimals
    n = int(exact * scale)
    if exact * scale - n >= Fraction(1, 2):
        n += 1
    return (-1 if neg else 1) * Fraction(n, scale)


def _web_snap(v, lo, hi, step):
    """snapToStep(clampToRange(v, min, max), min, step) from lib/livmo/format.ts."""
    import math
    c = min(hi, max(lo, v))
    t = (c - lo) / step
    rounded = math.floor(t) + (1 if t - math.floor(t) >= 0.5 else 0)  # Math.round
    snapped = lo + rounded * step
    text = repr(float(step))
    decimals = len(text.split(".")[1]) if text.split(".")[1] != "0" else 0
    return float(_web_to_fixed(snapped, decimals))


def test_snap_sweep_matches_website_formula(engine):
    checked = 0
    base = {"profile": _case("pocket-ledger")["profile"], "flags": {}}
    for item in engine.inputs["inputs"]:
        if item["kind"] not in ("slider", "number"):
            continue
        lo, hi, step = item["min"], item["max"], item["step"]
        if item["kind"] == "slider" and item["key"] == "ruleOf40":
            continue
        # 0.01 grid across the range. A range over 200 points wide uses a coarser multiple of 0.01
        # so the sweep stays under 20,000 values per input.
        stride = max(1, -(-int(round((hi - lo) * 100)) // 20000))
        k = 0
        while True:
            v = round(lo + k * stride / 100, 2)
            if v > hi:
                break
            k += 1
            a = {**base, "values": {item["key"]: v}}
            got = prepare(a, engine).entered[item["key"]]
            assert got == _web_snap(v, lo, hi, step), (item["key"], v, got)
            checked += 1
    assert checked > 10000
