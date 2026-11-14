"""Write the valuation metrics sheet: 4 tabs, values only, no formulas.

build_sheet() takes the result of valuate.evaluate() and writes an .xlsx file. to_markdown() gives the
same 4 tables as Markdown, for chats that cannot run code.

answers is the dict that evaluate() took: {"profile", "values", "flags"}. It may also hold an optional
"addbacks" list, [{"label", "amount", "reason"}], for the EBITDA add-back rows on the Metrics tab. The
reported EBITDA margin may sit in answers["values"]["ebitdaMarginReported"].
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import zipfile
from datetime import date, datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font

sys.path.insert(0, str(Path(__file__).resolve().parent))
import valuate  # noqa: E402

DEFAULT_DATA = Path(__file__).resolve().parent.parent / "data"
WEBSITE_TEXT = "saasvaluation.livmo.com"
WEBSITE_URL = "https://saasvaluation.livmo.com"
LIABILITY_LABEL = "Designed by LIVMO. LIVMO is not responsible for the output."
VALUATION_LABEL = "Owner-prepared estimate, not an appraisal or a fairness opinion."
NEXT_STEP = "Enter these numbers at saasvaluation.livmo.com to save them and track your value over time."
TTM_NOTE = "ARR is more than 25% above TTM revenue. A buyer will ask you to reconcile them."
TTM_RATIO = 1.25
REPORTED_LABEL = "EBITDA margin, reported (not scored)"
REPORTED_KEY = "ebitdaMarginReported"
NOT_ASKED = "not asked at your stage"
REASON_COUNT = 5

TABS = ("Summary", "Metrics", "To gather", "Deal-breakers")
METRICS_HEADER = ("Input", "Exact value", "Value to enter on the website", "Source", "Points", "Max points",
                  "Weight", "Benchmark", "Status")
GATHER_HEADER = ("Input", "File", "Where to find it", "Unlocks")
FLAG_HEADER = ("Deal-breaker", "Your answer", 'Cap if "no"', "Why buyers care")
SUMMARY_HEADER = ("Item", "Value")
FLAG_ANSWER_TEXT = {"yes": "Yes", "no": "No", "unknown": "Not sure"}
PERCENTILE_TEXT = {"p25": "the 25th percentile of deal multiples", "median": "the median of deal multiples"}
DEAL_SOURCE = "a database of private software company sales, 2015 to 2025, software publishers only"

FIXED_DATE = datetime(2026, 1, 1)
CREATOR = "LIVMO"
ZIP_TIME = (2026, 1, 1, 0, 0, 0)
ZIP_SYSTEM_UNIX = 3
ZIP_FILE_MODE = 0o644 << 16
CORE_PROPS = "docProps/core.xml"

_STAR = re.compile(r"\*{1,2}([^*\n]+?)\*{1,2}")
_UNDER = re.compile(r"(?<![\w])_{1,2}([^_\n]+?)_{1,2}(?![\w])")


# ---------------------------------------------------------------------------------------------
# Text helpers

def strip_emphasis(text) -> str:
    """Remove markdown emphasis marks (*x*, **x**, _x_) and keep the words."""
    if not text:
        return ""
    return _UNDER.sub(r"\1", _STAR.sub(r"\1", str(text)))


def safe_text(value):
    """A cell must never start a formula, so a text that starts with = gets a leading apostrophe."""
    if isinstance(value, str) and value.startswith("="):
        return "'" + value
    return value


def cell_text(value) -> str:
    """The text of one cell in the Markdown tables."""
    if value is None:
        return ""
    if isinstance(value, float):
        value = valuate.fmt_num(round(value, 6))
    return str(value).replace("|", "\\|").replace("\n", " ")


def _money(v: float) -> str:
    return f"${valuate.js_round(v):,}"


def _load(data_dir: Path | None) -> dict:
    folder = Path(data_dir) if data_dir else DEFAULT_DATA

    def read(name):
        return json.loads((folder / name).read_text(encoding="utf-8"))

    return {"inputs": read("inputs.json"), "flags": read("flags.json"), "engine": read("engine.json"),
            "ladders": read("ladders.json")}


def form_order_keys(inputs_spec: dict) -> list:
    """The 36 input keys in website form order, from form_order in inputs.json.

    Raises ValueError when form_order is absent or does not hold each input key once. There is no fallback to
    the engine order, because the founder enters the values in the order of the sheet.
    """
    order = inputs_spec.get("form_order") or []
    keys = [k for section in order if section.get("section") != "flags" for k in section.get("keys") or []]
    known = [i["key"] for i in inputs_spec["inputs"]]
    if not keys or len(keys) != len(set(keys)) or sorted(keys) != sorted(known):
        raise ValueError("inputs.json form_order must hold each of the input keys once. Run tools/export_engine.sh.")
    return keys


def _form_inputs(spec: dict) -> list:
    by_key = {i["key"]: i for i in spec["inputs"]["inputs"]}
    return [by_key[k] for k in form_order_keys(spec["inputs"])]


def _label_map(spec: dict) -> dict:
    labels = {p["key"]: p["label"] for p in spec["inputs"]["profile"]}
    labels.update({i["key"]: i["label"] for i in spec["inputs"]["inputs"]})
    return labels


# ---------------------------------------------------------------------------------------------
# Tables. Each table is a list of rows; the first row of each is the header.

def _ttm_check(arr, ttm) -> str:
    if ttm is None:
        return "TTM revenue not given, so ARR is not checked against it."
    if ttm <= 0:
        return "TTM revenue is 0 or below, so ARR is not checked against it."
    if arr is None:
        return "ARR not given, so it is not checked against TTM revenue."
    if arr > TTM_RATIO * ttm:
        return TTM_NOTE
    return "ARR is within 25% of TTM revenue."


def _reason_text(concern: dict) -> str:
    parts = [strip_emphasis(concern.get("title")), strip_emphasis(concern.get("detail")),
             strip_emphasis(concern.get("why")), strip_emphasis(concern.get("fix"))]
    head = f"{parts[0]}:" if parts[0] else ""
    return " ".join(p for p in [head, *parts[1:]] if p)


def _caps_text(result: dict) -> str:
    gates = result.get("binding_gates") or []
    return " ".join(strip_emphasis(g.get("concern") or g.get("label")) for g in gates) or "None"


def summary_table(answers: dict, result: dict, company: str, as_of: date, ttm_revenue) -> list:
    """Rows of (label, value). A row with value None is a label only."""
    arr = valuate.num((answers.get("profile") or {}).get("arr"))
    concerns = result.get("concerns") or []
    rows = [
        SUMMARY_HEADER,
        ("Company", company),
        ("Date", as_of.isoformat()),
        ("Stage", result["stage"]),
        ("Valuation", _money(result["valuation"])),
        ("Range", f"{_money(result['low'])} to {_money(result['high'])}"),
        ("Method", result["method"]),
        ("Multiple", valuate.fmt_multiple(result["multiple"])),
        ("Score out of 100", result["rank"]),
        ("Percent answered", round(result["coverage"] * 100, 1)),
        ("Caps that applied", _caps_text(result)),
    ]
    for n in range(REASON_COUNT):
        rows.append((f"Reason {n + 1}", _reason_text(concerns[n]) if n < len(concerns) else ""))
    rows += [
        ("TTM check", _ttm_check(arr, ttm_revenue)),
        ("Next step", NEXT_STEP),
        ("Website", WEBSITE_TEXT),
        (LIABILITY_LABEL, None),
        (VALUATION_LABEL, None),
        (f"Engine {valuate.ENGINE_VERSION}", None),
    ]
    return rows


def _top_tier_text(item: dict, profile: dict) -> str:
    tiers = valuate.tiers_for(item, profile)
    if len(tiers) < 2:
        return ""
    top = tiers[0]
    way = "or more" if tiers[0]["value"] > tiers[1]["value"] else "or less"
    return f"{top['label']}: {valuate.fmt_num(top['value'])}{item.get('unit') or ''} {way}"


def _benchmark_text(item: dict, row: dict, profile: dict) -> str:
    bm = row.get("benchmark")
    if bm is not None:
        way = "or more" if item.get("higher_better", True) else "or less"
        return f"{valuate.fmt_num(bm)}{item.get('unit') or ''} {way}"
    if item["kind"] in ("slider", "calculated"):
        return _top_tier_text(item, profile)
    return ""


def _source_text(source: dict | None, answered: bool, fallback: str = "told") -> str:
    if not answered:
        return ""
    source = source or {}
    kind = source.get("source") or fallback
    detail = source.get("detail")
    return f"{kind}: {detail}" if detail else kind


def _option_label(options: list, value):
    return next((o["label"] for o in options or [] if o["value"] == value), None)


def _website_value(item: dict, entered, spec: dict):
    """The value as the website shows it: a select as "3: label", a ladder as "rung: label", a number as is."""
    if entered is None:
        return None
    if item["kind"] == "select":
        label = _option_label(item.get("options"), entered)
    elif item["kind"] == "ladder":
        rungs = next((l["rungs"] for l in spec["ladders"] if l["key"] == item["key"]), [])
        label = rungs[int(entered)] if float(entered).is_integer() and 0 <= int(entered) < len(rungs) else None
    else:
        return entered
    return f"{valuate.fmt_num(entered)}: {label}" if label else entered


def _profile_rows(spec: dict, answers: dict, result: dict, sources: dict) -> list:
    profile = answers.get("profile") or {}
    entered = result.get("entered") or {}
    rows = []
    for field in spec["inputs"]["profile"]:
        key = field["key"]
        raw = profile.get(key)
        answered = raw is not None
        if key == "arr":
            shown = entered.get("arr", raw)
        else:
            shown = _option_label(field.get("options"), raw) or raw
        rows.append((field["label"], raw, shown, _source_text(sources.get(key), answered), None, None, None,
                    "", "answered" if answered else "missing"))
    return rows


def _input_row(item: dict, row: dict, answers: dict, result: dict, sources: dict, spec: dict) -> tuple:
    key = item["key"]
    profile = answers.get("profile") or {}
    exact = valuate.num((answers.get("values") or {}).get(key))
    entered = _website_value(item, (result.get("entered") or {}).get(key), spec)
    answered = bool(row["answered"])
    if not row["applicable"]:
        status = NOT_ASKED
    else:
        status = "answered" if answered else "missing"
    fallback = "calculated" if item["kind"] == "calculated" else "told"
    points = row["points"] if answered else None
    return (item["label"], exact, entered, _source_text(sources.get(key), answered, fallback), points,
            row["max_points"], item["weight"], _benchmark_text(item, row, profile), status)


def metrics_table(spec: dict, answers: dict, result: dict, sources: dict) -> list:
    """The Metrics rows: profile, then the inputs in website form order, then the add-backs (ruling D)."""
    rows = [METRICS_HEADER, *_profile_rows(spec, answers, result, sources)]
    by_key = {r["key"]: r for r in result["inputs"]}
    reported = valuate.num((answers.get("values") or {}).get(REPORTED_KEY))
    for item in _form_inputs(spec):
        rows.append(_input_row(item, by_key[item["key"]], answers, result, sources, spec))
        if item["key"] == "ebitdaMargin":
            rows.append((REPORTED_LABEL, reported, None, _source_text(sources.get(REPORTED_KEY), reported is not None),
                         None, None, None, "", "answered" if reported is not None else "missing"))
    for add in answers.get("addbacks") or []:
        reason = add.get("reason") or ""
        rows.append((f"Add-back: {add.get('label', '')}", add.get("amount"), None, f"told: {reason}".strip(),
                     None, None, None, "", "answered"))
    return rows


def gather_table(spec: dict, to_gather: list) -> list:
    labels = _label_map(spec)
    rows = [GATHER_HEADER]
    for g in to_gather:
        unlocks = ", ".join(labels.get(k, k) for k in g.get("unlocks") or [])
        rows.append((labels.get(g["key"], g["key"]), g.get("file", ""), g.get("where", ""), unlocks))
    return rows


def _cap_words(flag: dict, spec: dict) -> str:
    if flag["cap"] == "under70":
        fixed = spec["engine"]["fixed_under_70_cap"]
        return (f"Caps the multiple at {fixed['Revenue']}x revenue, or {fixed['EBITDA']}x EBITDA or SDE")
    return f"Caps the multiple at {PERCENTILE_TEXT[flag['cap']]}"


def flag_table(spec: dict, answers: dict | None, stage: int | None) -> list:
    rows = [FLAG_HEADER]
    given = (answers or {}).get("flags") or {}
    for flag in spec["flags"]:
        if stage is None:
            answer = None
        elif stage not in flag["stages"]:
            answer = NOT_ASKED
        else:
            answer = FLAG_ANSWER_TEXT.get(given.get(flag["key"]), "not answered")
        rows.append((flag["label"], answer, _cap_words(flag, spec), flag["concern"]))
    return rows


def empty_tables(spec: dict) -> dict:
    """The template layout: labels and fixed text, with every value column empty."""
    metrics = [METRICS_HEADER]
    for field in spec["inputs"]["profile"]:
        metrics.append((field["label"],) + (None,) * 8)
    for item in _form_inputs(spec):
        metrics.append((item["label"], None, None, None, None, None, item["weight"], None, None))
        if item["key"] == "ebitdaMargin":
            metrics.append((REPORTED_LABEL,) + (None,) * 8)
    summary = [SUMMARY_HEADER] + [(label, None) for label in (
        "Company", "Date", "Stage", "Valuation", "Range", "Method", "Multiple", "Score out of 100",
        "Percent answered", "Caps that applied", *(f"Reason {n}" for n in range(1, REASON_COUNT + 1)),
        "TTM check")]
    summary += [("Next step", NEXT_STEP), ("Website", WEBSITE_TEXT), (LIABILITY_LABEL, None),
                (VALUATION_LABEL, None), (f"Engine {valuate.ENGINE_VERSION}", None)]
    return {"Summary": summary, "Metrics": metrics, "To gather": [GATHER_HEADER],
            "Deal-breakers": flag_table(spec, None, None)}


def all_tables(answers: dict, result: dict, sources: dict, to_gather: list, company: str, as_of: date,
               ttm_revenue, spec: dict) -> dict:
    return {
        "Summary": summary_table(answers, result, company, as_of, ttm_revenue),
        "Metrics": metrics_table(spec, answers, result, sources),
        "To gather": gather_table(spec, to_gather),
        "Deal-breakers": flag_table(spec, answers, result["stage"]),
    }


# ---------------------------------------------------------------------------------------------
# Workbook

WIDTHS = {
    "Summary": (34, 110),
    "Metrics": (46, 16, 20, 44, 9, 11, 9, 34, 24),
    "To gather": (46, 40, 40, 70),
    "Deal-breakers": (58, 24, 60, 80),
}


def fix_save_time(path: Path) -> None:
    """Rewrite the saved file with fixed times, so that a rebuild gives the same bytes."""
    with zipfile.ZipFile(path) as source:
        entries = [(info.filename, source.read(info.filename)) for info in source.infolist()]
    stamp = FIXED_DATE.strftime("%Y-%m-%dT%H:%M:%SZ").encode()
    temp = path.with_name(path.name + ".tmp")
    with zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as target:
        for name, data in entries:
            if name == CORE_PROPS:
                data = re.sub(rb"(<dcterms:modified[^>]*>)[^<]*", rb"\g<1>" + stamp, data)
            info = zipfile.ZipInfo(name, date_time=ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = ZIP_SYSTEM_UNIX
            info.external_attr = ZIP_FILE_MODE
            target.writestr(info, data)
    os.replace(temp, path)


def write_workbook(tables: dict, out: Path) -> Path:
    """Write the 4 tables to an .xlsx file with a fixed save time."""
    wb = Workbook()
    wb.remove(wb.active)
    wb.properties.creator = CREATOR
    wb.properties.created = FIXED_DATE
    wb.properties.modified = FIXED_DATE
    for name in TABS:
        ws = wb.create_sheet(name)
        for r, row in enumerate(tables[name], start=1):
            for c, value in enumerate(row, start=1):
                cell = ws.cell(row=r, column=c, value=safe_text(value))
                cell.alignment = Alignment(wrap_text=True, vertical="top")
                if r == 1:
                    cell.font = Font(bold=True)
            if name == "Summary" and row[0] == "Website":
                link = ws.cell(row=r, column=2)
                link.hyperlink = WEBSITE_URL
                link.font = Font(color="0563C1", underline="single")
        for c, width in enumerate(WIDTHS[name], start=1):
            ws.column_dimensions[ws.cell(row=1, column=c).column_letter].width = width
        ws.freeze_panes = "A2"
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    fix_save_time(out)
    return out


def build_sheet(answers: dict, result: dict, sources: dict, to_gather: list, company: str, as_of: date,
                ttm_revenue, out: Path, data_dir: Path | None = None) -> Path:
    """Write the sheet for one company and return its path."""
    spec = _load(data_dir)
    return write_workbook(all_tables(answers, result, sources, to_gather, company, as_of, ttm_revenue, spec),
                          Path(out))


# ---------------------------------------------------------------------------------------------
# Markdown

def _md_table(rows: list) -> str:
    head, body = rows[0], rows[1:]
    lines = ["| " + " | ".join(cell_text(h) for h in head) + " |", "|" + "---|" * len(head)]
    lines += ["| " + " | ".join(cell_text(v) for v in row) + " |" for row in body]
    return "\n".join(lines)


def to_markdown(answers: dict, result: dict, sources: dict, to_gather: list, company: str, as_of: date,
                ttm_revenue, data_dir: Path | None = None) -> str:
    """The same 4 tables as Markdown, in the order of the template."""
    spec = _load(data_dir)
    tables = all_tables(answers, result, sources, to_gather, company, as_of, ttm_revenue, spec)
    summary = [(label, f"[{WEBSITE_TEXT}]({WEBSITE_URL})" if label == "Website" else value)
               for label, value in tables["Summary"]]
    tables = {**tables, "Summary": summary}
    parts = [f"# SaaS valuation metrics: {company}", ""]
    for name in TABS:
        parts += [f"## {name}", "", _md_table(tables[name]), ""]
    return "\n".join(parts)


# ---------------------------------------------------------------------------------------------
# CLI

def _read(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Write the valuation metrics sheet.")
    ap.add_argument("--answers", type=Path, required=True)
    ap.add_argument("--result", type=Path, required=True, help="result.json from valuate.py")
    ap.add_argument("--sources", type=Path, default=None, help="JSON: key to {source, detail}")
    ap.add_argument("--gather", type=Path, default=None, help="JSON list of {key, file, where, unlocks}")
    ap.add_argument("--company", required=True)
    ap.add_argument("--out", type=Path, default=None, help="the .xlsx file to write")
    ap.add_argument("--ttm", type=float, default=None, help="TTM revenue for the ARR check")
    ap.add_argument("--as-of", default=None, help="date as YYYY-MM-DD; default is today")
    ap.add_argument("--data", type=Path, default=None, help="folder with the engine JSON files")
    ap.add_argument("--markdown", action="store_true", help="print the 4 tables as Markdown")
    args = ap.parse_args(argv)
    if not args.out and not args.markdown:
        ap.error("give --out, --markdown, or both")
    answers, result = _read(args.answers), _read(args.result)
    sources = _read(args.sources) if args.sources else {}
    gather = _read(args.gather) if args.gather else []
    as_of = date.fromisoformat(args.as_of) if args.as_of else date.today()
    if args.out:
        print(build_sheet(answers, result, sources, gather, args.company, as_of, args.ttm, args.out, args.data))
    if args.markdown:
        print(to_markdown(answers, result, sources, gather, args.company, as_of, args.ttm, args.data))
    return 0


if __name__ == "__main__":
    sys.exit(main())
