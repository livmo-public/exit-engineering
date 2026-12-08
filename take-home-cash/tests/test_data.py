import json
import os
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "skill" / "data"
SAAS_COMPS = ROOT.parent / "saas-valuation-metrics" / "skill" / "data" / "comps.json"
# Files outside the repository. Set the environment variables to run the tests that read them.
RESEARCH_ENV = "TAKE_HOME_CASH_RESEARCH"  # the folder that holds tax_defaults.json
DENYLIST_ENV = "TAKE_HOME_CASH_DENYLIST"  # the path of denylist.txt

# comps.json must stay a byte copy, so it cannot hold a "checked" key.
# Its top-level "source" satisfies the source rule; the "checked" rule skips it.
CHECKED_EXEMPT = {"comps.json"}


def _outside_file(env: str, name: str = "") -> Path:
    """The file named by an environment variable. Skip the test when it is not set or absent."""
    value = os.environ.get(env)
    if not value:
        pytest.skip(f"{env} is not set. Set it to run this test.")
    path = Path(value) / name if name else Path(value)
    if not path.is_file():
        pytest.skip(f"{env} points to {path}, and that file does not exist.")
    return path


def _data_files():
    return sorted(DATA.glob("*.json"))


def test_comps_match_saas_copy():
    assert (DATA / "comps.json").read_bytes() == SAAS_COMPS.read_bytes()


def test_structure_sums_to_one():
    s = json.loads((DATA / "structure.json").read_text(encoding="utf-8"))
    assert round(s["cash_pct"] + s["holdback_pct"] + s["earnout_pct"], 10) == 1.0


def _has_number(obj):
    return any(
        isinstance(v, (int, float)) and not isinstance(v, bool) for v in obj.values()
    )


def _walk_objects(node):
    if isinstance(node, dict):
        yield node
        for v in node.values():
            yield from _walk_objects(v)
    elif isinstance(node, list):
        for v in node:
            yield from _walk_objects(v)


def _assert_source(path_name, label, obj):
    assert "source" in obj or "source_url" in obj, (path_name, label)
    assert "checked" in obj, (path_name, label)
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", obj["checked"]), (path_name, label)


def test_every_default_has_source():
    # tax_rules.json rule: the federal block, the qsbs block, and every state
    # row each carry source_url and checked. Nested numbers inherit the block source.
    checked_files = 0
    for path in _data_files():
        doc = json.loads(path.read_text(encoding="utf-8"))
        checked_files += 1
        if path.name == "tax_rules.json":
            _assert_source(path.name, "federal", doc["federal"])
            _assert_source(path.name, "qsbs", doc["qsbs"])
            assert len(doc["states"]) == 51
            for code, row in doc["states"].items():
                _assert_source(path.name, code, row)
            continue
        if path.name in CHECKED_EXEMPT:
            assert "source" in doc or "source_url" in doc, path.name
            continue
        for obj in _walk_objects(doc):
            if _has_number(obj):
                assert "source" in obj or "source_url" in obj, (path.name, obj)
                assert "checked" in obj, (path.name, obj)
                assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", obj["checked"]), path.name
    assert checked_files >= 5


