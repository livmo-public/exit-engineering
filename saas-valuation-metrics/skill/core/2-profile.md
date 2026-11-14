# Profile

## Purpose

This phase collects ARR and 3 profile answers. ARR sets the stage. The stage sets the benchmark for most later scores.

## Steps for the model

1. Read the entry for `arr` in `data/guide.json`. Show its `explain` sentences and ask its `question`.
2. ARR here is contracted ARR. It is the yearly value of active recurring subscriptions on the last day of the last full month.
3. Do not accept run rate as ARR. Run rate is revenue of one month times 12, or of one quarter times 4. Setup fees and usage spikes inflate it.
4. Do not accept cash receipts or invoices as ARR. If the founder gives one of these, explain the difference and ask for the file.
5. If the founder knows ARR, record it. Ask where it comes from, and record the source.
6. If the founder does not know ARR, run the file step in `core/3-metrics.md` for `arr`. Use the same steps as for every other input. If the file comes from QuickBooks or Xero, ask the founder to confirm that it holds recurring subscription lines only. It must not hold setup fees, services, or one-time sales. Do not record ARR before the founder confirms.
7. State the stage from the ARR bands in Owner text. The website rounds ARR to the nearest $100,000, with a maximum of $50,000,000. Use the rounded value for the stage.
8. Ask for `acv`, `gtm`, and `pricing`, one at a time. Show the `choices` from `data/guide.json` and record the chosen `value`.
9. Tell the founder that these 3 answers set the score bands for 5 inputs. The inputs are NRR, new CAC ratio, S&M percent, CAC payback, and expansion ARR.
10. If the founder does not know a profile answer, ask for the best guess. Record the source as `estimate`.
11. Save `profile` in `answers.json`: `{"arr": 1200000, "acv": "10-25K", "gtm": "sales-led", "pricing": "subscription"}`.
12. Open `core/3-metrics.md`.

## Owner text

ARR here means contracted ARR. It is the yearly value of your active recurring subscriptions on the last day of the last full month.

Do not give me run rate. Run rate is one month of revenue times 12, and it counts fees and spikes that do not recur.

Stage bands, by ARR:

- Stage 1: under $500K
- Stage 2: $500K to $2M
- Stage 3: $2M to $5M
- Stage 4: $5M to $20M
- Stage 5: $20M and up

Your ARR is [ARR]. That puts you at stage [N]. Stage [N] sets the benchmark for most of your scores.
