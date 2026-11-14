# SaaS valuation metrics SOP

Designed by LIVMO. LIVMO is not responsible for the output.

Owner-prepared estimate, not an appraisal or a fairness opinion.

This procedure takes a founder from raw files to a value that the website tracks. It has 5 phases. Each phase fits on one page.

This SOP is licensed under CC BY-NC-ND 4.0.

## Phase 1 File gathering

Time: 1 to 3 hours.

Goal: collect the exports that the skill needs.

1. Open your billing system and your accounting system.
2. Find your system in the appendix. It lists the export steps for each file.
3. Export each file in the list below.
4. Save all files in one folder.
5. Check that the MRR file covers 13 months or more.
6. Write down your headcount, with contractors as fractions of a full-time job.

The files are:

- Recurring revenue by customer by month, 13 months or more (37 for the 3-year CAGR)
- Profit and loss by month, last 12 months or more, with every revenue and cost account
- Annual profit and loss or tax returns for the last 3 to 5 years
- Customer list with contract term in months
- Full-time-equivalent headcount, a number from you

Output: one folder with the files, ready for Phase 2.

Each file answers several inputs. A file that you cannot get leaves those inputs blank, and the range widens.

## Phase 2 Skill run

Time: 45 to 90 minutes.

Goal: answer every input that you can, and list the files for the rest.

1. Open the skill in your AI chat. Use `skill/SKILL.md` for Claude.
2. For a custom GPT, paste `skill/gpt-instructions.md` as the instructions.
3. For any other chat, paste `skill/any-ai-prompt.md` as the first message.
4. Give your ARR and the 3 profile answers when the skill asks.
5. Answer each input in turn. Say if you know the number.
6. Upload the file when the skill asks for it. The skill calculates the number.
7. Check each formula and each number. Approve it or correct it.
8. Say "finish now" to stop early. The skill values the company with the inputs it has.
9. Save the output sheet and the `answers.json` file. Phase 5 uses the file next quarter.

Output: a values-only sheet with 4 tabs, and the valuation with its range.

## Phase 3 Sheet review

Time: 30 to 60 minutes.

Goal: test the sheet before you trust it.

1. Open the Summary tab. Read the value, the range, the method, and the score.
2. Read the percent answered. A low percent gives a wide range.
3. Check the note on ARR and TTM revenue. If ARR is more than 25 percent above TTM revenue, reconcile the 2 numbers.
4. Open the Metrics tab. Check each calculated value against what you know of your business.
5. Check each add-back on the EBITDA row. Each one needs an amount and a reason.
6. Open the Deal-breakers tab. Check each "no" and each "not sure".
7. Open the To gather tab. List the files that you still need, and who holds them.
8. Read the 5 largest gaps on the Summary tab. Pick one gap to fix first.

Output: a reviewed sheet and a short list of files to gather.

## Phase 4 Website entry

Time: 30 minutes.

Goal: save the numbers at the website.

