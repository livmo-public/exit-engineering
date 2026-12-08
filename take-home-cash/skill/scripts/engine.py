"""Take-home cash engine: the reference math for the workbook.

The per-year math follows steps 1 to 17 of the plan, line for line, for years
0 (closing day) to 5. The workbook writes the same math as Excel formulas, and a
test compares the two cell by cell. Nothing is rounded here.
Functions never change the dicts they receive; they return new values.
"""

import copy
import math
from dataclasses import dataclass
from typing import Any, NamedTuple

import deal
import tax
from deal import InputError

YEAR_LINES = (
    "gross", "adj", "proceeds", "interest", "retention", "fees", "corp_tax", "owner_sale",
    "gain", "ord_sale", "cg", "excl", "rate28", "normal", "ordinary", "fed_ord", "fed_cg",
    "niit", "state", "tax", "cash",
)
YEARS = tuple(range(deal.HORIZON + 1))

TERM_CHANGES = (
    ("asset_to_stock", "Stock sale instead of asset sale"),
    ("stock_to_asset", "Asset sale instead of stock sale"),
    ("holdback_half", "Holdback cut by half"),
    ("earnout_half_to_cash", "Half the earnout moved to cash at close"),
    ("dr_not_debt", "Deferred revenue not deducted as debt"),
    ("peg_to_actual", "Peg set to the actual working capital"),
    ("note_to_cash", "Seller note moved to cash at close"),
    ("fee_cash_only", "Advisor fee on cash at close only"),
    ("qsbs_met", "QSBS met (the value of the exclusion)"),
)

FLAG_NOTE_AFTER_BANK = (
    "The seller note is paid after the bank loan. "
    "If the business cannot pay the bank, the note can stop."
)
# Every flag that states a tax effect ends with TAX_LABEL. The seller note flag is about
# payment risk, so it has no label.
TAX_LABEL = "Estimate. Confirm with a tax advisor."
FLAG_C_TO_S = (
    "C to S conversion in the last 5 years: built-in gains tax can apply. " + TAX_LABEL
)
FLAG_ROLLOVER = (
    "Rollover equity is present. It is not cash. "
    "The estimate puts no tax on it at closing. " + TAX_LABEL
)
FLAG_C_CORP_ASSET = (
    "C corp asset sale: the corporation pays tax on the sale, "
    "and the owner pays tax again on the payout (two levels of tax). " + TAX_LABEL
)
FLAG_QSBS = (
    "QSBS applied: part of the gain has no federal tax. Confirm that the stock qualifies. "
    + TAX_LABEL
)
FLAG_OVERRIDE = (
    "Owner rate override used: an owner rate replaces the estimate for that tax. " + TAX_LABEL
)
FLAG_OVERRIDE_NIIT = (
    "Owner capital gain rate used: the tool adds no net investment income tax. "
    "Include the 3.8% net investment income tax in your rate when it applies. " + TAX_LABEL
)
FLAG_STATE_QSBS = (
    "Your state may tax the gain that the federal QSBS rule excludes. " + TAX_LABEL
)
# The state note flag is this prefix, the owner_note of the state row, a space, and TAX_LABEL.
# An empty owner_note gives no flag. The research "note" stays on the Tax rules tab only.
FLAG_STATE_NOTE = "State note: "

# The exit value is taxed as an all-cash stock sale with no adjustments and no costs.
EXIT_ZERO_KEYS = (
    "holdback_amount", "earnout_max", "note_amount", "rollover_value", "retention_amount",
    "wc_peg", "wc_actual", "dr_balance", "debt_payoff", "cash_kept", "fee_rate", "legal",
    "accounting", "other_costs", "ordinary_part", "corp_asset_basis",
)


@dataclass(frozen=True)
class Result:
    years: tuple
    closing_cash: float
    total_cash: float
    total_tax: float
    total_fees: float
    rollover_value: float
    cash_kept: float
    flags: tuple


@dataclass(frozen=True)
class Effect:
    id: str
    label: str
    closing_delta: float
    total_delta: float


@dataclass(frozen=True)
class Keep:
    profit_after_tax: tuple
    total: float
    exit_value_after_tax: float | None


@dataclass(frozen=True)
class _Context:
    own: float
    other: float
    filing: str
    rules: dict
    state_rules: dict
    overrides: dict
    c_corp_asset: bool
    pass_asset: bool
    corp_rate: float
    qsbs_p: float
    gain_is_nii: bool
    is_us: bool


