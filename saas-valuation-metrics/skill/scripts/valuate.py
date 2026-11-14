#!/usr/bin/env python3
"""Python port of the saasvaluation.livmo.com engine 3.0.0.

Function names follow lib/valuation-engine.ts, lib/metrics-config.ts and lib/checklist/*.ts in snake_case.
The rules load from the JSON files in skill/data. Standard library only.

  evaluate(answers, engine)  the public entry point (CLI, build_sheet, the skill): prepare, then valuate.
                             Returns the valuate dict with `entered` and `warnings` filled in.
  prepare(answers, engine)   validates and snaps answers the way the website form does
  valuate(answers, engine)   the raw engine port: no snapping, no range check. Parity tests call this.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ENGINE_VERSION = "3.0.0"
LADDER_MAX_POINTS = 4
NUMBER_MAX_POINTS = 4
FLAG_ANSWERS = ("yes", "no", "unknown")
# Keys that answers.values may hold without a warning. totalRevenue is the website's ARR field (ruling C);
# ebitdaMarginReported is the reported margin that the sheet shows next to the adjusted margin. Neither is scored.
UNSCORED_VALUE_KEYS = frozenset({"totalRevenue", "ebitdaMarginReported"})
FRACTION_WARN_MAX = 1.5

HIGHER_LABELS = ("Meets benchmark", "Near", "Half", "Growing", "Flat or down")
COVERAGE_LABELS = ("Meets benchmark", "Near", "Half", "Some", "None")
LOWER_LABELS = ("Meets benchmark", "Near", "Double", "Triple", "Critical")

GRR_GATE_LABEL = {
    "grr-under-70": "Gross revenue retention under 70%",
    "grr-70-79": "Gross revenue retention 70 to 79%",
    "grr-80-89": "Gross revenue retention 80 to 89%",
}


class InputError(ValueError):
    """An answer is outside the range the form allows. The message names the input, the value, and the range."""


@dataclass(frozen=True)
class Engine:
    inputs: dict
    ladders: list
    flags: list
    comps: dict
    rules: dict


@dataclass(frozen=True)
class Prepared:
    answers: dict
    entered: dict
    warnings: list


# ---------------------------------------------------------------------------------------------
# Loading

def load_engine(data_dir: Path) -> Engine:
    data_dir = Path(data_dir)

    def read(name: str):
        return json.loads((data_dir / name).read_text(encoding="utf-8"))

    return Engine(inputs=read("inputs.json"), ladders=read("ladders.json"), flags=read("flags.json"),
                  comps=read("comps.json"), rules=read("engine.json"))


def _items(engine: Engine) -> list:
    return engine.inputs["inputs"]


def _ladder(engine: Engine, key: str) -> dict:
    return next(l for l in engine.ladders if l["key"] == key)


# ---------------------------------------------------------------------------------------------
# Small helpers

def num(v):
    """A finite number or None, like the engine's num()."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return v if math.isfinite(v) else None


def js_round(x: float) -> int:
    """JavaScript Math.round: halves round toward +infinity, computed without the x + 0.5 float error."""
    f = math.floor(x)
    return f + 1 if x - f >= 0.5 else f


def js_to_fixed(x: float, decimals: int) -> str:
    """JavaScript Number.prototype.toFixed: rounds the exact binary value, a tie goes away from zero."""
    q = Decimal(1).scaleb(-decimals)
    return str(Decimal(x).quantize(q, rounding=ROUND_HALF_UP))


def fmt_num(v) -> str:
    """JavaScript String(number) for the values this engine prints."""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v)


def fmt_multiple(v: float) -> str:
    """JavaScript v.toFixed(2) followed by the multiplication sign."""
    return f"{Decimal(v).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)}×"


def _clean(v):
    return int(v) if isinstance(v, float) and v.is_integer() and abs(v) < 1e15 else v


# ---------------------------------------------------------------------------------------------
# Stages and comps (lib/checklist/stages.ts, comps module)

