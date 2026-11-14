"""Checks on the exported engine rules and test cases (skill/data and tests/fixtures)."""
import re
import json

import pytest

COMPS_SOURCE = "a database of private software company sales, 2015 to 2025, software publishers only"
V3_SLUGS = [
    "pocket-ledger", "lumen-ai", "bramble-dental", "beacon-social", "harbor-studio", "northwind-logistics",
    "quillon-compliance", "skyward-robotics", "meridian-payroll", "tidewater-scheduling",
    "ridgeline-field-service", "atlas-procurement",
]


def _load(path):
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture
def inputs(data_dir):
    return _load(data_dir / "inputs.json")


@pytest.fixture
def cases(fixtures):
    return _load(fixtures / "engine_cases.json")


def test_input_count_and_weight(inputs):
    items = inputs["inputs"]
    assert len(items) == 36
    assert sum(i["weight"] for i in items) == 81
    kinds = [i["kind"] for i in items]
    assert kinds.count("ladder") == 10
    assert kinds.count("number") == 3
    assert len(kinds) - kinds.count("ladder") - kinds.count("number") == 23
    # Order: the 23 scoring metrics, then the 10 ladders, then the 3 numbers.
    assert kinds[23:33] == ["ladder"] * 10
    assert kinds[33:] == ["number"] * 3


def test_every_slider_has_min_max_step(inputs):
    for i in inputs["inputs"]:
        if i["kind"] in ("slider", "calculated", "number"):
            assert i["min"] is not None and i["max"] is not None and i["step"] is not None, i["key"]
            assert i["min"] < i["max"], i["key"]
            assert i["step"] > 0, i["key"]
    arr = next(f for f in inputs["profile"] if f["key"] == "arr")
    assert (arr["min"], arr["max"], arr["step"]) == (0, 50_000_000, 100_000)


def test_numbers_carry_benchmarks(inputs):
    numbers = {i["key"]: i for i in inputs["inputs"] if i["kind"] == "number"}
    assert set(numbers) == {"cagr3y", "logoChurn", "contractCoverage"}
    for n in numbers.values():
        assert len(n["bm"]) == 5
        assert isinstance(n["higher_better"], bool)
        assert n["unit"]
    assert numbers["cagr3y"]["bm"] == [40, 30, 20, 20, 15]
    assert numbers["logoChurn"]["higher_better"] is False


def test_ladder_inputs_carry_rung_range(inputs, data_dir):
    ladders = {l["key"]: l for l in _load(data_dir / "ladders.json")}
    for i in inputs["inputs"]:
        if i["kind"] == "ladder":
            assert i["min"] == 0
            assert i["max"] == len(ladders[i["key"]]["rungs"]) - 1, i["key"]


def test_selects_store_option_index_plus_one(inputs):
    selects = [i for i in inputs["inputs"] if i["kind"] == "select"]
    assert len(selects) == 8
    for s in selects:
        assert [o["value"] for o in s["options"]] == list(range(1, len(s["options"]) + 1)), s["key"]


def test_profile_fields(inputs):
    fields = {f["key"]: f for f in inputs["profile"]}
    assert list(fields) == ["arr", "acv", "gtm", "pricing"]
    assert "options" not in fields["arr"]
    assert [o["value"] for o in fields["acv"]["options"]] == ["<5K", "5-10K", "10-25K", "25-50K", ">50K"]
    assert [o["value"] for o in fields["gtm"]["options"]] == ["sales-led", "product-led", "marketing-led"]
    assert [o["value"] for o in fields["pricing"]["options"]] == ["subscription", "usage", "hybrid"]


def test_tiers_by_profile_cover_every_combination(inputs):
    dependent = [i for i in inputs["inputs"] if i["tiers_by_profile"]]
    assert {i["key"] for i in dependent} == {
        "nrr", "newCacRatio", "salesMarketingPercent", "cacPaybackPeriod", "expansionArrPercent",
    }
    for i in dependent:
        assert len(i["tiers_by_profile"]) == 45, i["key"]
        assert i["tiers"] is None
        for tiers in i["tiers_by_profile"].values():
            assert tiers, i["key"]
    for i in inputs["inputs"]:
        if i["kind"] in ("slider", "calculated", "select") and not i["tiers_by_profile"]:
            assert i["tiers"], i["key"]


