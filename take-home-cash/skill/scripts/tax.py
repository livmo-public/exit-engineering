"""Federal, NIIT, QSBS, and state tax functions for the take-home cash tool.

Each function does the tax math for one year. The engine calls them once per
year and carries the state (cap_left, exemption_left) between years.
Functions never change the dicts they receive; they return new values.
Amounts below 0 count as 0, so no function returns a negative tax.
"""

import json
from datetime import date

import deal
from deal import InputError

NO_QSBS = (0.0, 0.0)
STATE_RATE_KEYS = ("rate", "cg_share", "cg_only_rate", "surtax_rate")
STATE_AMOUNT_KEYS = ("surtax_threshold", "cg_only_exemption")
OVERRIDE_NOTE = "Owner state rate applies to the whole gain."
# A state row key: cg_share applies only to assets acquired after this ISO date.
DATE_RULE_KEY = "cg_share_acquired_after"


def load_rules(path):
    """Read the tax rules file."""
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def _positive(value):
    return value if value > 0 else 0.0


def bracket_tax(x, brackets):
    """Cumulative tax at income x. Brackets are [lower_bound, rate], ascending."""
    income = _positive(x)
    total = 0.0
    for index, (lower, rate) in enumerate(brackets):
        upper = brackets[index + 1][0] if index + 1 < len(brackets) else None
        if income <= lower:
            break
        top = income if upper is None else min(income, upper)
        total += (top - lower) * rate
    return total


def _brackets(rules, kind, filing):
    try:
        return rules["federal"][kind][filing]
    except KeyError as error:
        raise InputError(f"No {kind} brackets for filing status {filing!r}.") from error


def federal_ordinary(amount, other, filing, rules):
    """Extra ordinary income tax from adding amount on top of other income."""
    brackets = _brackets(rules, "ordinary", filing)
    base = _positive(other)
    return bracket_tax(base + _positive(amount), brackets) - bracket_tax(base, brackets)


def federal_cg(normal, rate28, base, filing, rules):
    """Capital gain tax. The 28% part uses its own rate.

    The stack order follows IRC 1(h)(1)(B) and the IRS Schedule D Tax Worksheet: ordinary
    income (base) first, then the 28% gain, then the normal gain. The 0%, 15%, and 20%
    bands apply to the normal gain above base plus the 28% gain.
    """
    brackets = _brackets(rules, "capital_gain", filing)
    start = _positive(base) + _positive(rate28)
    stacked = bracket_tax(start + _positive(normal), brackets) - bracket_tax(start, brackets)
    return stacked + rules["federal"]["rate_28"] * _positive(rate28)


def niit(nii, magi, filing, rules):
    """Net investment income tax."""
    section = rules["federal"]["niit"]
    try:
        threshold = section["threshold"][filing]
    except KeyError as error:
        raise InputError(f"No NIIT threshold for filing status {filing!r}.") from error
    return section["rate"] * min(_positive(nii), _positive(magi - threshold))


def _parse(value):
    return date.fromisoformat(value) if value is not None else None


def qsbs_percent(facts, rules):
    """Return (excluded percent, dollar cap), or (0.0, 0.0) when not eligible.

    QSBS is a US rule, so an owner outside the US gets no exclusion.
    """
    flags = facts["qsbs"]
    eligible = (
        deal.is_us(facts)
        and facts["formation"] == "c_corp"
        and facts["sale_type"] == "stock"
        and all(flags[key] for key in ("original_issuance", "gross_assets_ok", "qualified_business"))
    )
    if not eligible:
        return NO_QSBS
    acquired = date.fromisoformat(facts["acquired"])
    window = None
    for candidate in rules["qsbs"]["windows"]:
        start, end = _parse(candidate["acquired_from"]), _parse(candidate["acquired_to"])
        if (start is None or start <= acquired) and (end is None or acquired <= end):
            window = candidate
            break
    if window is None:
        return NO_QSBS
    years = deal.holding_years(facts)
    percent = None
    for bound, share in window["schedule"]:
        if bound <= years:
            percent = share
    if percent is None:
        return NO_QSBS
    return (float(percent), window["dollar_cap"])


def state_rules_for(facts, rules):
    """Return the state row, or an owner-rate row when overrides.state_rate is set."""
    states = rules["states"]
    real = states.get(facts["state"])
    override = facts["overrides"]["state_rate"]
    if override is not None:
        return {
            "name": "Owner rate",
            "rate": override,
            "cg_share": 1.0,
            "surtax_rate": 0.0,
            "surtax_threshold": 0,
            "surtax_base": "income",
            "cg_only_rate": 0.0,
            "cg_only_exemption": 0,
            "corporate_rate": real["corporate_rate"] if real is not None else 0,
            "qsbs_conforms": False,
            "note": OVERRIDE_NOTE,
            "owner_note": OVERRIDE_NOTE,
        }
    if real is None:
        raise InputError(
            f"State {facts['state']!r} is not in the tax rules. Give an owner state rate."
        )
    return _dated_share(real, facts)


def _dated_share(row, facts):
    """A copy of the state row. cg_share is 1.0 for assets acquired on or before
    cg_share_acquired_after (for example, the Arizona subtraction)."""
    after = row.get(DATE_RULE_KEY)
    if after is not None and date.fromisoformat(facts["acquired"]) <= date.fromisoformat(after):
        return {**row, "cg_share": 1.0}
    return dict(row)


def state_tax(state_cg, ordinary, other, exemption_left, state_rules):
    """State tax for one year. Returns (tax, exemption_left_after)."""
    for key in STATE_RATE_KEYS + STATE_AMOUNT_KEYS:
        if state_rules.get(key) is None:
            raise InputError(
                f"State rate data {key!r} is missing for {state_rules.get('name', 'this state')}. "
                "Give an owner state rate."
            )
    gain = _positive(state_cg)
    income = _positive(ordinary)
    base_other = _positive(other)
    left = _positive(exemption_left)
    total = state_rules["rate"] * (state_rules["cg_share"] * gain + income)
    total += state_rules["cg_only_rate"] * _positive(gain - left)
    if state_rules["surtax_base"] == "capital_gains":
        floor, added = 0.0, gain
    else:
        floor, added = base_other, income + gain
    threshold = state_rules["surtax_threshold"]
    total += state_rules["surtax_rate"] * (
        _positive(floor + added - threshold) - _positive(floor - threshold)
    )
    return (total, _positive(left - gain))