def stage_for(arr, engine: Engine) -> int:
    safe = arr if (num(arr) is not None and arr > 0) else 0
    return 1 + sum(1 for b in engine.rules["stage_bounds"] if safe >= b)


def _bracket_for(arr, engine: Engine) -> str:
    rows = engine.comps["rows"]
    safe = arr if (num(arr) is not None and arr > 0) else 0
    for r in rows:
        if r["min_revenue"] <= safe < r["max_revenue"]:
            return r["bracket"]
    brackets = list(dict.fromkeys(r["bracket"] for r in rows))
    return brackets[-1] if safe >= rows[-1]["max_revenue"] else brackets[0]


def find_comps_row(arr, method: str, engine: Engine) -> dict:
    bracket = _bracket_for(arr, engine)
    rows = engine.comps["rows"]
    exact = next((r for r in rows if r["bracket"] == bracket and r["method"] == method), None)
    if exact:
        return exact
    fallback = next((r for r in rows if r["bracket"] == bracket and r["method"] == "EBITDA"), None)
    if not fallback:
        raise RuntimeError(f"no comps row for bracket {bracket}")
    return fallback


# ---------------------------------------------------------------------------------------------
# Scoring (lib/metrics-config.ts calculateScore, lib/checklist/ladders.ts, numbers.ts)

def _varies(table: dict, dim: int) -> bool:
    """True when the tiers change with position dim of the key (0 acv, 1 gtm, 2 pricing)."""
    seen: dict = {}
    for k, tiers in table.items():
        parts = k.split("|")
        rest = tuple(p for i, p in enumerate(parts) if i != dim)
        sig = json.dumps(tiers, sort_keys=True)
        if seen.setdefault(rest, sig) != sig:
            return True
    return False


def tiers_for(item: dict, profile: dict) -> list:
    """The scoring tiers of a slider, select or calculated input for this profile.

    Unknown profile values fall back like the website: an ACV other than "<5K" uses the standard tiers,
    an unknown pricing model scores NRR as subscription and the other pricing inputs with no tiers, and
    an unknown go-to-market motion gives no tiers.
    """
    if item.get("tiers") is not None:
        return item["tiers"]
    table = item.get("tiers_by_profile")
    if not table:
        return []
    parts = [k.split("|") for k in table]
    choice = list(parts[0])
    for dim, name in enumerate(("acv", "gtm", "pricing")):
        if not _varies(table, dim):
            continue
        value = profile.get(name)
        allowed = {p[dim] for p in parts}
        if name == "acv":
            choice[dim] = "<5K" if value == "<5K" else "5-10K"
        elif value in allowed:
            choice[dim] = value
        elif name == "pricing" and item["key"] == "nrr":
            choice[dim] = "subscription"
        else:
            return []
    return table["|".join(choice)]


def calculate_score(item: dict, value: float, profile: dict) -> dict:
    if item["kind"] == "select" and value == 0:
        return {"points": 0, "label": "N/A"}
    tiers = tiers_for(item, profile)
    if not tiers:
        return {"points": 0, "label": "N/A"}
    if item["kind"] in ("slider", "calculated"):
        ordered = sorted(tiers, key=lambda t: -t["points"])
        higher_better = ordered[0]["value"] > ordered[-1]["value"]
        for t in ordered:
            if (value >= t["value"]) if higher_better else (value <= t["value"]):
                return {"points": t["points"], "label": t["label"]}
        return {"points": ordered[-1]["points"], "label": ordered[-1]["label"]}
    if item["kind"] == "select":
        hit = next((t for t in tiers if t["points"] == value), None)
        return {"points": hit["points"], "label": hit["label"]} if hit else {"points": 0, "label": "N/A"}
    return {"points": 0, "label": "N/A"}


def effective_value(key: str, values: dict):
    """The value the engine scores for an input, after the consistency rules."""
    raw = num(values.get(key))
    if key == "yearsProfitable":
        margin = num(values.get("ebitdaMargin"))
        if margin is None or margin <= 0:
            return None if raw is None else 0
        return raw
    if key == "ruleOf40":
        growth, margin = num(values.get("growthRate")), num(values.get("ebitdaMargin"))
        if growth is None or margin is None:
            return None
        return growth + margin
    return raw


