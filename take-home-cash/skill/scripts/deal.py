"""Deal state, input checks, and case rules for the take-home cash tool.

Functions never change the dicts they receive; they return new values.
"""

import json
from datetime import date
from pathlib import Path


class InputError(ValueError):
    """Raised when an input is missing, out of range, or inconsistent."""


FORMATIONS = ("c_corp", "s_corp", "partnership", "sole")
SALE_TYPES = ("stock", "asset")
FILING_STATUSES = ("single", "mfj", "hoh")
DR_TREATMENTS = ("debt", "working_capital", "none")
FEE_BASES = ("headline", "cash_at_close", "received")
CASES = ("worst", "likely", "best")
HORIZON = 5
PRICE_TOLERANCE = 1

FACT_KEYS = (
    "formation", "sale_type", "country", "state", "filing_status", "other_income",
    "ownership_pct", "acquired", "close_date", "basis", "material_participation",
    "c_to_s_recent", "qsbs", "overrides",
)
QSBS_KEYS = ("original_issuance", "gross_assets_ok", "qualified_business")
OVERRIDE_KEYS = ("federal_cg_rate", "state_rate", "ordinary_rate")
# A hold of 1 year or less needs these owner rates: the tool has no short-term rates.
SHORT_HOLD_KEYS = ("federal_cg_rate", "state_rate")

OFFER_KEYS = (
    "price", "cash_at_close", "holdback_amount", "holdback_months", "holdback_likely_pct",
    "earnout_max", "earnout_years", "earnout_likely_pct", "note_amount", "note_years",
    "note_rate", "note_after_bank", "rollover_value", "retention_amount", "retention_years",
    "wc_peg", "wc_actual", "dr_balance", "dr_treatment", "debt_payoff", "cash_kept",
    "fee_rate", "fee_base", "legal", "accounting", "other_costs", "ordinary_part",
    "corp_asset_basis",
)
# Dollar amounts that must be >= 0.
MONEY_KEYS = (
    "price", "cash_at_close", "holdback_amount", "earnout_max", "note_amount",
    "rollover_value", "retention_amount", "dr_balance",
    "debt_payoff", "cash_kept", "legal", "accounting", "other_costs", "ordinary_part",
    "corp_asset_basis",
)
# Working capital can be negative (for example, deferred revenue inside it).
SIGNED_KEYS = ("wc_peg", "wc_actual")
PERCENT_KEYS = ("holdback_likely_pct", "earnout_likely_pct", "fee_rate", "note_rate")
# (years key, amount key): the years must be 1..HORIZON when the amount is above 0.
YEAR_PAIRS = (
    ("earnout_years", "earnout_max"),
    ("note_years", "note_amount"),
    ("retention_years", "retention_amount"),
)
PART_KEYS = ("cash_at_close", "holdback_amount", "earnout_max", "note_amount", "rollover_value")
# Owner words for the United States. The match ignores case, spaces, and dots.
US_NAMES = ("US", "USA", "UNITEDSTATES", "UNITEDSTATESOFAMERICA")


def normalize_country(value):
    """Return "US" for a United States name such as "usa" or "U.S.", else the trimmed value."""
    if not isinstance(value, str):
        return value
    text = value.strip()
    key = text.upper().replace(".", "").replace(" ", "")
    return "US" if key in US_NAMES else text


def is_us(facts):
    """True when the owner pays tax in the United States."""
    return normalize_country(facts.get("country")) == "US"


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _need_number(data, key, label, low=0.0, high=None):
    value = data[key]
    if not _is_number(value):
        raise InputError(f"{label} must be a number.")
    if value != value or value in (float("inf"), float("-inf")):
        raise InputError(f"{label} must be a finite number.")
    if value < low or (high is not None and value > high):
        bound = f"at least {low:g}" if high is None else f"between {low:g} and {high:g}"
        raise InputError(f"{label} must be {bound}. Got {value}.")


def _need_enum(data, key, allowed):
    if data[key] not in allowed:
        raise InputError(f"{key} must be one of {', '.join(allowed)}. Got {data[key]!r}.")


def _need_bool(data, key, label=None):
    if not isinstance(data[key], bool):
        raise InputError(f"{label or key} must be true or false.")


def _parse_date(value, key):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise InputError(f"{key} must be a date in the form YYYY-MM-DD. Got {value!r}.") from None


def _require_keys(data, keys, label):
    for key in keys:
        if key not in data:
            raise InputError(f"{label} is missing the field {key}.")


