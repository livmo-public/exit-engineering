# Stage 2, owner facts

## Purpose

This stage collects the owner facts that set the tax path. The owner approves each answer.

## Steps for the model

1. Load the state. Check that the stage 1 gate passed. If it did not, return to stage 1.
2. Read `data/questions.json`. Ask the questions in file order, one question at a time.
3. For each question, say the `question` text. Then say the `why` text, so the owner knows why the fact matters.
4. Wait for the answer. Do not guess an answer. Do not fill an answer from a file without the owner's approval.
5. Repeat the answer back in plain words. Ask the owner to confirm it.
6. After a clear yes, save it with `progress.approve(state, "facts." + key, value)`. Save the state with `deal.save_state`.
7. Define each deal term the first time it appears. Use `core/terms.md`.

### Values by question type

- A question with `values`: accept only one of the values. Map the owner's words to a value, and confirm the value.
- `dollars`: a number in dollars, such as 800000.
- `percent`: a number from 0 to 1. Store 60% as 0.6.
- `date`: a date in the form YYYY-MM-DD.
- `boolean`: true or false.
- `country`: `US`, or the name of another country, such as Canada.
- `state_code`: a 2-letter code that is a key of `states` in `data/tax_rules.json`. Outside the US, the value is `NA`.
- `rate_or_blank`: a number from 0 to 1, or None when the owner wants the tool rate.

### Rules for each fact

- `formation`: `c_corp` is a C corp. `s_corp` is an S corp. `partnership` is an LLC that files as a partnership. `sole` is a single-member LLC or a sole owner.
- `sale_type`: the value is `stock` or `asset`. If the offer does not say, record the type that the owner expects. Stage 6 shows the effect of the other type.
- `country`: `questions.json` asks it first. Store `US` for an owner who pays tax in the United States.
- Pass the answer through `deal.normalize_country`. It changes `usa`, `United States`, and `U.S.` to `US`.
- Outside the US, store the country name. Tell the owner that the skill does not estimate tax outside the US.
- Outside the US, do not ask the `state` question. Record `state` as `NA` and approve it.
- Outside the US, ask for all 3 override rates, one at a time:
  - `overrides.federal_cg_rate`: the federal or national capital gain rate.
  - `overrides.state_rate`: the state or provincial rate.
  - `overrides.ordinary_rate`: the ordinary income rate.
- Outside the US, do not accept a blank override. The engine needs all 3 rates.
- Outside the US, the tool cannot estimate a C corp asset sale, because it has no corporate rate. Tell the owner and do not continue to stage 3.
- Outside the US, the tool cannot estimate the keep number for a C corp. Tell the owner, and leave `business.ttm_ebitda` blank in stage 5.
- `acquired`: the tool estimates long-term gain only. Long-term gain needs a hold of more than 1 year at the closing date.
- If the owner held the shares for 1 year or less at closing, tell the owner. The engine stops without 2 owner rates.
- Then ask the owner for a federal capital gain rate from a tax advisor. Approve it as `overrides.federal_cg_rate`.
- Then ask the owner for a state rate from a tax advisor. Approve it as `overrides.state_rate`.
- For a hold of 1 year or less, do not accept a blank rate for either override.
- `basis`: if the owner does not know the basis, leave `facts.basis` blank and do not approve it. Stage 5 estimates it from the balance sheet.
- An unknown basis passes the stage 2 gate, and the stage 5 gate requires an approved basis.
- `qsbs.*`: ask these 3 questions only when `formation` is `c_corp` and `country` is `US`.
- QSBS is a US rule. Outside the US, the skill applies no QSBS exclusion.
- For any other owner, do not ask them. Record each as false and approve it with `progress.approve(state, "facts.qsbs." + flag, False)`.
- `overrides.*`: in the US, a blank answer keeps the tool rate. Approve the blank answer as None.
- The owner may ask about a move to another state or a change of company type. Say that the skill gives no such advice.

### Gate check

8. Show the gate checklist. Use the code below.
9. If an item fails, name the open fact. Ask the question again.
10. If every item passes, set `state["stage"]` to 3. Save the state and open stage 3.

Code for an approval and the gate check:

```python
import sys
sys.path.insert(0, "scripts")
from pathlib import Path
import deal
import progress

DATA = Path("data")
state = deal.load_state("progress.json")
# The model fills each OWNER_ value only from a value the owner confirmed.
state = progress.approve(state, "facts.state", OWNER_STATE)
deal.save_state(state, "progress.json")
for text, passed in progress.gate_checklist(state, 2, DATA):
    print(("[x] " if passed else "[ ] ") + text)
```

## Owner text

### Reasons for the questions

The tax on a sale depends on your company type, the sale type, your state, and your other income.
I ask one question at a time. I tell you why each fact matters.
If you do not know your tax basis, say so. I estimate it from your balance sheet later, and you approve the estimate.
Your answers stay in this chat and in the `progress.json` file.

## Gate

- [ ] Every owner fact has an approved answer.
- [ ] The QSBS facts are false for a company that is not a US C corp.
- [ ] Outside the US, the owner gave all 3 override rates.