class _Carry(NamedTuple):
    basis: float
    corp_basis: float
    cap: float
    exemption: float


def _state_corporate_rate(facts: dict, rules: dict) -> float:
    """State corporate rate from the real state row. A missing rate raises InputError."""
    row = rules["states"].get(facts["state"])
    rate = row.get("corporate_rate") if row is not None else None
    if rate is None:
        raise InputError(
            f"The rules file has no corporate rate for state {facts['state']}. "
            "A C corp needs that rate."
        )
    return rate


def _corporate_rate(facts: dict, rules: dict) -> float:
    return rules["federal"]["corporate_rate"] + _state_corporate_rate(facts, rules)


def _context(facts: dict, rules: dict) -> _Context:
    c_corp = facts["formation"] == "c_corp"
    asset = facts["sale_type"] == "asset"
    return _Context(
        own=facts["ownership_pct"],
        other=facts["other_income"],
        filing=facts["filing_status"],
        rules=rules,
        state_rules=tax.state_rules_for(facts, rules),
        overrides=facts["overrides"],
        c_corp_asset=c_corp and asset,
        pass_asset=(not c_corp) and asset,
        corp_rate=_corporate_rate(facts, rules) if c_corp and asset else 0.0,
        qsbs_p=tax.qsbs_percent(facts, rules)[0],
        gain_is_nii=c_corp or not facts["material_participation"],
        is_us=deal.is_us(facts),
    )


def _first_carry(offer: dict, facts: dict, ctx: _Context) -> _Carry:
    percent, dollar_cap = tax.qsbs_percent(facts, ctx.rules)
    cap = max(dollar_cap, 10 * facts["basis"]) if percent > 0 else 0.0
    return _Carry(
        basis=facts["basis"],
        corp_basis=offer["corp_asset_basis"],
        cap=cap,
        exemption=ctx.state_rules.get("cg_only_exemption") or 0,
    )


def _spread(amount: float, years: int, t: int) -> float:
    """Equal yearly part of amount in years 1..years. A year count of 0 gives nothing."""
    return amount / years if years > 0 and 1 <= t <= years else 0.0


def _later_gross(t: int, s: dict) -> float:
    """Step 2 for t >= 1: holdback release, earnout, and note principal."""
    holdback_year = max(1, math.ceil(s["holdback_months"] / 12))
    holdback = s["holdback_amount"] * s["release_pct"] if t == holdback_year else 0.0
    earnout = _spread(s["earnout_max"] * s["earnout_pct"], s["earnout_years"], t)
    principal = _spread(s["note_amount"], s["note_years"], t)
    return holdback + earnout + principal


def _note_balance(t: int, s: dict) -> float:
    """Note balance at the start of year t (t >= 1)."""
    years = s["note_years"]
    if years == 0 or t < 1 or t > years:
        return 0.0
    return s["note_amount"] - (t - 1) * s["note_amount"] / years


def _fees(t: int, s: dict, gross: float) -> float:
    """Step 6."""
    rate, base = s["fee_rate"], s["fee_base"]
    if base == "received":
        fee = rate * gross
    elif t == 0:
        fee = rate * (s["price"] if base == "headline" else s["cash_at_close"])
    else:
        fee = 0.0
    if t == 0:
        fee += s["legal"] + s["accounting"] + s["other_costs"]
    return fee


def _payments(t: int, s: dict) -> dict:
    """Steps 1 to 6."""
    if t == 0:
        dr_debt = s["dr_balance"] if s["dr_treatment"] == "debt" else 0
        adj = (s["wc_actual"] - s["wc_peg"]) - dr_debt - s["debt_payoff"]
        gross = s["cash_at_close"]
    else:
        adj = 0.0
        gross = _later_gross(t, s)
    return {
        "gross": gross,
        "adj": adj,
        "proceeds": gross + adj,
        "interest": s["note_rate"] * _note_balance(t, s),
        "retention": _spread(s["retention_amount"] * s["retention_pct"], s["retention_years"], t),
        "fees": _fees(t, s, gross),
    }