def check_facts(facts, rules):
    """Raise InputError when an owner fact is missing or invalid."""
    _require_keys(facts, FACT_KEYS, "The facts")
    for key in FACT_KEYS:
        if facts[key] is None:
            raise InputError(f"The fact {key} is blank. Enter a value.")

    _need_enum(facts, "formation", FORMATIONS)
    _need_enum(facts, "sale_type", SALE_TYPES)
    _need_enum(facts, "filing_status", FILING_STATUSES)
    for key in ("other_income", "basis"):
        _need_number(facts, key, key)
    _need_number(facts, "ownership_pct", "ownership_pct", low=0.0, high=1.0)
    if facts["ownership_pct"] == 0:
        raise InputError("ownership_pct must be above 0 and at most 1. Got 0.")
    for key in ("material_participation", "c_to_s_recent"):
        _need_bool(facts, key)
    if not isinstance(facts["country"], str) or not facts["country"]:
        raise InputError("country must be a country code such as US.")

    acquired = _parse_date(facts["acquired"], "acquired")
    closed = _parse_date(facts["close_date"], "close_date")
    if acquired >= closed:
        raise InputError("acquired must be before close_date.")

    qsbs = facts["qsbs"]
    if not isinstance(qsbs, dict):
        raise InputError("qsbs must hold the 3 QSBS facts.")
    _require_keys(qsbs, QSBS_KEYS, "qsbs")
    for key in QSBS_KEYS:
        _need_bool(qsbs, key, f"qsbs.{key}")

    overrides = facts["overrides"]
    if not isinstance(overrides, dict):
        raise InputError("overrides must hold the 3 rate overrides.")
    _require_keys(overrides, OVERRIDE_KEYS, "overrides")
    for key in OVERRIDE_KEYS:
        if overrides[key] is not None:
            _need_number(overrides, key, f"overrides.{key}", low=0.0, high=1.0)

    short_missing = [key for key in SHORT_HOLD_KEYS if overrides[key] is None]
    if not long_term(facts) and short_missing:
        raise InputError(
            "The tool estimates long-term gain only. You held the shares for 1 year or less "
            "at closing. Ask a tax advisor for a federal capital gain rate and a state rate. "
            "Set both overrides.federal_cg_rate and overrides.state_rate. "
            "Missing: " + ", ".join(short_missing) + "."
        )

    if not is_us(facts):
        missing = [key for key in OVERRIDE_KEYS if overrides[key] is None]
        if missing:
            raise InputError(
                "Outside the US the overrides must all be set. Missing overrides: "
                + ", ".join(missing) + "."
            )
        return

    states = rules["states"]
    if facts["state"] not in states:
        raise InputError(f"state {facts['state']!r} is not in the rules file.")
    if states[facts["state"]]["rate"] is None and overrides["state_rate"] is None:
        raise InputError(
            f"The rules file has no rate for state {facts['state']}. "
            "Set overrides.state_rate."
        )


def check_offer(offer):
    """Raise InputError when an offer is incomplete, out of range, or does not add up."""
    name = offer.get("name", "The offer") if isinstance(offer, dict) else "The offer"
    _require_keys(offer, OFFER_KEYS, name)
    for key in OFFER_KEYS:
        if offer[key] is None:
            raise InputError(f"{name} has a blank field {key}. Enter a value.")

    for key in MONEY_KEYS:
        _need_number(offer, key, key)
    for key in SIGNED_KEYS:
        _need_number(offer, key, key, low=float("-inf"))
    for key in PERCENT_KEYS:
        _need_number(offer, key, key, low=0.0, high=1.0)
    _need_bool(offer, "note_after_bank")
    _need_enum(offer, "dr_treatment", DR_TREATMENTS)
    _need_enum(offer, "fee_base", FEE_BASES)

    for years_key, amount_key in YEAR_PAIRS:
        years = offer[years_key]
        if not _is_int(years) or years < 0 or years > HORIZON:
            raise InputError(f"{years_key} must be a whole number from 0 to {HORIZON}. Got {years!r}.")
        if offer[amount_key] > 0 and years < 1:
            raise InputError(f"{years_key} must be at least 1 when {amount_key} is above 0.")

    months = offer["holdback_months"]
    if not _is_int(months) or months < 0 or months > HORIZON * 12:
        raise InputError(f"holdback_months must be a whole number from 0 to {HORIZON * 12}. Got {months!r}.")

    parts = sum(offer[key] for key in PART_KEYS)
    gap = offer["price"] - parts
    if abs(gap) > PRICE_TOLERANCE:
        side = "above" if gap > 0 else "below"
        raise InputError(
            f"price is {abs(gap):,.0f} dollars {side} the sum of cash_at_close, "
            "holdback_amount, earnout_max, note_amount, and rollover_value. "
            "Fix the price or a part so they match."
        )


def case_offer(offer, case):
    """Return a copy of the offer with the case release, earnout, and retention shares."""
    if case == "worst":
        shares = (0, 0, 0)
    elif case == "likely":
        shares = (offer["holdback_likely_pct"], offer["earnout_likely_pct"], 1)
    elif case == "best":
        shares = (1, 1, 1)
    else:
        raise InputError(f"case must be one of {', '.join(CASES)}. Got {case!r}.")
    scenario = dict(offer)
    scenario["release_pct"], scenario["earnout_pct"], scenario["retention_pct"] = shares
    return scenario


def holding_years(facts):
    """Years from acquired to close_date, using days / 365.25."""
    acquired = _parse_date(facts["acquired"], "acquired")
    closed = _parse_date(facts["close_date"], "close_date")
    return (closed - acquired).days / 365.25


def long_term(facts):
    """True when the owner held the shares more than 1 year at closing.

    The IRS rule: the holding period starts the day after the purchase, so the gain is
    long-term when the sale date is after the first anniversary of the purchase date.
    """
    acquired = _parse_date(facts["acquired"], "acquired")
    closed = _parse_date(facts["close_date"], "close_date")
    if acquired.month == 2 and acquired.day == 29:
        anniversary = date(acquired.year + 1, 2, 28)
    else:
        anniversary = acquired.replace(year=acquired.year + 1)
    return closed > anniversary


def load_state(path):
    """Read a progress file."""
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def save_state(state, path):
    """Write a progress file with sorted keys and LF line ends. Return the path."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(state, indent=2, sort_keys=True) + "\n"
    with open(target, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    return target
