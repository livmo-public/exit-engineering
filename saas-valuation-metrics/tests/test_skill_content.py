"""Tests for the skill text: core/*.md, the 3 platform files, and data/guide.json."""
import json
import re
import sys
from pathlib import Path

import pytest

from helpers import long_sentences, sentences

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skill"
CORE = SKILL / "core"
CORE_FILES = ["1-start.md", "2-profile.md", "3-metrics.md", "4-checkpoint.md", "5-valuation.md", "6-output.md",
              "hand-calculation.md"]
PLATFORM_FILES = ["SKILL.md", "gpt-instructions.md", "any-ai-prompt.md"]
SITE = "saasvaluation.livmo.com"
LIABILITY = "Designed by LIVMO. LIVMO is not responsible for the output."
VALUATION = "Owner-prepared estimate, not an appraisal or a fairness opinion."
DATABASE = "a database of private software company sales, 2015 to 2025, software publishers only"
DASHES = "–—"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def first_message(text: str) -> str:
    """The blockquote under the '## First message' heading."""
    body = re.split(r"^## First message\s*$", text, flags=re.M)[1]
    body = re.split(r"^## ", body, flags=re.M)[0]
    return "\n".join(line for line in body.splitlines() if line.startswith(">")).strip()


@pytest.fixture(scope="module")
def guide():
    return json.loads(read(SKILL / "data" / "guide.json"))


@pytest.fixture(scope="module")
def inputs():
    return json.loads(read(SKILL / "data" / "inputs.json"))


@pytest.fixture(scope="module")
def flags():
    return json.loads(read(SKILL / "data" / "flags.json"))


def guide_strings(guide: dict) -> list[str]:
    """Every founder or model sentence in the guide. Choice labels copy the website and are left out."""
    out = []
    for item in guide["inputs"]:
        out += item["explain"] + [item["question"]] + item["hand_steps"]
    for f in guide["files"]:
        out += [f["label"]] + list(f["where"].values())
    return out


# ---- first message ----------------------------------------------------------------------------

def test_first_message_verbatim():
    blocks = {name: first_message(read(SKILL / name)) for name in PLATFORM_FILES}
    assert all(blocks.values())
    assert len(set(blocks.values())) == 1
    assert LIABILITY in blocks["SKILL.md"]
    start_lines = read(CORE / "1-start.md").splitlines()
    assert all(line in start_lines for line in blocks["SKILL.md"].splitlines())


def test_valuation_label_in_valuation_step():
    assert VALUATION in read(CORE / "5-valuation.md")


# ---- site mentions ------------------------------------------------------------------------------

def test_site_mentions():
    counts = {name: read(CORE / name).count(SITE) for name in CORE_FILES}
    assert counts == {n: (1 if n in ("1-start.md", "4-checkpoint.md", "6-output.md") else 0) for n in CORE_FILES}


def test_skill_description_names_the_topics():
    head = read(SKILL / "SKILL.md").split("---")[1]
    assert "name: saas-valuation-metrics" in head
    for word in ("SaaS valuation", "ARR", "GRR", "NRR", SITE):
        assert word in head


# ---- guide.json -----------------------------------------------------------------------------------

def test_guide_covers_every_input(guide, inputs, flags):
    wanted = {i["key"] for i in inputs["inputs"]} | {f["key"] for f in flags} | {p["key"] for p in inputs["profile"]}
    keys = [i["key"] for i in guide["inputs"]]
    assert len(keys) == len(set(keys)) == 46
    assert set(keys) == wanted


def test_guide_follows_the_website_form_order(guide, inputs):
    """Profile first, then each form section in page order. The section field names the form section."""
    expected = [(p["key"], "profile") for p in inputs["profile"]]
    expected += [(k, s["section"]) for s in inputs["form_order"] for k in s["keys"]]
    assert [(i["key"], i["section"]) for i in guide["inputs"]] == expected


def test_guide_entries_have_the_shape(guide):
    for item in guide["inputs"]:
        assert 1 <= len(item["explain"]) <= 3, item["key"]
        assert item["question"]
        assert isinstance(item["hand_steps"], list)
        assert set(item) == {"key", "section", "explain", "question", "choices", "files", "hand_steps"}


def test_choices_come_from_the_data(guide, inputs, flags):
    ladders = {l["key"]: l for l in json.loads(read(SKILL / "data" / "ladders.json"))}
    by = {i["key"]: i for i in guide["inputs"]}
    for item in inputs["inputs"]:
        if item["kind"] == "select":
            assert [c["label"] for c in by[item["key"]]["choices"]] == [o["label"] for o in item["options"]]
        elif item["kind"] == "ladder":
            assert [c["label"] for c in by[item["key"]]["choices"]] == ladders[item["key"]]["rungs"]
        else:
            assert by[item["key"]]["choices"] is None, item["key"]
    for p in inputs["profile"]:
        if "options" in p:
            assert [c["label"] for c in by[p["key"]]["choices"]] == [o["label"] for o in p["options"]]
    for f in flags:
        assert [c["value"] for c in by[f["key"]]["choices"]] == ["yes", "no", "unknown"]