def _max_points(item: dict, profile: dict) -> int:
    return max((t["points"] for t in tiers_for(item, profile)), default=0)


def score_metric(item: dict, values: dict, profile: dict) -> dict:
    max_points = _max_points(item, profile)
    value = effective_value(item["key"], values)
    answered = value is not None and not (item["kind"] == "select" and value == 0)
    scored = calculate_score(item, value, profile) if answered else {"points": 0, "label": None}
    return {"key": item["key"], "label": item["label"], "kind": item["kind"], "weight": item["weight"],
            "applicable": True, "answered": answered, "points": scored["points"], "max_points": max_points,
            "tier_label": scored["label"], "benchmark": None}


def ladder_required(ladder: dict, stage: int) -> int:
    return ladder["required"][stage - 1]


def ladder_top_rung(ladder: dict) -> int:
    return len(ladder["rungs"]) - 1


def ladder_points(ladder: dict, rung: float, stage: int) -> int:
    req = ladder_required(ladder, stage)
    if req == 0:
        return LADDER_MAX_POINTS
    return max(0, min(LADDER_MAX_POINTS, math.floor((LADDER_MAX_POINTS * rung) / req)))


def score_ladder(item: dict, ladder: dict, values: dict, stage: int) -> dict:
    required = ladder_required(ladder, stage)
    applicable = required > 0
    rung = num(values.get(item["key"]))
    answered = rung is not None
    points = ladder_points(ladder, rung, stage) if answered and applicable else 0
    top = ladder_top_rung(ladder)
    if not answered:
        label = None
    elif points >= LADDER_MAX_POINTS:
        label = "Meets your stage"
    else:
        label = f"Rung {fmt_num(rung)} of {top}"
    return {"key": item["key"], "label": item["label"], "kind": "ladder", "weight": item["weight"],
            "applicable": applicable, "answered": answered, "points": points, "max_points": LADDER_MAX_POINTS,
            "tier_label": label, "benchmark": None, "rung": rung, "required_rung": required, "top_rung": top}


def number_benchmark(item: dict, stage: int):
    return item["bm"][stage - 1]


def number_applicable(item: dict, stage: int) -> bool:
    return number_benchmark(item, stage) > 0


def score_number(item: dict, value: float, stage: int) -> dict:
    bm = number_benchmark(item, stage)
    if item["higher_better"]:
        labels = COVERAGE_LABELS if item["key"] == "contractCoverage" else HIGHER_LABELS
        if value >= bm:
            return {"points": 4, "label": labels[0]}
        if value >= bm * 0.75:
            return {"points": 3, "label": labels[1]}
        if value >= bm * 0.5:
            return {"points": 2, "label": labels[2]}
        if value > 0:
            return {"points": 1, "label": labels[3]}
        return {"points": 0, "label": labels[4]}
    if value <= bm:
        return {"points": 4, "label": LOWER_LABELS[0]}
    if value <= bm * 1.5:
        return {"points": 3, "label": LOWER_LABELS[1]}
    if value <= bm * 2:
        return {"points": 2, "label": LOWER_LABELS[2]}
    if value <= bm * 3:
        return {"points": 1, "label": LOWER_LABELS[3]}
    return {"points": 0, "label": LOWER_LABELS[4]}


def score_number_input(item: dict, values: dict, stage: int) -> dict:
    applicable = number_applicable(item, stage)
    value = num(values.get(item["key"]))
    answered = value is not None
    scored = score_number(item, value, stage) if answered and applicable else {"points": 0, "label": None}
    return {"key": item["key"], "label": item["label"], "kind": "number", "weight": item["weight"],
            "applicable": applicable, "answered": answered, "points": scored["points"],
            "max_points": NUMBER_MAX_POINTS, "tier_label": scored["label"],
            "benchmark": number_benchmark(item, stage)}