def _sale(t: int, s: dict, pay: dict, ctx: _Context, carry: _Carry) -> tuple[dict, _Carry]:
    """Steps 7 to 10. Returns the sale lines and the new carry."""
    net = pay["proceeds"] - pay["fees"]
    corp_tax, corp_basis = 0.0, carry.corp_basis
    if ctx.c_corp_asset:
        corp_gain = max(0.0, net - corp_basis)
        corp_basis = corp_basis - min(corp_basis, max(0.0, net))
        corp_tax = corp_gain * ctx.corp_rate
    owner_sale = ctx.own * (net - corp_tax)
    gain = max(0.0, owner_sale - carry.basis)
    basis = carry.basis - min(carry.basis, max(0.0, owner_sale))
    ord_sale = min(ctx.own * s["ordinary_part"], gain) if ctx.pass_asset and t == 0 else 0.0
    cg = gain - ord_sale
    if ctx.qsbs_p > 0:
        elig = min(cg, carry.cap)
        excl, rate28, normal = ctx.qsbs_p * elig, (1 - ctx.qsbs_p) * elig, cg - elig
    else:
        elig, excl, rate28, normal = 0.0, 0.0, 0.0, cg
    lines = {
        "corp_tax": corp_tax, "owner_sale": owner_sale, "gain": gain, "ord_sale": ord_sale,
        "cg": cg, "excl": excl, "rate28": rate28, "normal": normal,
    }
    return lines, carry._replace(basis=basis, corp_basis=corp_basis, cap=carry.cap - elig)


def _federal(ordinary: float, normal: float, rate28: float, interest: float,
             ctx: _Context) -> tuple[float, float, float]:
    """Steps 12, 13, and the federal overrides of step 15."""
    rules, other, filing = ctx.rules, ctx.other, ctx.filing
    fed_ord = tax.federal_ordinary(ordinary, other, filing, rules)
    fed_cg = tax.federal_cg(normal, rate28, other + ordinary, filing, rules)
    nii = ctx.own * interest + (normal + rate28 if ctx.gain_is_nii else 0.0)
    magi = other + ordinary + normal + rate28
    niit = tax.niit(nii, magi, filing, rules)
    if ctx.overrides["federal_cg_rate"] is not None:
        fed_cg = ctx.overrides["federal_cg_rate"] * (normal + rate28)
        niit = 0.0
    if ctx.overrides["ordinary_rate"] is not None:
        fed_ord = ctx.overrides["ordinary_rate"] * ordinary
    return fed_ord, fed_cg, niit


def _state(cg: float, normal: float, rate28: float, ordinary: float, ctx: _Context,
           exemption: float) -> tuple[float, float]:
    """Step 14 and the state override of step 15. Returns (state tax, exemption left)."""
    state_cg = normal + rate28 if ctx.state_rules["qsbs_conforms"] else cg
    if ctx.overrides["state_rate"] is not None:
        return ctx.overrides["state_rate"] * (state_cg + ordinary), exemption
    return tax.state_tax(state_cg, ordinary, ctx.other, exemption, ctx.state_rules)


def _year(t: int, s: dict, ctx: _Context, carry: _Carry) -> tuple[dict, _Carry]:
    """All 21 lines for year t. Returns the year dict and the new carry."""
    pay = _payments(t, s)
    sale, carry = _sale(t, s, pay, ctx, carry)
    own_interest = ctx.own * pay["interest"]
    ordinary = pay["retention"] + own_interest + sale["ord_sale"]
    fed_ord, fed_cg, niit = _federal(
        ordinary, sale["normal"], sale["rate28"], pay["interest"], ctx)
    state, exemption = _state(
        sale["cg"], sale["normal"], sale["rate28"], ordinary, ctx, carry.exemption)
    total_tax = fed_cg + fed_ord + niit + state
    values = {
        **pay, **sale, "ordinary": ordinary, "fed_ord": fed_ord, "fed_cg": fed_cg,
        "niit": niit, "state": state, "tax": total_tax,
        "cash": sale["owner_sale"] + own_interest + pay["retention"] - total_tax,
    }
    return {line: values[line] for line in YEAR_LINES}, carry._replace(exemption=exemption)


def _flags(offer: dict, facts: dict, ctx: _Context) -> tuple:
    checks = (
        (offer["note_amount"] > 0 and offer["note_after_bank"], FLAG_NOTE_AFTER_BANK),
        (facts["c_to_s_recent"], FLAG_C_TO_S),
        (offer["rollover_value"] > 0, FLAG_ROLLOVER),
        (ctx.c_corp_asset, FLAG_C_CORP_ASSET),
        (ctx.qsbs_p > 0, FLAG_QSBS),
        (any(value is not None for value in facts["overrides"].values()), FLAG_OVERRIDE),
        (ctx.is_us and ctx.gain_is_nii and ctx.overrides["federal_cg_rate"] is not None,
         FLAG_OVERRIDE_NIIT),
        (ctx.qsbs_p > 0 and not ctx.state_rules["qsbs_conforms"], FLAG_STATE_QSBS),
    )
    note = ctx.state_rules.get("owner_note") or ""
    flags = tuple(text for active, text in checks if active)
    return flags + ((f"{FLAG_STATE_NOTE}{note} {TAX_LABEL}",) if note else ())