def test_every_file_id_resolves(guide, inputs, flags):
    file_ids = {f["id"] for f in guide["files"]}
    all_keys = {i["key"] for i in guide["inputs"]}
    for item in guide["inputs"]:
        assert set(item["files"]) <= file_ids, item["key"]
    for f in guide["files"]:
        assert set(f["unlocks"]) <= all_keys, f["id"]
        assert set(f["where"]) == {"stripe", "qbo", "qbd", "xero", "generic"}
        for key in f["unlocks"]:
            assert f["id"] in next(i for i in guide["inputs"] if i["key"] == key)["files"], (f["id"], key)
    for item in guide["inputs"]:
        for fid in item["files"]:
            assert item["key"] in next(f for f in guide["files"] if f["id"] == fid)["unlocks"], (fid, item["key"])


def test_explain_leaves_room_for_the_benchmark(guide, inputs):
    """The loop adds one benchmark sentence to a scored input, and the explanation stays at 3 sentences (T5-94)."""
    scored = {i["key"] for i in inputs["inputs"]}
    for item in guide["inputs"]:
        count = len(sentences(" ".join(item["explain"])))
        assert count <= (2 if item["key"] in scored else 3), (item["key"], count)
    grr = next(i for i in guide["inputs"] if i["key"] == "grr")
    assert any("not as a fraction such as 0.92" in s for s in grr["explain"])
    ebitda = next(i for i in guide["inputs"] if i["key"] == "ebitdaMargin")
    assert any("unless an operator does the owner's job" in s for s in ebitda["explain"])
    assert any("unless an operator already does the owner's job" in s for s in ebitda["hand_steps"])
    metrics = read(CORE / "3-metrics.md")
    assert "so the total stays at 3 sentences or less" in metrics


def test_growth_is_not_called_the_largest_driver(guide):
    growth = next(i for i in guide["inputs"] if i["key"] == "growthRate")
    text = " ".join(growth["explain"])
    assert "more than any other input" not in text and "except GRR" in text


def test_every_calculable_input_has_hand_steps(guide):
    for item in guide["inputs"]:
        if item["files"]:
            assert item["hand_steps"], item["key"]


# ---- style ------------------------------------------------------------------------------------------

def test_sentence_lengths(guide):
    """Instruction text holds 20 words per sentence. Guide text and the SKILL.md description hold 25."""
    core_text = "\n\n".join(read(CORE / n) for n in CORE_FILES)
    assert long_sentences(core_text, 20) == []
    skill = read(SKILL / "SKILL.md")
    _, front, body = skill.split("---", 2)
    assert long_sentences(body, 20) == []
    description = re.search(r"^description:\s*(.+)$", front, flags=re.M).group(1)
    assert long_sentences(description, 25) == []
    assert long_sentences(read(SKILL / "gpt-instructions.md"), 20) == []
    assert long_sentences(read(SKILL / "any-ai-prompt.md"), 20) == []
    assert [s for s in guide_strings(guide) if long_sentences(s, 25)] == []


def test_any_ai_prompt_upload_list_names_every_file_the_scripts_read():
    prompt = read(SKILL / "any-ai-prompt.md")
    section = prompt.split("## Files and code")[1].split("\n## ")[0]
    for path in sorted((SKILL / "data").glob("*.json")) + sorted((SKILL / "scripts").glob("*.py")):
        assert f"`{path.name}`" in section, path.name
    for phrase in ("`scripts/`", "`data/`", "`work/`", "sibling"):
        assert phrase in section, phrase


def test_qbo_and_qbd_mrr_where_text_asks_for_recurring_lines_only(guide):
    mrr = next(f for f in guide["files"] if f["id"] == "mrr")
    for system in ("qbo", "qbd", "xero", "generic"):
        text = mrr["where"][system]
        assert "recurring subscription" in text and "setup fees" in text, system
    profile = read(CORE / "2-profile.md")
    assert "Do not record ARR before the founder confirms" in profile


def test_no_em_dash(guide):
    paths = [CORE / n for n in CORE_FILES] + [SKILL / n for n in PLATFORM_FILES] + [SKILL / "data" / "guide.json"]
    assert [p.name for p in paths if re.search(f"[{DASHES}]", read(p))] == []


def test_denylist(denylist):
    if not denylist:
        pytest.skip("denylist file not found; it lives outside the repo on purpose")
    texts = {str(p): read(p).lower() for p in SKILL.rglob("*") if p.suffix in (".md", ".json")}
    assert [(p, w) for p, t in texts.items() for w in denylist if w in t] == []