def score_inputs(values: dict, profile: dict, stage: int, engine: Engine) -> list:
    out = []
    for item in _items(engine):
        if item["kind"] == "ladder":
            out.append(score_ladder(item, _ladder(engine, item["key"]), values, stage))
        elif item["kind"] == "number":
            out.append(score_number_input(item, values, stage))
        else:
            out.append(score_metric(item, values, profile))
    return out


def compute_rank(values: dict, profile: dict, engine: Engine) -> dict:
    stage = stage_for(num(profile.get("arr")), engine)
    inputs = score_inputs(values, profile, stage, engine)
    total = max_total = answered_w = applicable_w = 0
    for i in inputs:
        if not i["applicable"]:
            continue
        max_total += i["max_points"] * i["weight"]
        applicable_w += i["weight"]
        if not i["answered"]:
            continue
        total += i["points"] * i["weight"]
        answered_w += i["weight"]
    rank = max(0, min(100, js_round(total / max_total * 100))) if max_total > 0 else 0
    coverage = answered_w / applicable_w if applicable_w > 0 else 0
    return {"rank": rank, "total_score": total, "max_total_score": max_total, "coverage": coverage,
            "answered_weight": answered_w, "applicable_weight": applicable_w, "inputs": inputs, "stage": stage}


# ---------------------------------------------------------------------------------------------
# Pricing (lib/valuation-engine.ts)

def profit_weight(margin, engine: Engine) -> float:
    if margin is None or margin <= 0:
        return 0
    return min(1, margin / engine.rules["blend_full_profit_margin"])


def founder_dependent(values: dict) -> bool:
    rung = num(values.get("ownerDependence"))
    return rung is not None and rung <= 1


def geometric(a: float, b: float, t: float) -> float:
    if t <= 0:
        return a
    if t >= 1:
        return b
    if a <= 0:
        return b * t
    return a * math.pow(b / a, t)


def ebitda_ceiling_percentile(stage: int, engine: Engine) -> int:
    return engine.rules["ebitda_ceiling_percentile"][stage - 1]


def ebitda_ceiling(row: dict, stage: int, engine: Engine) -> float:
    return geometric(row["median"], row["p75"], (ebitda_ceiling_percentile(stage, engine) - 50) / 25)


def ceiling_applies(method: str, blended: bool) -> bool:
    return method == "EBITDA" or blended


def top_multiple(row: dict, method: str, stage: int, engine: Engine, blended: bool = False) -> float:
    return ebitda_ceiling(row, stage, engine) if ceiling_applies(method, blended) else row["p75"]


def ceiling_percentile(method: str, stage: int, engine: Engine, blended: bool = False) -> int:
    return ebitda_ceiling_percentile(stage, engine) if ceiling_applies(method, blended) else 75


def interpolate_multiple(rank: float, row: dict, method: str, stage: int, engine: Engine,
                         blended: bool = False) -> float:
    r = max(0, min(100, rank))
    floor = 0.5 * row["p25"]
    top = top_multiple(row, method, stage, engine, blended)
    if r <= 25:
        return geometric(floor, row["p25"], r / 25)
    if r <= 50:
        return geometric(row["p25"], row["median"], (r - 25) / 25)
    if r <= 75:
        return geometric(row["median"], top, (r - 50) / 25)
    return top


def gate_for(grr) -> str:
    if grr is None:
        return "none"
    if grr < 70:
        return "grr-under-70"
    if grr < 80:
        return "grr-70-79"
    if grr < 90:
        return "grr-80-89"
    return "none"


def apply_gate(multiple: float, grr, method: str, row: dict, engine: Engine) -> dict:
    kind = gate_for(grr)
    fixed = engine.rules["fixed_under_70_cap"]
    value = None
    if method == "Revenue":
        if kind == "grr-under-70":
            value = min(fixed["Revenue"], row["p25"])
        if kind == "grr-70-79":
            value = row["median"]
        if kind == "grr-80-89":
            value = math.sqrt(row["median"] * row["p75"])
    else:
        if kind == "grr-under-70":
            value = min(fixed[method], row["p25"])
        if kind == "grr-70-79":
            value = row["p25"]
        if kind == "grr-80-89":
            value = row["median"]
    return {"multiple": multiple if value is None else min(multiple, value), "cap": {"kind": kind, "value": value}}