1. Open [saasvaluation.livmo.com](https://saasvaluation.livmo.com).
2. Enter your ARR and the 3 profile answers first.
3. Open the Metrics tab of the sheet. Use the column "Value to enter on the website".
4. Enter each value in the order of the sheet.
5. Enter the 6 deal-breaker answers.
6. Save the numbers.
7. Compare the website value with the Summary tab. A small gap comes from rounding.
8. If the values differ by more, the website is current. Note the difference.

Output: a saved record at the website with your first value.

## Phase 5 Quarterly repeat

Time: 1 to 2 hours each quarter.

Goal: track your value over time.

1. Set a calendar reminder for each quarter.
2. Export the same files again. Use the list from Phase 1.
3. Run the skill again. Give the skill the `answers.json` file that you saved last quarter.
4. Compare the score and the value with the last quarter.
5. Name the gap that you worked on. Check if its input moved.
6. Enter the changed values at the website. Save them.
7. Pick the next gap to fix. Write it in your plan.

Output: a new saved record each quarter, and a trend of your value.

## Export steps by system

Use this appendix in Phase 1. Find your system, then export each file.

### Stripe

**Recurring revenue by customer by month, 13 months or more (37 for the 3-year CAGR)**

Billing > Subscriptions > Export. Set the date range to All, the columns to All columns, and the time zone to UTC.

**Profit and loss by month, last 12 months or more, with every revenue and cost account**

Stripe has no profit and loss report. Use the export of your accounting system.

**Annual profit and loss or tax returns for the last 3 to 5 years**

Stripe has no profit and loss report. Use your accounting system or your tax returns.

**Customer list with contract term in months**

Export subscriptions, then make a CSV with customer and term_months. Use 1 for a monthly plan and 12 for an annual plan.

**Full-time-equivalent headcount, a number from you**

This is a number from you. Count contractors as fractions of a full-time job.

### QuickBooks Online

**Recurring revenue by customer by month, 13 months or more (37 for the 3-year CAGR)**

Reports > Standard reports > Sales and customers > Sales by Customer Summary. Display columns by Months. This report shows invoiced sales, so it fits only monthly billing. Filter it to recurring subscription products only. Leave out setup fees, services, and one-time sales.

**Profit and loss by month, last 12 months or more, with every revenue and cost account**

Reports > Standard reports > Business overview > Profit and Loss. Display columns by Months. Choose Accrual or Cash, then Export.

**Annual profit and loss or tax returns for the last 3 to 5 years**

Run the Profit and Loss report with Display columns by Years. Or use your filed tax returns.

**Customer list with contract term in months**

Export your customer list, then add a term_months column from your contracts.

**Full-time-equivalent headcount, a number from you**

This is a number from you. Count contractors as fractions of a full-time job.

### QuickBooks Desktop

**Recurring revenue by customer by month, 13 months or more (37 for the 3-year CAGR)**

Reports > Sales > Sales by Customer Summary. In Customize Report, set the display columns to Month. This report shows invoiced sales, so it fits only monthly billing. Filter it to recurring subscription items only. Leave out setup fees, services, and one-time sales.

**Profit and loss by month, last 12 months or more, with every revenue and cost account**

Reports > Company & Financial > Profit & Loss Standard. In Customize Report, set the display columns to Month. Export to a CSV file.

**Annual profit and loss or tax returns for the last 3 to 5 years**

Run Profit & Loss Standard with the display columns set to Year. Or use your filed tax returns.

**Customer list with contract term in months**

Export your customer list, then add a term_months column from your contracts.

**Full-time-equivalent headcount, a number from you**

This is a number from you. Count contractors as fractions of a full-time job.

### Xero

**Recurring revenue by customer by month, 13 months or more (37 for the 3-year CAGR)**

Xero has no MRR report. Use the subscription export of your billing tool, or make a generic CSV. Include recurring subscription lines only. Leave out setup fees, services, and one-time sales.

**Profit and loss by month, last 12 months or more, with every revenue and cost account**

Reporting > All reports > Profit and Loss. Set the date range to the last 12 months and compare with 11 previous months. Then Export.

**Annual profit and loss or tax returns for the last 3 to 5 years**

Run Profit and Loss for each past year. Or use your filed tax returns.

**Customer list with contract term in months**

Export your contacts list, then add a term_months column from your contracts.

**Full-time-equivalent headcount, a number from you**

This is a number from you. Count contractors as fractions of a full-time job.

### Any other system

**Recurring revenue by customer by month, 13 months or more (37 for the 3-year CAGR)**

A CSV with the columns customer, month, and mrr. One row for each customer for each month. Spread annual plans over 12 months. Include recurring subscription lines only. Leave out setup fees, services, and one-time sales.

**Profit and loss by month, last 12 months or more, with every revenue and cost account**

A CSV with the columns period, category, and amount. Use the categories revenue_recurring, revenue_other, cogs, sm, rd, ga, and other. Enter costs as positive numbers.

**Annual profit and loss or tax returns for the last 3 to 5 years**

Your filed tax returns, or one profit and loss for each year.

**Customer list with contract term in months**

A CSV with the columns customer and term_months. Use 1 for month to month.

**Full-time-equivalent headcount, a number from you**

This is a number from you. Count contractors as fractions of a full-time job.