def test_ladders(data_dir):
    ladders = _load(data_dir / "ladders.json")
    assert len(ladders) == 10
    for l in ladders:
        assert len(l["required"]) == 5, l["key"]
        assert all(0 <= r < len(l["rungs"]) for r in l["required"]), l["key"]
        assert l["rungs"] and l["why"] and l["fix"]


def test_flags(data_dir):
    flags = {f["key"]: f for f in _load(data_dir / "flags.json")}
    assert len(flags) == 6
    assert flags["noDownYear"]["stages"] == [1, 2, 3]
    assert flags["assignableContracts"]["stages"] == [2, 3, 4, 5]
    assert {f["cap"] for f in flags.values()} == {"p25", "median", "under70"}


def test_comps(data_dir):
    comps = _load(data_dir / "comps.json")
    assert comps["source"] == COMPS_SOURCE
    rows = comps["rows"]
    assert len(rows) == 10
    row = next(r for r in rows if r["bracket"] == "$0 to $2M" and r["method"] == "EBITDA")
    assert (row["p25"], row["median"], row["p75"]) == (3.49, 6.29, 13.0)
    for r in rows:
        assert set(r) == {"bracket", "min_revenue", "max_revenue", "method", "p25", "median", "p75", "count", "verified"}
        assert r["p25"] < r["median"] < r["p75"]


def test_engine_constants(data_dir):
    engine = _load(data_dir / "engine.json")
    assert engine["stage_bounds"] == [500000, 2000000, 5000000, 20000000]
    assert engine["ebitda_ceiling_percentile"] == [60, 60, 60, 65, 65]
    assert engine["fixed_under_70_cap"] == {"Revenue": 1.0, "EBITDA": 4.0, "SDE": 4.0}
    assert engine["range_half_width_min"] == 0.1 and engine["range_half_width_max"] == 0.35
    assert engine["max_concerns"] == 5


def test_engine_version(data_dir):
    assert _load(data_dir / "inputs.json")["engine_version"] == "3.0.0"
    assert _load(data_dir / "engine.json")["engine_version"] == "3.0.0"
    assert _load(data_dir / "inputs.json")["source_commit"] == "afb696d"


def test_cases_cover_v3_companies(cases):
    ids = {c["id"] for c in cases}
    assert set(V3_SLUGS) <= ids
    assert {"golden-a", "golden-b", "golden-c"} <= ids
    assert len(ids) == len(cases)


def test_case_shape(cases, inputs):
    answer_keys = [i["key"] for i in inputs["inputs"] if i["kind"] != "calculated"]
    flag_keys = {"litigation", "ipAssignment", "taxCurrent", "noDownYear", "cashStable", "assignableContracts"}
    for c in cases:
        assert set(c) == {"id", "profile", "values", "flags", "expected"}, c["id"]
        assert set(c["profile"]) == {"arr", "acv", "gtm", "pricing"}, c["id"]
        assert list(c["values"]) == answer_keys, c["id"]
        assert set(c["flags"]) == flag_keys, c["id"]
        assert set(c["flags"].values()) <= {"yes", "no", "unknown"}, c["id"]
        assert set(c["expected"]) == {
            "stage", "rank", "coverage", "method", "multiple", "valuation", "low", "high", "binding_gates", "concerns",
        }, c["id"]
        assert c["expected"]["low"] <= c["expected"]["valuation"] <= c["expected"]["high"], c["id"]


def test_generated_cases_cover_each_condition(cases):
    ids = {c["id"] for c in cases}
    for arr in (499_999, 500_000, 1_999_999, 2_000_000, 4_999_999, 5_000_000, 19_999_999, 20_000_000):
        assert f"stage-boundary-{arr}" in ids
    for grr in (69, 70, 79, 80, 89, 90):
        assert f"grr-{grr}-revenue-way" in ids and f"grr-{grr}-ebitda-way" in ids
    for flag in ("litigation", "ipAssignment", "taxCurrent", "noDownYear", "cashStable", "assignableContracts"):
        assert f"flag-{flag}-no" in ids and f"flag-{flag}-unknown" in ids
    assert {"arr-only", "all-inputs-max", "all-inputs-min"} <= ids
    assert len([i for i in ids if i.startswith("profile-")]) == 45


def test_known_results(cases):
    by_id = {c["id"]: c["expected"] for c in cases}
    pocket = by_id["pocket-ledger"]
    assert pocket["rank"] == 24
    assert round(pocket["valuation"]) == 31047
    assert by_id["quillon-compliance"]["binding_gates"] == ["litigation"]
    only = by_id["arr-only"]
    assert only["coverage"] == 0 and only["rank"] == 0 and only["valuation"] == 0
    # The founder-dependent case with a positive margin uses the SDE lens; a loss-maker falls back to revenue.
    assert by_id["founder-rung1-margin-positive"]["method"] == "SDE"
    assert by_id["founder-rung1-margin-negative"]["method"] == "Revenue"


