"""Stage gates and owner approvals for the take-home cash skill.

Standard library only. The state is a plain dict saved as progress.json with
deal.save_state and read with deal.load_state.
Functions never change the state they receive; they return new values.

Approval keys are dotted paths: facts.<key>, facts.qsbs.<flag>,
facts.overrides.<key>, offers.<i>.<key>, business.<key>.
"""

import copy
import json
from pathlib import Path

import deal
import engine
import tax
from deal import InputError

STAGES = (1, 2, 3, 4, 5, 6, 7)
APPROVED = "approved"
FILE_STATUSES = ("uploaded", "missing", "not_applicable")
FILE_IDS = ("F1", "F2", "F3", "F4", "F5", "F6")

FACT_APPROVAL_KEYS = tuple(
    [f"facts.{key}" for key in deal.FACT_KEYS if key not in ("qsbs", "overrides")]
    + [f"facts.qsbs.{key}" for key in deal.QSBS_KEYS]
    + [f"facts.overrides.{key}" for key in deal.OVERRIDE_KEYS]
)
QSBS_APPROVAL_KEYS = tuple(f"facts.qsbs.{key}" for key in deal.QSBS_KEYS)
# Overrides may stay blank (None): the tool rate applies.
NULLABLE_FACT_KEYS = tuple(f"facts.overrides.{key}" for key in deal.OVERRIDE_KEYS)
# An unknown basis waits for the stage 5 estimate.
BASIS_KEY = "facts.basis"

# The price, the payment parts, and their terms: read from the offer in stage 4.
OFFER_PART_KEYS = (
    "price", "cash_at_close", "holdback_amount", "holdback_months", "earnout_max",
    "earnout_years", "note_amount", "note_years", "note_rate", "note_after_bank",
    "rollover_value", "retention_amount", "retention_years",
)
BUSINESS_KEYS = ("is_saas", "ttm_revenue", "ttm_ebitda", "growth_rate", "include_exit_value")
KEEP_KEYS = ("business.ttm_ebitda", "business.growth_rate", "business.include_exit_value")

TEXT_START = "The owner saw the start text."
TEXT_FACTS = "Every owner fact has an approved answer."
TEXT_QSBS = "The QSBS facts are false for a company that is not a US C corp."
TEXT_NON_US = "Outside the US, the owner gave all 3 override rates."
TEXT_FILES = "Every file has a status: uploaded, missing, or not applicable."
TEXT_OFFER = "At least 1 offer is in the state."
TEXT_OFFER_CHECK = "Every offer passes the offer check."
TEXT_PARTS = "The owner approved the price and each payment part of every offer."
TEXT_NUMBERS = "The owner approved every number the engine reads."
TEXT_INPUT_CHECK = "The engine runs on the facts and every offer."
TEXT_RESULTS = "The owner saw the results."


def new_state() -> dict:
    """Return a fresh progress state."""
    return {
        "version": 1,
        "stage": 1,
        "start_shown": False,
        "facts": {},
        "files": {},
        "offers": [],
        "business": {},
        "approvals": {},
        "results_shown": False,
    }


def _parse_key(state: dict, key: str) -> list:
    """Split a dotted key into path parts. Raise ValueError for an unknown key."""
    parts = key.split(".") if isinstance(key, str) else []
    head = parts[0] if parts else None
    if head == "facts" and len(parts) == 2 and parts[1] in deal.FACT_KEYS \
            and parts[1] not in ("qsbs", "overrides"):
        return parts
    if head == "facts" and len(parts) == 3 and (
            (parts[1] == "qsbs" and parts[2] in deal.QSBS_KEYS)
            or (parts[1] == "overrides" and parts[2] in deal.OVERRIDE_KEYS)):
        return parts
    if head == "business" and len(parts) == 2 and parts[1] in BUSINESS_KEYS:
        return parts
    if head == "offers" and len(parts) == 3 and parts[2] in deal.OFFER_KEYS + ("name",):
        offers = state.get("offers") or []
        if parts[1].isdigit() and int(parts[1]) < len(offers):
            return [head, int(parts[1]), parts[2]]
        raise ValueError(f"{key}: the state has no offer {parts[1]}.")
    raise ValueError(f"{key!r} is not a key the skill approves.")