def test_no_denylist_names():
    denylist = _outside_file(DENYLIST_ENV)
    names = [
        line.strip().lower()
        for line in denylist.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    patterns = [re.compile(r"\b" + re.escape(n) + r"\b") for n in names]
    for path in ROOT.rglob("*"):
        if not path.is_file() or "__pycache__" in path.parts or ".pytest_cache" in path.parts:
            continue
        text = (path.name + "\n" + path.read_bytes().decode("utf-8", "ignore")).lower()
        for name, pat in zip(names, patterns):
            assert not pat.search(text), (str(path), name)


# Flat-percent deductions of net long-term capital gain with no business-type or
# asset-type condition (Ruling F-3). The state share of the gain is 1 minus the percent.
# AR (P-4b) taxes 50% of the net capital gain; its $10,000,000 limit stays as note text.
CG_DEDUCTIONS = {"WI": 0.7, "ND": 0.6, "SC": 0.56, "AZ": 0.75, "AR": 0.5}
# Deductions with a dollar cap or a business condition stay as note text only.
CG_TEXT_ONLY = ("VT", "NM", "OK")


def test_flat_capital_gain_deductions_in_cg_share(rules):
    for code, share in CG_DEDUCTIONS.items():
        row = rules["states"][code]
        assert row["cg_share"] == pytest.approx(share, abs=1e-9), code
        assert f"The estimate applies the {round((1 - share) * 100)}%" in row["note"], code
    for code in CG_TEXT_ONLY:
        row = rules["states"][code]
        assert row["cg_share"] == 1.0, code
        assert "The estimate does not apply this deduction" in row["note"], code


DATE_RULE_KEY = "cg_share_acquired_after"


def test_cg_share_date_rule(rules):
    """P-4c: only AZ has a date rule; it is an ISO date, and the note states it."""
    dated = {code: row[DATE_RULE_KEY] for code, row in rules["states"].items() if DATE_RULE_KEY in row}
    assert dated == {"AZ": "2011-12-31"}
    assert DATE.fullmatch(dated["AZ"])
    note = rules["states"]["AZ"]["note"]
    assert "The estimate applies the 25%" in note
    assert "does not check the acquisition date" not in note
    assert "acquired on or before December 31, 2011" in note


def test_arkansas_half_of_the_gain(rules):
    """P-4b: AR taxes 50% of the gain; the note keeps the $10,000,000 rule as text."""
    row = rules["states"]["AR"]
    assert row["cg_share"] == 0.5
    assert "$10,000,000" in row["note"]
    assert "The estimate does not apply the $10,000,000 limit" in row["note"]


FILING_MAP = {"single": "single", "mfj": "married_filing_jointly", "hoh": "head_of_household"}
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def _research():
    path = _outside_file(RESEARCH_ENV, "tax_defaults.json")
    return json.loads(path.read_text(encoding="utf-8"))


def _brackets_ascend(brackets):
    assert brackets and brackets[0][0] == 0
    bounds = [bound for bound, _ in brackets]
    assert bounds == sorted(set(bounds))
    assert all(0 <= rate <= 1 for _, rate in brackets)


def test_tax_rules_shape(rules):
    assert rules["tax_year"] == 2026
    for status in ("single", "mfj", "hoh"):
        _brackets_ascend(rules["federal"]["ordinary"][status])
        _brackets_ascend(rules["federal"]["capital_gain"][status])
        assert rules["federal"]["niit"]["threshold"][status] > 0
    for block in (rules["federal"], rules["qsbs"]):
        assert DATE.fullmatch(block["checked"]) and block["source_url"]
    states = rules["states"]
    assert len(states) == 51
    assert "DC" in states
    for code, row in states.items():
        assert row["source_url"], code
        assert DATE.fullmatch(row["checked"]), code
        assert row["tax_year"] in (2025, 2026), code
        for key in ("rate", "corporate_rate", "cg_only_rate", "surtax_rate"):
            assert row[key] is None or 0 <= row[key] <= 0.2, (code, key)
        assert 0 <= row["cg_share"] <= 1, code
        assert row["surtax_base"] in {"income", "capital_gains"}, code
        assert isinstance(row["qsbs_conforms"], bool), code
        assert row["surtax_threshold"] is not None and row["cg_only_exemption"] is not None
        assert "\u2014" not in row["note"], code


def test_federal_values_match_research(rules):
    research = _research()["federal"]
    fed = rules["federal"]
    for status, long_name in FILING_MAP.items():
        want_ord = [[b["over"], b["rate"]] for b in research["ordinary_brackets"]["value"][long_name]]
        assert fed["ordinary"][status] == want_ord
        cg = research["ltcg_thresholds"]["value"][long_name]
        assert fed["capital_gain"][status] == [
            [0, 0.0], [cg["zero_rate_max"], 0.15], [cg["fifteen_rate_max"], 0.20]
        ]
        assert fed["niit"]["threshold"][status] == research["niit"]["thresholds"]["value"][long_name]
    assert fed["niit"]["rate"] == research["niit"]["rate"]["value"]
    assert fed["corporate_rate"] == research["corporate_rate"]["value"]
    assert fed["rate_28"] == research["collectibles_and_1202_rate"]["value"]


def test_qsbs_windows_match_research(rules):
    research = _research()["qsbs"]
    windows = rules["qsbs"]["windows"]
    new = windows[-1]
    assert new["acquired_from"] == "2025-07-05" and new["acquired_to"] is None
    after = research["acquired_after_2025_07_04"]
    want = [[r["years_held_min"], r["exclusion_pct"]] for r in after["exclusion_by_years_held"]["value"]]
    assert new["schedule"] == want
    assert new["dollar_cap"] == after["per_issuer_cap"]["dollar_cap"]
    assert new["gross_assets_cap"] == after["gross_assets_limit"]["value"]
    old = research["acquired_before_2025_07_05"]
    full = [w for w in windows if w["acquired_to"] == "2025-07-04"][0]
    assert full["schedule"] == [[old["holding_period_years"]["value"], 1.0]]
    assert full["dollar_cap"] == old["per_issuer_cap"]["dollar_cap"]
    assert full["gross_assets_cap"] == old["gross_assets_limit"]["value"]


def test_state_values_match_research(rules):
    research = _research()["states"]
    assert set(research) == set(rules["states"])
    for code, src in research.items():
        row = rules["states"][code]
        assert row["tax_year"] == src["tax_year"], code
        assert row["rate"] == src["top_individual_rate"], code
        corp = src["top_corporate_rate"]
        assert row["corporate_rate"] == (0 if corp is None else corp), code
        ltcg = src["long_term_capital_gain_rate"]
        share = CG_DEDUCTIONS.get(code, 1.0)
        if code in CG_DEDUCTIONS:
            percent = round((1 - share) * 100)
            # The AR research note says "50 percent"; the other notes use the % sign.
            assert (f"{percent}%" in src["capital_gains_note"]
                    or f"{percent} percent" in src["capital_gains_note"]), code
            assert src["capital_gains_note"] in row["note"], code
        if ltcg is not None and code != "WA":
            base = ltcg / src["top_individual_rate"]
            assert row["cg_share"] == pytest.approx(base * share, abs=1e-6), code
        elif code == "MO":
            assert row["cg_share"] == 0.0  # full 100% subtraction is a rule
        else:
            assert row["cg_share"] == pytest.approx(share, abs=1e-9), code
        assert row["source_url"] == src["source_url"] and row["checked"] == src["checked"]


def test_state_special_cases(rules):
    states = rules["states"]
    wa = states["WA"]
    assert (wa["rate"], wa["cg_only_rate"], wa["cg_only_exemption"]) == (0, 0.07, 290000)
    assert (wa["surtax_rate"], wa["surtax_threshold"], wa["surtax_base"]) == (0.029, 1000000, "capital_gains")
    ma = states["MA"]
    assert (ma["surtax_rate"], ma["surtax_threshold"], ma["surtax_base"]) == (0.04, 1000000, "income")
    assert "Statute base" in ma["note"]
    for code in ("NV", "TX", "WA", "OH"):
        assert states[code]["corporate_rate"] == 0
        assert "Gross receipts and margin taxes are not modeled." in states[code]["note"]
    for code in ("AK", "FL", "NH", "NV", "SD", "TN", "TX", "WY"):
        assert states[code]["qsbs_conforms"] is True
        assert "No state tax on the gain." in states[code]["note"]
    assert states["MO"]["cg_share"] == 0.0
    for code in ("AL", "GA", "HI", "ME", "RI", "MN", "MA"):
        assert states[code]["qsbs_conforms"] is False


def test_sample_bracket_assumption(rules):
    mfj_cg = rules["federal"]["capital_gain"]["mfj"]
    assert mfj_cg[-1][1] == 0.20
    assert mfj_cg[-1][0] < 800000


def test_files_json_keys():
    """M11: every key a file gives is an engine key, and the depreciation file gives ordinary_part."""
    import deal
    import progress
    files = json.loads((DATA / "files.json").read_text(encoding="utf-8"))
    known = set(deal.OFFER_KEYS) | set(progress.BUSINESS_KEYS)
    gives = {entry["id"]: entry["gives"] for entry in files}
    assert list(gives) == list(progress.FILE_IDS)
    for file_id, keys in gives.items():
        assert set(keys) <= known, (file_id, set(keys) - known)
        assert len(keys) == len(set(keys)), file_id
    assert "ordinary_part" in gives["F2"] and "ordinary_part" not in gives["F1"]


# P-2: the owner sees owner_note in the state note flag. The research note stays in "note".
OWNER_NOTE_BANNED = ("fetched", "page", "modeled", "schema", "cg_share", "research")
PASSIVE = re.compile(r"\b(?:is|are|was|were|be|been|being)\s+(?:not\s+)?\w+ed\b", re.I)
# One fact per sentence: no "because" clause and no second fact after ", and" or ", but".
JOINED = re.compile(r"\bbecause\b|, (?:and|but)\b|\bbut not\b", re.I)
MAX_OWNER_SENTENCES = 4


def owner_note_problems(text):
    """ASD-STE100 checks for one owner_note. An empty note passes."""
    problems = []
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]
    if len(sentences) > MAX_OWNER_SENTENCES:
        problems.append(f"more than {MAX_OWNER_SENTENCES} sentences")
    problems += [f"joined facts: {m.group(0)}" for m in JOINED.finditer(text)]
    problems += [f"long: {s}" for s in sentences if len(s.split()) > 25]
    problems += [f"banned word: {w}" for w in OWNER_NOTE_BANNED if w in text.lower()]
    problems += [f"mark: {m}" for m in (";", "—", "–") if m in text]
    problems += [f"passive: {m.group(0)}" for m in PASSIVE.finditer(text)]
    if text and not text.endswith("."):
        problems.append("no full stop at the end")
    return problems