def test_stage_boundaries_follow_the_bounds(cases):
    stages = {c["id"]: c["expected"]["stage"] for c in cases}
    assert [stages[f"stage-boundary-{a}"] for a in (499_999, 500_000, 1_999_999, 2_000_000)] == [1, 2, 2, 3]
    assert [stages[f"stage-boundary-{a}"] for a in (4_999_999, 5_000_000, 19_999_999, 20_000_000)] == [3, 4, 4, 5]


def test_no_vendor_name(svm_root, denylist):
    if not denylist:
        pytest.skip("denylist file not found; it lives outside the repo on purpose")
    skip_dirs = {"__pycache__", ".pytest_cache", "work"}
    hits = []
    for path in svm_root.rglob("*"):
        if not path.is_file() or skip_dirs & set(path.relative_to(svm_root).parts):
            continue
        try:
            text = path.read_text(encoding="utf-8").lower()
        except UnicodeDecodeError:
            continue
        # Embedded fonts and logos in the guidebook HTML are base64; a short term can match inside them by chance.
        text = re.sub(r"base64,[a-z0-9+/=]+", "base64,", text)
        hits += [(str(path.relative_to(svm_root)), term) for term in denylist if term in text]
    assert hits == []


def test_non_ladder_inputs_have_why_and_fix(inputs):
    for i in inputs["inputs"]:
        if i["kind"] == "ladder":
            continue
        assert i.get("why") and i.get("fix"), i["key"]


FORM_SECTIONS = ["company", "growth", "profit", "operations", "product", "flags"]


def test_form_order_covers_every_input_once(inputs, data_dir):
    """form_order comes from the website form at the pinned commit: page order, then render order in each section."""
    order = inputs["form_order"]
    assert [s["section"] for s in order] == FORM_SECTIONS
    assert all(s["title"] and s["keys"] for s in order)
    placed = [k for s in order if s["section"] != "flags" for k in s["keys"]]
    assert len(placed) == len(set(placed)) == 36
    assert set(placed) == {i["key"] for i in inputs["inputs"]}
    flags = [f["key"] for f in _load(data_dir / "flags.json")]
    assert order[-1]["keys"] == flags


def test_form_order_is_the_website_order(inputs):
    by = {s["section"]: s["keys"] for s in inputs["form_order"]}
    assert by["company"] == ["companyAge", "recurringRevenuePercent", "customerConcentration"]
    assert by["growth"][:2] == ["growthRate", "cagr3y"]
    # Rule of 40 is the callout between the margin rows and the efficiency rows.
    assert by["profit"][2:5] == ["yearsProfitable", "ruleOf40", "ltvCacRatio"]
    assert by["operations"][0] == "financialQuality"
    assert by["product"][3] == "engineeringMaturity"
    sections = {i["key"]: i["section"] for i in inputs["inputs"]}
    for section, keys in by.items():
        if section != "flags":
            assert {sections[k] for k in keys} == {section}


def _git_bash():
    """Git Bash, not the WSL bash that a bare "bash" can resolve to on Windows."""
    import shutil
    from pathlib import Path
    git = shutil.which("git")
    if git:
        for candidate in (Path(git).parent.parent / "bin" / "bash.exe", Path(git).parent / "bash.exe"):
            if candidate.is_file():
                return str(candidate)
    return shutil.which("bash")


@pytest.mark.parametrize("args", [["--bogus"], ["--commit"], ["--check", "--commit", ""]])
def test_export_script_rejects_bad_options(svm_root, args):
    """The option parse runs before the script touches the calculator checkout."""
    import subprocess
    bash = _git_bash()
    if not bash:
        pytest.skip("no bash found")
    result = subprocess.run([bash, str(svm_root / "tools" / "export_engine.sh"), *args],
                            capture_output=True, text=True)
    assert result.returncode == 2
    assert "--commit <ref>" in result.stderr


def test_export_script_takes_a_commit_option(svm_root):
    text = (svm_root / "tools" / "export_engine.sh").read_text(encoding="utf-8")
    assert 'COMMIT="afb696d"' in text
    assert 'SVM_COMMIT="$SHORT"' in text
    assert "components app/page.tsx" in text