def evaluate(offer: dict, facts: dict, rules: dict, case: str = "likely") -> Result:
    """Take-home cash for one offer in one case, years 0 to 5."""
    deal.check_facts(facts, rules)
    deal.check_offer(offer)
    scenario = deal.case_offer(offer, case)
    ctx = _context(facts, rules)
    carry = _first_carry(offer, facts, ctx)
    years = []
    for t in YEARS:
        line, carry = _year(t, scenario, ctx, carry)
        years.append(line)
    return Result(
        years=tuple(years),
        closing_cash=years[0]["cash"],
        total_cash=sum(year["cash"] for year in years),
        total_tax=sum(year["tax"] for year in years),
        total_fees=sum(year["fees"] for year in years),
        rollover_value=ctx.own * offer["rollover_value"],
        cash_kept=ctx.own * offer["cash_kept"],
        flags=_flags(offer, facts, ctx),
    )


def cases(offer: dict, facts: dict, rules: dict) -> dict[str, Result]:
    """Worst, likely, and best results for one offer."""
    return {case: evaluate(offer, facts, rules, case) for case in deal.CASES}


def _move_to_cash(offer: dict, key: str, amount: float) -> dict:
    return dict(offer, **{key: offer[key] - amount,
                          "cash_at_close": offer["cash_at_close"] + amount})


_TERM_RULES = {
    "asset_to_stock": lambda o, f: (o, dict(f, sale_type="stock")),
    "stock_to_asset": lambda o, f: (o, dict(f, sale_type="asset")),
    "holdback_half": lambda o, f: (_move_to_cash(o, "holdback_amount", o["holdback_amount"] / 2), f),
    "earnout_half_to_cash": lambda o, f: (_move_to_cash(o, "earnout_max", o["earnout_max"] / 2), f),
    "dr_not_debt": lambda o, f: (
        dict(o, dr_treatment="none") if o["dr_treatment"] == "debt" else o, f),
    "peg_to_actual": lambda o, f: (dict(o, wc_peg=o["wc_actual"]), f),
    "note_to_cash": lambda o, f: (_move_to_cash(o, "note_amount", o["note_amount"]), f),
    "fee_cash_only": lambda o, f: (dict(o, fee_base="cash_at_close"), f),
    "qsbs_met": lambda o, f: (o, dict(f, qsbs={key: True for key in deal.QSBS_KEYS})),
}


def apply_term(term_id: str, offer: dict, facts: dict) -> tuple[dict, dict]:
    """Return (new offer, new facts) with one term changed. The inputs stay as they are."""
    rule = _TERM_RULES.get(term_id)
    if rule is None:
        known = ", ".join(term for term, _ in TERM_CHANGES)
        raise InputError(f"term must be one of {known}. Got {term_id!r}.")
    new_offer, new_facts = rule(offer, facts)
    return copy.deepcopy(new_offer), copy.deepcopy(new_facts)


def _term_applies(term_id: str, facts: dict) -> bool:
    if term_id == "asset_to_stock":
        return facts["sale_type"] == "asset"
    if term_id == "stock_to_asset":
        return facts["sale_type"] == "stock"
    if term_id == "qsbs_met":
        return (deal.is_us(facts) and facts["formation"] == "c_corp"
                and facts["sale_type"] == "stock")
    return True


def term_effects(offer: dict, facts: dict, rules: dict) -> list[Effect]:
    """Likely-case change in closing and total cash for each term that changes the offer.

    A term whose scenario raises InputError is left out; the other terms are returned.
    """
    base = evaluate(offer, facts, rules, "likely")
    effects = []
    for term_id, label in TERM_CHANGES:
        if not _term_applies(term_id, facts):
            continue
        new_offer, new_facts = apply_term(term_id, offer, facts)
        if new_offer == offer and new_facts == facts:
            continue
        try:
            term = evaluate(new_offer, new_facts, rules, "likely")
        except InputError:
            # The term scenario lacks data (for example a null state corporate rate).
            continue
        effects.append(Effect(
            id=term_id,
            label=label,
            closing_delta=term.closing_cash - base.closing_cash,
            total_delta=term.total_cash - base.total_cash,
        ))
    return sorted(effects, key=lambda effect: effect.total_delta, reverse=True)