def test_owner_note_checks_find_problems():
    assert owner_note_problems("") == []
    assert owner_note_problems("The estimate does not apply this deduction.") == []
    assert owner_note_problems("Gross receipts taxes are not modeled.")
    assert owner_note_problems("A rule; another rule.")
    assert owner_note_problems("One. Two. Three. Four. Five.")
    assert owner_note_problems("The tax includes it, because no source confirms the rule.")
    assert owner_note_problems("Washington has exemptions, and the estimate does not apply them.")
    assert owner_note_problems("Hawaii allows the 50% exclusion, but not the 75% exclusion.")
    assert owner_note_problems(" ".join(["word"] * 26) + ".")
    assert owner_note_problems("The fetched pages say so.")


def test_every_state_has_an_owner_note(rules):
    for code, row in rules["states"].items():
        assert isinstance(row.get("owner_note"), str), code
        assert owner_note_problems(row["owner_note"]) == [], (code, owner_note_problems(row["owner_note"]))


def test_owner_notes_keep_the_rules_that_change_the_tax(rules):
    states = rules["states"]
    assert "$10,000,000" in states["AR"]["owner_note"]
    assert "December 31, 2011" in states["AZ"]["owner_note"]
    for code in ("NV", "TX", "WA", "OH"):
        assert "corporate tax" in states[code]["owner_note"], code
    for code in ("VT", "NM", "OK"):
        assert "The estimate does not apply this" in states[code]["owner_note"], code
    rhode_island = states["RI"]["owner_note"]
    assert rhode_island.startswith("From tax year 2027, Rhode Island taxes")
    assert "excludes from tax year" not in rhode_island
    for code in ("AK", "FL", "SD", "TN", "WY", "CA", "IL", "NJ", "OR"):
        assert states[code]["owner_note"] == "", code