def flag_applies(flag: dict, stage: int) -> bool:
    return stage in flag["stages"]


def flag_caps(flags: dict, stage: int, method: str, row: dict, engine: Engine) -> list:
    out = []
    fixed = engine.rules["fixed_under_70_cap"]
    for f in engine.flags:
        if not flag_applies(f, stage) or flags.get(f["key"]) != "no":
            continue
        if f["cap"] == "p25":
            value = row["p25"]
        elif f["cap"] == "median":
            value = row["median"]
        else:
            value = min(fixed[method], row["p25"])
        out.append({"source": "flag", "kind": f["key"], "label": f["label"], "value": value,
                    "concern": f["concern"]})
    return out


def price_way(way: str, arr: float, margin, rank_result: dict, grr, flags: dict, engine: Engine,
              blended: bool = False) -> dict:
    base = arr if way == "Revenue" else arr * ((margin or 0) / 100)
    comps = find_comps_row(arr, way, engine)
    stage = rank_result["stage"]
    uncapped = interpolate_multiple(rank_result["rank"], comps, way, stage, engine, blended)
    gated = apply_gate(uncapped, grr, way, comps, engine)
    gates = []
    if gated["cap"]["value"] is not None and gated["cap"]["kind"] != "none":
        gates.append({"source": "grr", "kind": gated["cap"]["kind"], "label": GRR_GATE_LABEL[gated["cap"]["kind"]],
                      "value": gated["cap"]["value"], "concern": "Buyers price retention first."})
    gates.extend(flag_caps(flags, stage, way, comps, engine))
    multiple = uncapped
    for g in gates:
        multiple = min(multiple, g["value"])
    binding = sorted((g for g in gates if g["value"] < uncapped), key=lambda g: g["value"])
    valuation = base * multiple if arr > 0 and rank_result["total_score"] > 0 and base > 0 else 0
    return {"way": way, "base": base, "comps": comps, "uncapped_multiple": uncapped, "multiple": multiple,
            "cap": gated["cap"], "gates": gates, "binding_gates": binding, "valuation": valuation}


def range_half_width_for(coverage: float, engine: Engine) -> float:
    r = engine.rules
    c = max(0, min(1, coverage if math.isfinite(coverage) else 0))
    lo, hi, floor = r["range_half_width_min"], r["range_half_width_max"], r["range_coverage_floor"]
    return lo + (hi - lo) * min(1, (1 - c) / (1 - floor))


# ---------------------------------------------------------------------------------------------
# Concerns

def next_tier_hint(item: dict, points: float, profile: dict):
    """For a slider or calculated input: the next tier up, e.g. "Next tier Excellent at 95% or more."."""
    if item["kind"] in ("select", "ladder", "number"):
        return None
    tiers = tiers_for(item, profile)
    if len(tiers) < 2:
        return None
    ordered = sorted(tiers, key=lambda t: t["points"])
    nxt = next((t for t in ordered if t["points"] > points), None)
    if nxt is None:
        return None
    higher_better = ordered[-1]["value"] > ordered[0]["value"]
    raw_unit = item.get("unit") or ""
    unit = "%" if raw_unit.startswith("%") else (" " + raw_unit.strip() if raw_unit.strip() else "")
    v = nxt["value"]
    text = f"{v:,}" if abs(v) >= 1000 and float(v).is_integer() else fmt_num(v)
    return (f"Next tier {nxt['label']} at {text}{unit} or more." if higher_better
            else f"Next tier {nxt['label']} at {text}{unit} or less.")