def test_database_source_is_never_named_other_than_the_fixed_text():
    for p in list(CORE.glob("*.md")) + [SKILL / n for n in PLATFORM_FILES]:
        text = read(p)
        if "database" in text.lower():
            assert DATABASE in text, p.name


# ---- loop and commands ---------------------------------------------------------------------------------

def test_finish_now_command():
    text = read(CORE / "3-metrics.md")
    assert "finish now" in text
    line = next(l for l in text.splitlines() if "finish now" in l and "5-valuation.md" in l)
    assert "5-valuation.md" in line


def test_metric_loop_has_the_8_steps():
    text = read(CORE / "3-metrics.md")
    for phrase in ("explain", "Do you know this number?", "file", "hand-calculation.md", "formula",
                   "confirm", "source", "points"):
        assert phrase in text, phrase
    assert "once" in text and "unlocks" in text


def test_definitions_are_in_the_text(guide):
    profile = read(CORE / "2-profile.md")
    assert "run rate" in profile.lower() and "contracted" in profile.lower()
    assert "owner's salary" in read(CORE / "3-metrics.md")
    arr = next(i for i in guide["inputs"] if i["key"] == "arr")
    assert any("run rate" in s for s in arr["explain"])


def test_commands_use_real_scripts_and_options():
    text = "\n".join(read(CORE / n) for n in CORE_FILES)
    for script in set(re.findall(r"scripts/(\w+\.py)", text)):
        assert (SKILL / "scripts" / script).is_file(), script
    for flag in ("--mrr", "--pnl", "--customers", "--preset", "--addbacks", "--fte", "--out", "--data",
                 "--answers", "--result", "--sources", "--gather", "--company", "--markdown", "--mrr-preset",
                 "--pnl-preset", "--customers-preset", "--as-of"):
        assert flag in text, flag


def test_metrics_command_uses_one_preset_per_file():
    """The documented command takes a Stripe MRR file and a QuickBooks P&L in one run (I1)."""
    text = read(CORE / "3-metrics.md")
    command = next(l for l in text.splitlines() if l.startswith("python scripts/metrics_from_files.py"))
    assert "--mrr-preset stripe" in command and "--pnl-preset qbo" in command
    source = read(SKILL / "scripts" / "metrics_from_files.py")
    for flag in re.findall(r"(--[a-z-]+)", command):
        assert f'"{flag}"' in source, flag
    assert "One run takes one preset" not in text
    assert "last full month with `--as-of`" in text


# ---- platform files ----------------------------------------------------------------------------------------

def test_platform_files_point_to_every_core_file_and_data_file():
    for name in ("SKILL.md", "gpt-instructions.md"):
        text = read(SKILL / name)
        for core in CORE_FILES:
            assert f"core/{core}" in text, (name, core)
        for data in ("guide.json", "inputs.json", "ladders.json", "flags.json", "comps.json", "engine.json",
                     "export_presets.json"):
            assert data in text, (name, data)
        for script in ("metrics_from_files.py", "valuate.py", "build_sheet.py"):
            assert script in text, (name, script)


def test_any_ai_prompt_is_the_generator_output():
    """The committed prompt equals the output of tools/build_any_ai_prompt.py. Line endings are normalized."""
    sys.path.insert(0, str(ROOT / "tools"))
    import build_any_ai_prompt
    committed = (SKILL / "any-ai-prompt.md").read_bytes().replace(b"\r\n", b"\n")
    assert committed == build_any_ai_prompt.build(SKILL).encode("utf-8")


def test_any_ai_prompt_inlines_the_core_text():
    prompt = read(SKILL / "any-ai-prompt.md")
    for name in CORE_FILES:
        assert read(CORE / name).strip() in prompt, name


# ---- final review text fixes -------------------------------------------------------------------------------

def test_first_message_shows_once():
    """SKILL.md shows the first message; 1-start shows it only when it was not shown (T5-95)."""
    step = next(l for l in read(CORE / "1-start.md").splitlines() if l.startswith("1. "))
    assert step.startswith("1. If you did not show the first message yet")


def test_points_step_reuses_the_stated_benchmark():
    text = read(CORE / "3-metrics.md")
    step = next(l for l in text.splitlines() if l.startswith("9. Show the points."))
    assert "benchmark that you stated in step 1" in step


def test_output_check_compares_the_unrounded_value():
    """The Summary cell is the valuation rounded to the whole dollar, not the $1,000 value shown in chat."""
    lines = read(CORE / "6-output.md").splitlines()
    step = next(l for l in lines if l.startswith("5. "))
    assert "`valuation` in `result.json`, rounded to the whole dollar" in step
    assert "Do not compare it with the value you showed" in next(l for l in lines if l.startswith("6. "))


def test_hand_calculation_names_the_sde_top_multiple():
    step = next(l for l in read(CORE / "hand-calculation.md").splitlines() if l.startswith("7. Top multiple"))
    assert "SDE" in step and "`p75`" in step
    assert "The EBITDA ceiling does not apply to SDE." in step