def approve(state: dict, key: str, value) -> dict:
    """Return a new state with the value set at the dotted key and the key approved."""
    parts = _parse_key(state, key)
    new = copy.deepcopy(state)
    node = new
    for part in parts[:-1]:
        if isinstance(part, int):
            node = node[part]
        else:
            if not isinstance(node.get(part), (dict, list)):
                node[part] = {}
            node = node[part]
    node[parts[-1]] = copy.deepcopy(value)
    new["approvals"] = {**(state.get("approvals") or {}), key: APPROVED}
    return new


def set_file(state: dict, file_id: str, status: str) -> dict:
    """Return a new state with the status of one file from files.json."""
    if file_id not in FILE_IDS:
        raise ValueError(f"file must be one of {', '.join(FILE_IDS)}. Got {file_id!r}.")
    if status not in FILE_STATUSES:
        raise ValueError(f"status must be one of {', '.join(FILE_STATUSES)}. Got {status!r}.")
    return {**state, "files": {**(state.get("files") or {}), file_id: status}}


def add_offer(state: dict, offer: dict) -> dict:
    """Return a new state with one more offer. The offer parts stay unapproved."""
    return {**state, "offers": list(state.get("offers") or []) + [copy.deepcopy(offer)]}


def _value(state: dict, key: str):
    """The value at a dotted key, or None when the path is missing."""
    node = state
    for part in key.split("."):
        if isinstance(node, list) and part.isdigit() and int(part) < len(node):
            node = node[int(part)]
        elif isinstance(node, dict) and part in node:
            node = node[part]
        else:
            return None
    return node


def _approved(state: dict, key: str) -> bool:
    return (state.get("approvals") or {}).get(key) == APPROVED


def keep_used(state: dict) -> bool:
    """The keep number is used when the business has a TTM EBITDA value."""
    business = state.get("business")
    return isinstance(business, dict) and business.get("ttm_ebitda") is not None


def _offers(state: dict) -> list:
    offers = state.get("offers")
    return offers if isinstance(offers, list) else []


def approval_keys(state: dict) -> list[str]:
    """Every key the owner must approve before the engine runs (the stage 5 gate)."""
    keys = list(FACT_APPROVAL_KEYS)
    for index in range(len(_offers(state))):
        keys.extend(f"offers.{index}.{key}" for key in deal.OFFER_KEYS)
    if keep_used(state):
        keys.extend(KEEP_KEYS)
    return keys


def pending(state: dict) -> list[str]:
    """The keys from approval_keys that the owner has not approved yet."""
    return [key for key in approval_keys(state) if not _approved(state, key)]


def _fact_answered(state: dict, key: str) -> bool:
    if not _approved(state, key):
        return False
    return key in NULLABLE_FACT_KEYS or _value(state, key) is not None


def _facts_done(state: dict) -> bool:
    basis_open = _value(state, BASIS_KEY) is None and not _approved(state, BASIS_KEY)
    keys = [k for k in FACT_APPROVAL_KEYS if not (k == BASIS_KEY and basis_open)]
    return all(_fact_answered(state, key) for key in keys)


def _qsbs_ok(state: dict) -> bool:
    """QSBS is a US rule for a C corp. For any other owner, the 3 QSBS facts are false."""
    country = _value(state, "facts.country")
    us = country is None or deal.normalize_country(country) == "US"
    if us and _value(state, "facts.formation") == "c_corp":
        return True
    return all(_value(state, key) is False for key in QSBS_APPROVAL_KEYS)