def build_concerns(inputs: list, binding_gates: list, coverage: float, stage: int, profile: dict,
                   engine: Engine) -> list:
    max_concerns = engine.rules["max_concerns"]
    by_key = {i["key"]: i for i in _items(engine)}
    out = []
    for g in binding_gates:
        if g["source"] != "flag":
            continue
        out.append({"key": f"flag:{g['kind']}", "kind": "flag", "title": g["label"],
                    "detail": f"Answered no. Caps the multiple at {fmt_multiple(g['value'])}.",
                    "why": g["concern"], "fix": "Resolve before going to market. Buyers find it in diligence.",
                    "points_at_stake": 0})
    if coverage < engine.rules["low_coverage"]:
        blanks = sorted((i for i in inputs if i["applicable"] and not i["answered"]),
                        key=lambda i: -(i["weight"] * i["max_points"]))[:3]
        for i in blanks:
            if len(out) >= max_concerns:
                break
            at = i["max_points"] * i["weight"]
            out.append({"key": f"blank:{i['key']}", "kind": "blank", "title": i["label"],
                        "detail": f"Unanswered. {at} points at stake.", "why": None, "fix": None,
                        "points_at_stake": at})
    gaps = sorted(((i, (i["max_points"] - i["points"]) * i["weight"]) for i in inputs
                   if i["applicable"] and i["answered"] and i["points"] < i["max_points"]),
                  key=lambda p: -p[1])
    for i, gap in gaps:
        if len(out) >= max_concerns:
            break
        item = by_key[i["key"]]
        if i["kind"] == "ladder":
            ladder = _ladder(engine, i["key"])
            req = i["required_rung"]
            out.append({"key": f"gap:{i['key']}", "kind": "gap", "title": i["label"],
                        "detail": (f"Rung {fmt_num(i['rung'])} of {i['top_rung']}. Stage {stage} asks for rung "
                                   f"{req}: \"{ladder['rungs'][req]}\"."),
                        "why": ladder["why"], "fix": ladder["fix"], "points_at_stake": gap})
        elif i["kind"] == "number":
            unit = "%" if (item.get("unit") or "").startswith("%") else ""
            out.append({"key": f"gap:{i['key']}", "kind": "gap", "title": i["label"],
                        "detail": (f"{i['tier_label']}. Stage {stage} benchmark "
                                   f"{'at least' if item['higher_better'] else 'at most'} "
                                   f"{fmt_num(i['benchmark'])}{unit}."),
                        "why": item.get("why"), "fix": item.get("fix"), "points_at_stake": gap})
        else:
            hint = next_tier_hint(item, i["points"], profile)
            out.append({"key": f"gap:{i['key']}", "kind": "gap", "title": i["label"],
                        "detail": (f"{i['tier_label']}, {i['points']} of {i['max_points']} points."
                                   f"{' ' + hint if hint else ''}"),
                        "why": item.get("why"), "fix": item.get("fix"), "points_at_stake": gap})
    return out


# ---------------------------------------------------------------------------------------------
# valuate

def _entered_from(answers: dict, engine: Engine) -> dict:
    values = answers.get("values") or {}
    entered = {"arr": num((answers.get("profile") or {}).get("arr"))}
    for item in _items(engine):
        if item["kind"] == "calculated":
            continue
        v = num(values.get(item["key"]))
        entered[item["key"]] = None if (item["kind"] == "select" and v == 0) else v
    return entered


