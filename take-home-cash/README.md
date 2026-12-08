# Take-Home Cash

A skill for Claude and ChatGPT that answers one question for a business owner: "If I accept this offer, how much cash do I take home, on closing day and in total?"

Status: in progress. The skill, the workbook, and the sample company are not yet in this folder. We are looking for feedback.

Last updated: December 8, 2026.

## Three layers between the price and your cash

1. How the price gets paid: cash at close, holdback or escrow, seller note, earnout, rollover equity, and retention or transition pay.
2. What adjusts the price: working capital against the peg, deferred revenue, and debt paid off at closing.
3. What comes out after: advisor fees, legal and accounting costs, and taxes.

## Example

A $5,000,000 offer with $3,500,000 cash at close, a $500,000 holdback, and a $1,000,000 earnout.

| Step | Amount |
|---|---|
| Headline price | $5,000,000 |
| Holdback, paid later if no claims | -$500,000 |
| Earnout, paid later if targets are met | -$1,000,000 |
| Deferred revenue deducted from the price | -$200,000 |
| Working capital below the peg | -$100,000 |
| Fees and deal costs | -$300,000 |
| Tax estimate | -$600,000 |
| Cash on closing day | $2,300,000 |

The tax depends on where you live, your company type (for example, a C corporation or an S corporation), and the deal structure. A C corporation owner who qualifies for the QSBS exclusion can pay no federal tax on part or all of the gain. Confirm every tax number with a tax advisor.

## Planned contents

- A skill that asks for your company type, your state, and your tax facts, and reads your balance sheets, P&L, and offer.
- An estimate of your tax, your working capital adjustment, and your fees, with each number approved by you.
- A rough valuation when you do not have an offer yet.
- An Excel workbook with live formulas: cash on closing day, total cash in a worst, likely, and best case, and the effect of each deal term on your cash.

To send feedback, open an issue at https://github.com/livmo-public/exit-engineering/issues.

## Next step

Book a 30-minute exit assessment: https://calendly.com/khaledazar/exit-builder

## License

This folder will hold a skill and a workbook under the MIT License. See the root `LICENSE`.