def _business_numbers(business: Any) -> tuple[float, float, bool]:
    if not isinstance(business, dict):
        raise InputError("business must hold ttm_ebitda, growth_rate, and include_exit_value.")
    for key in ("ttm_ebitda", "growth_rate", "include_exit_value"):
        if business.get(key) is None:
            raise InputError(f"The business fact {key} is blank. Enter a value.")
    ebitda, growth = business["ttm_ebitda"], business["growth_rate"]
    for key, value in (("ttm_ebitda", ebitda), ("growth_rate", growth)):
        if not isinstance(value, (int, float)) or isinstance(value, bool) or value != value:
            raise InputError(f"{key} must be a number.")
    if growth <= -1:
        raise InputError(f"growth_rate must be above -1. Got {growth}.")
    if not isinstance(business["include_exit_value"], bool):
        raise InputError("include_exit_value must be true or false.")
    return ebitda, growth, business["include_exit_value"]


def _state_on_income(amount: float, facts: dict, rules: dict) -> float:
    """State tax on business income or a dividend, taxed as ordinary income."""
    override = facts["overrides"]["state_rate"]
    if override is not None:
        return override * max(0.0, amount)
    state_rules = tax.state_rules_for(facts, rules)
    return tax.state_tax(0.0, amount, facts["other_income"], 0, state_rules)[0]


def _pass_through_after_tax(profit: float, facts: dict, rules: dict) -> float:
    override = facts["overrides"]["ordinary_rate"]
    if override is not None:
        federal = override * max(0.0, profit)
    else:
        federal = tax.federal_ordinary(
            profit, facts["other_income"], facts["filing_status"], rules)
    return profit - federal - _state_on_income(profit, facts, rules)


def _c_corp_after_tax(profit: float, facts: dict, rules: dict) -> float:
    """Corporate tax, then the rest as a qualified dividend."""
    dividend = profit - _corporate_rate(facts, rules) * max(0.0, profit)
    other, filing = facts["other_income"], facts["filing_status"]
    override = facts["overrides"]["federal_cg_rate"]
    if override is not None:
        federal, niit = override * max(0.0, dividend), 0.0
    else:
        federal = tax.federal_cg(dividend, 0.0, other, filing, rules)
        niit = tax.niit(dividend, other + dividend, filing, rules)
    return dividend - federal - niit - _state_on_income(dividend, facts, rules)


def _exit_value_after_tax(value: float, offer: dict, facts: dict, rules: dict) -> float:
    """Tax the exit value as an all-cash stock sale with the owner's basis."""
    exit_offer = dict(offer, price=value, cash_at_close=value,
                      **{key: 0 for key in EXIT_ZERO_KEYS})
    exit_facts = dict(facts, sale_type="stock")
    return evaluate(exit_offer, exit_facts, rules, "likely").total_cash


def keep_number(business: dict, offer: dict, facts: dict, rules: dict) -> Keep:
    """After-tax profit for years 1 to 5 if the owner keeps the business.

    Profit is the owner's share before tax: ttm_ebitda * (1 + growth_rate) ** t * ownership_pct.
    Pass-through: federal ordinary tax and state tax, no NIIT. C corp: corporate tax
    (federal plus state corporate rate), then the rest as a qualified dividend: federal
    capital gain brackets, NIIT, and state tax with the dividend taxed as ordinary income.
    The exit value uses the company profit in year 5; evaluate applies ownership_pct.
    """
    deal.check_facts(facts, rules)
    deal.check_offer(offer)
    ebitda, growth, include_exit = _business_numbers(business)
    profits = tuple(ebitda * (1 + growth) ** t for t in range(1, deal.HORIZON + 1))
    after_tax = _c_corp_after_tax if facts["formation"] == "c_corp" else _pass_through_after_tax
    own = facts["ownership_pct"]
    kept = tuple(after_tax(own * profit, facts, rules) for profit in profits)
    exit_value = None
    if include_exit and ebitda > 0:
        value = offer["price"] / ebitda * profits[-1]
        exit_value = _exit_value_after_tax(value, offer, facts, rules)
    return Keep(profit_after_tax=kept, total=sum(kept), exit_value_after_tax=exit_value)