def valuate(answers: dict, engine: Engine, prepared: Prepared | None = None) -> dict:
    """The raw engine port: scores the answers as given, with no validation or snapping.

    This is the function the parity tests call. Application code calls evaluate() instead.
    """
    profile = answers.get("profile") or {}
    values = answers.get("values") or {}
    flags = answers.get("flags") or {}
    arr = num(profile.get("arr")) or 0
    rr = compute_rank(values, profile, engine)
    rank, stage, coverage, inputs = rr["rank"], rr["stage"], rr["coverage"], rr["inputs"]
    margin = num(values.get("ebitdaMargin"))
    grr = num(values.get("grr"))

    blend = None
    if founder_dependent(values):
        sde = price_way("SDE", arr, margin, rr, grr, flags, engine)
        chosen = sde if sde["base"] > 0 else price_way("Revenue", arr, margin, rr, grr, flags, engine)
        valuation = chosen["valuation"]
    else:
        w = profit_weight(margin, engine)
        if w == 0:
            chosen = price_way("Revenue", arr, margin, rr, grr, flags, engine)
            valuation = chosen["valuation"]
        elif w == 1:
            chosen = price_way("EBITDA", arr, margin, rr, grr, flags, engine)
            valuation = chosen["valuation"]
        else:
            rev = price_way("Revenue", arr, margin, rr, grr, flags, engine, True)
            prof = price_way("EBITDA", arr, margin, rr, grr, flags, engine, True)
            valuation = (1 - w) * rev["valuation"] + w * prof["valuation"]
            blend = {"profit_weight": w, "revenue_valuation": rev["valuation"],
                     "profit_valuation": prof["valuation"]}
            chosen = prof if w >= 0.5 else rev

    multiple = valuation / chosen["base"] if blend and chosen["base"] > 0 else chosen["multiple"]
    multiple = multiple if math.isfinite(multiple) else 0
    half = range_half_width_for(coverage, engine)
    concerns = build_concerns(inputs, chosen["binding_gates"], coverage, stage, profile, engine)
    return {
        "stage": stage, "rank": rank, "coverage": coverage, "method": chosen["way"], "multiple": multiple,
        "valuation": valuation, "low": valuation * (1 - half), "high": valuation * (1 + half),
        "range_half_width": half,
        "binding_gates": [{k: g[k] for k in ("source", "kind", "label", "value", "concern")}
                          for g in chosen["binding_gates"]],
        "concerns": concerns,
        "inputs": inputs,
        "blend": blend,
        "entered": prepared.entered if prepared else _entered_from(answers, engine),
        "warnings": list(prepared.warnings) if prepared else [],
    }


# ---------------------------------------------------------------------------------------------
# prepare: the form's validation, clamp and step rules

def _range_text(item: dict) -> str:
    return f"{fmt_num(item['min'])} to {fmt_num(item['max'])}"


def _need_number(key: str, value) -> float:
    n = num(value)
    if n is None:
        raise InputError(f"{key}: {value!r} is not a number")
    return n


def _snap(value: float, step: float, lo: float, hi: float):
    """The website's snapToStep(clampToRange(v, min, max), min, step) in lib/livmo/format.ts."""
    clamped = min(hi, max(lo, value))
    snapped = lo + js_round((clamped - lo) / step) * step
    decimals = len((fmt_num(step).split(".") + [""])[1])
    return _clean(float(js_to_fixed(snapped, decimals)))


def _impossible(item: dict, n: float) -> bool:
    """True for a value the form could never record: it raises instead of clamping."""
    if item["kind"] in ("select", "ladder"):
        return True
    if item["min"] >= 0 and n < 0:
        return True
    return (item.get("unit") or "").startswith("%") and item["max"] == 100 and n > 100


def _clamp_warning(key: str, n: float, item: dict, recorded) -> str:
    return (f"{key} {fmt_num(n)} is outside the website range {_range_text(item)}. "
            f"The website records {fmt_num(recorded)}.")


def _prepare_profile(profile: dict, engine: Engine, warnings: list) -> dict:
    out = dict(profile)
    arr_spec = next(p for p in engine.inputs["profile"] if p["key"] == "arr")
    if num(profile.get("arr")) is None:
        raise InputError("arr: a number is required (the contracted ARR in dollars)")
    arr = float(profile["arr"])
    if arr < arr_spec["min"]:
        raise InputError(f"arr: {fmt_num(arr)} is outside the allowed range {_range_text(arr_spec)}")
    out["arr"] = _snap(arr, arr_spec["step"], arr_spec["min"], arr_spec["max"])
    if arr > arr_spec["max"]:
        warnings.append(_clamp_warning("arr", arr, arr_spec, out["arr"]))
    for spec in engine.inputs["profile"]:
        if "options" not in spec:
            continue
        v = profile.get(spec["key"])
        allowed = [o["value"] for o in spec["options"]]
        if v is not None and v not in allowed:
            warnings.append(f"Profile {spec['key']} {v!r} is not a form option ({', '.join(allowed)}). "
                            "Scoring uses the nearest fallback rule.")
    return out