def _non_us_ok(state: dict) -> bool:
    """Outside the US the engine has no tax rules, so all 3 override rates must be set."""
    country = _value(state, "facts.country")
    if country is None or deal.normalize_country(country) == "US":
        return True
    return all(_value(state, key) is not None for key in NULLABLE_FACT_KEYS)


def _offer_checks(state: dict) -> bool:
    offers = _offers(state)
    if not offers:
        return False
    try:
        for offer in offers:
            if not isinstance(offer, dict):
                return False
            deal.check_offer(offer)
    except InputError:
        return False
    return True


def _parts_approved(state: dict) -> bool:
    offers = _offers(state)
    return bool(offers) and all(
        _approved(state, f"offers.{i}.{key}") for i in range(len(offers)) for key in OFFER_PART_KEYS)


def _load_json(data_dir: Path, name: str):
    with open(Path(data_dir) / name, encoding="utf-8") as handle:
        return json.load(handle)


def _engine_error(state: dict, data_dir: Path) -> str | None:
    """Run the engine as stages 6 and 7 do. Return its error message, or None when it runs."""
    facts = state.get("facts")
    if not isinstance(facts, dict) or not _offer_checks(state):
        return "The state has no valid facts or offers."
    try:
        rules = tax.load_rules(Path(data_dir) / "tax_rules.json")
        for offer in _offers(state):
            engine.cases(offer, facts, rules)
        if keep_used(state):
            engine.keep_number(state["business"], _offers(state)[0], facts, rules)
    except (InputError, KeyError, TypeError) as error:
        return str(error)
    return None


def _stage1(state: dict, data_dir: Path) -> list[tuple[str, bool]]:
    return [(TEXT_START, state.get("start_shown") is True)]


def _stage2(state: dict, data_dir: Path) -> list[tuple[str, bool]]:
    return [
        (TEXT_FACTS, _facts_done(state)),
        (TEXT_QSBS, _qsbs_ok(state)),
        (TEXT_NON_US, _non_us_ok(state)),
    ]


def _stage3(state: dict, data_dir: Path) -> list[tuple[str, bool]]:
    files = state.get("files") if isinstance(state.get("files"), dict) else {}
    catalog = _load_json(data_dir, "files.json")
    done = all(files.get(entry["id"]) in FILE_STATUSES for entry in catalog)
    return [(TEXT_FILES, done)]


def _stage4(state: dict, data_dir: Path) -> list[tuple[str, bool]]:
    return [
        (TEXT_OFFER, bool(_offers(state))),
        (TEXT_OFFER_CHECK, _offer_checks(state)),
        (TEXT_PARTS, _parts_approved(state)),
    ]


def _stage5(state: dict, data_dir: Path) -> list[tuple[str, bool]]:
    numbers = bool(_offers(state)) and not pending(state)
    error = _engine_error(state, data_dir)
    engine_item = (TEXT_INPUT_CHECK, True) if error is None else (f"{TEXT_INPUT_CHECK} Error: {error}", False)
    return [(TEXT_NUMBERS, numbers), engine_item]


def _stage6(state: dict, data_dir: Path) -> list[tuple[str, bool]]:
    return [(TEXT_RESULTS, state.get("results_shown") is True)]


def _stage7(state: dict, data_dir: Path) -> list[tuple[str, bool]]:
    return []


_GATES = {1: _stage1, 2: _stage2, 3: _stage3, 4: _stage4, 5: _stage5, 6: _stage6, 7: _stage7}


def gate_checklist(state: dict, stage: int, data_dir: Path) -> list[tuple[str, bool]]:
    """The gate checklist for a stage, as (text, passed) pairs. Stage 7 has no gate."""
    if stage not in _GATES:
        raise ValueError(f"stage must be one of {', '.join(map(str, STAGES))}. Got {stage!r}.")
    return _GATES[stage](state if isinstance(state, dict) else {}, data_dir)


def gate_passed(state: dict, stage: int, data_dir: Path) -> bool:
    """True when every item of the stage checklist passes."""
    return all(passed for _, passed in gate_checklist(state, stage, data_dir))