def _prepare_value(item: dict, value, warnings: list):
    key = item["key"]
    if value is None:
        return None
    n = _need_number(key, value)
    if item["kind"] == "select":
        if n == 0:
            return None
        allowed = [o["value"] for o in item["options"]]
        if n not in allowed:
            raise InputError(f"{key}: {fmt_num(n)} is not one of the allowed values {allowed}")
        return _clean(n)
    out_of_range = not item["min"] <= n <= item["max"]
    if out_of_range and _impossible(item, n):
        raise InputError(f"{key}: {fmt_num(n)} is outside the allowed range {_range_text(item)}")
    snapped = _snap(n, item["step"], item["min"], item["max"])
    if out_of_range:
        warnings.append(_clamp_warning(key, n, item, snapped))
    elif (item.get("unit") or "").startswith("%") and item["max"] >= 100 and 0 < n <= FRACTION_WARN_MAX:
        pct = fmt_num(round(n * 100, 6))
        warnings.append(f"{key} {fmt_num(n)} looks like a fraction. The input is a percent. The website records "
                        f"{fmt_num(snapped)} percent. Enter {pct} if you mean {pct} percent.")
    return snapped


def prepare(answers: dict, engine: Engine) -> Prepared:
    """Validate answers and apply the form's step and clamp rules.

    Raises InputError only for a value the form cannot record: a percent input with max 100 above 100, a
    negative value on an input with min 0 or more, a ladder rung or select value that does not exist.
    Any other value outside min to max is clamped like the website, with a warning. Also warns for a percent
    input (max 100 or more) from 0 to 1.5, which may be a fraction, and for a profile option outside the form
    list. Select values of 0 become None (unanswered). totalRevenue and ebitdaMarginReported are accepted with
    no warning and are not scored.
    """
    warnings: list = []
    profile = _prepare_profile(answers.get("profile") or {}, engine, warnings)
    raw_values = answers.get("values") or {}
    items = {i["key"]: i for i in _items(engine) if i["kind"] != "calculated"}
    values = {key: _prepare_value(item, raw_values.get(key), warnings) for key, item in items.items()}
    for key in raw_values:
        if key not in items and key not in UNSCORED_VALUE_KEYS:
            warnings.append(f"Ignored {key}: it is not a scored input.")
    raw_flags = answers.get("flags") or {}
    known = [f["key"] for f in engine.flags]
    flags = {}
    for key in known:
        v = raw_flags.get(key)
        v = "unknown" if v is None else v
        if v not in FLAG_ANSWERS:
            raise InputError(f"{key}: {v!r} is not one of {', '.join(FLAG_ANSWERS)}")
        flags[key] = v
    for key in raw_flags:
        if key not in known:
            warnings.append(f"Ignored flag {key}: it is not a deal-breaker question.")
    entered = {"arr": profile["arr"], **values}
    return Prepared(answers={"profile": profile, "values": values, "flags": flags}, entered=entered,
                    warnings=warnings)


def evaluate(answers: dict, engine: Engine) -> dict:
    """The public entry point: prepare() the answers, then valuate() them.

    Returns the valuate() dict plus `entered` (the values as the form records them) and `warnings`.
    """
    prepared = prepare(answers, engine)
    return valuate(prepared.answers, engine, prepared)


# ---------------------------------------------------------------------------------------------
# CLI

def main(argv=None) -> int:
    default_data = Path(__file__).resolve().parent.parent / "data"
    ap = argparse.ArgumentParser(description="Value a SaaS company with engine 3.0.0.")
    ap.add_argument("answers", type=Path, help="answers.json with profile, values and flags")
    ap.add_argument("--data", type=Path, default=default_data, help="folder with the engine JSON files")
    ap.add_argument("--out", type=Path, default=None, help="result.json path; default is standard output")
    args = ap.parse_args(argv)
    try:
        answers = json.loads(args.answers.read_text(encoding="utf-8"))
        result = evaluate(answers, load_engine(args.data))
    except InputError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    text = json.dumps(result, indent=2, ensure_ascii=False)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
