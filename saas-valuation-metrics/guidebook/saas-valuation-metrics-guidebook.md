# SaaS valuation metrics guidebook

Designed by LIVMO. LIVMO is not responsible for the output.

This guidebook explains the 36 inputs of a SaaS valuation, how a buyer values a SaaS company, and how the score becomes a value. A founder or an AI tool can read it. The rules match engine 3.0.0 of saasvaluation.livmo.com.

Owner-prepared estimate, not an appraisal or a fairness opinion.

This guidebook is licensed under CC BY-NC-ND 4.0.

## Part 1 How a buyer values a SaaS company

### The three values

A business has three values. They differ, and a founder who mixes them up sets the wrong price.

- **What you think it is worth.** This number comes from your effort and your hope. A buyer does not pay for it.
- **Fair market value.** This is the price that a willing buyer and a willing seller agree on. Both know the facts, and neither must act. An appraiser sets it.
- **What a buyer pays.** This is the price at closing. It follows the buyer's diligence, the deal structure, and the competition for your business. It can sit above or below fair market value.

This guidebook helps you estimate the third value. The estimate follows the same rules as the website. It is an owner-prepared estimate. It is not an appraisal and not a fairness opinion.

### The five stages

A buyer reads a company by its size. The stage comes from ARR. It sets the benchmark for several inputs and the row of deal multiples.

| Stage | ARR |
|---|---|
| Stage 1 | Under $500,000 |
| Stage 2 | $500,000 to under $2,000,000 |
| Stage 3 | $2,000,000 to under $5,000,000 |
| Stage 4 | $5,000,000 to under $20,000,000 |
| Stage 5 | $20,000,000 and up |

A small company needs a clean base: sound books and a customer base without one big name. A large company needs proof of scale: strong retention, a management team, and a record of growth.

### What buyers read first

A buyer reads four groups of facts, in this order.

1. **Retention.** Customers that stay make revenue repeat. A low GRR caps the multiple.
2. **Growth.** Growth carries more points than any other input except GRR.
3. **Profit and efficiency.** Margin, years of profit, and the cost to win a customer show if the model works.
4. **Sellability.** Books, team, systems, and legal files decide how fast and how cleanly a deal closes.

The skill scores 36 inputs in these groups. Part 2 explains each input. Part 3 shows how the points become a value.

## Part 2 The inputs

Part 2 has one section for each input. Each section has the same 7 parts. The first section lists the files and where to find them.

The worked examples run the skill script on the sample files in `examples/sample-saas-co/`. The files describe one company, Sample SaaS Co. Every name and number is invented.

The sample profile has 5 facts:

- ARR of $3,430,044, which sits in stage 3. The website records $3,400,000, because it rounds ARR to steps of $100,000.
- 102 active customers.
- An average contract value in the $25K to $50K band.
- A sales-led motion.
- Subscription pricing.

### Files and where to find them

Each file below answers several inputs. Ask for each file once. The steps list one route for each system.

**Recurring revenue by customer by month, 13 months or more (37 for the 3-year CAGR)**

- Stripe: Billing > Subscriptions > Export. Set the date range to All, the columns to All columns, and the time zone to UTC.
- QuickBooks Online: Reports > Standard reports > Sales and customers > Sales by Customer Summary. Display columns by Months. This report shows invoiced sales, so it fits only monthly billing. Filter it to recurring subscription products only. Leave out setup fees, services, and one-time sales.
- QuickBooks Desktop: Reports > Sales > Sales by Customer Summary. In Customize Report, set the display columns to Month. This report shows invoiced sales, so it fits only monthly billing. Filter it to recurring subscription items only. Leave out setup fees, services, and one-time sales.
- Xero: Xero has no MRR report. Use the subscription export of your billing tool, or make a generic CSV. Include recurring subscription lines only. Leave out setup fees, services, and one-time sales.
- Any other system: A CSV with the columns customer, month, and mrr. One row for each customer for each month. Spread annual plans over 12 months. Include recurring subscription lines only. Leave out setup fees, services, and one-time sales.

**Profit and loss by month, last 12 months or more, with every revenue and cost account**

- Stripe: Stripe has no profit and loss report. Use the export of your accounting system.
- QuickBooks Online: Reports > Standard reports > Business overview > Profit and Loss. Display columns by Months. Choose Accrual or Cash, then Export.
- QuickBooks Desktop: Reports > Company & Financial > Profit & Loss Standard. In Customize Report, set the display columns to Month. Export to a CSV file.
- Xero: Reporting > All reports > Profit and Loss. Set the date range to the last 12 months and compare with 11 previous months. Then Export.
- Any other system: A CSV with the columns period, category, and amount. Use the categories revenue_recurring, revenue_other, cogs, sm, rd, ga, and other. Enter costs as positive numbers.

<!-- pagebreak -->

**Annual profit and loss or tax returns for the last 3 to 5 years**

- Stripe: Stripe has no profit and loss report. Use your accounting system or your tax returns.
- QuickBooks Online: Run the Profit and Loss report with Display columns by Years. Or use your filed tax returns.
- QuickBooks Desktop: Run Profit & Loss Standard with the display columns set to Year. Or use your filed tax returns.
- Xero: Run Profit and Loss for each past year. Or use your filed tax returns.
- Any other system: Your filed tax returns, or one profit and loss for each year.

**Customer list with contract term in months**

- Stripe: Export subscriptions, then make a CSV with customer and term_months. Use 1 for a monthly plan and 12 for an annual plan.
- QuickBooks Online: Export your customer list, then add a term_months column from your contracts.
- QuickBooks Desktop: Export your customer list, then add a term_months column from your contracts.
- Xero: Export your contacts list, then add a term_months column from your contracts.
- Any other system: A CSV with the columns customer and term_months. Use 1 for month to month.

<!-- pagebreak -->

**Full-time-equivalent headcount, a number from you**

- Stripe: This is a number from you. Count contractors as fractions of a full-time job.
- QuickBooks Online: This is a number from you. Count contractors as fractions of a full-time job.
- QuickBooks Desktop: This is a number from you. Count contractors as fractions of a full-time job.
- Xero: This is a number from you. Count contractors as fractions of a full-time job.
- Any other system: This is a number from you. Count contractors as fractions of a full-time job.

### ARR

On the website: Total Revenue (ARR)

#### What it is

ARR is the yearly value of the recurring subscriptions that are active on the last day of the last full month. Setup fees, services, one-time sales, usage overages, pilots, and unsigned deals do not count. Do not enter run rate as ARR, because setup fees and usage spikes inflate it.

#### Why buyers care

ARR sets your stage. The stage sets the benchmark for several inputs and the row of deal multiples.

#### Formula

The 3 numbers below look alike, and founders confuse them. Only the first one is ARR.

| Number | What it is | Use in this tool |
|---|---|---|
| ARR, contracted | The yearly value of active recurring subscriptions on one date. Public SaaS companies define ARR this way in their annual reports. | The ARR input |
| Run rate, or annualized revenue | Revenue of one month times 12, or of one quarter times 4. A usage spike or a setup fee inflates it. | Not used. Do not enter it as ARR. |
| TTM revenue | The actual total revenue of the last 12 months, including one-time revenue. | Shown on the Summary tab as a check. |

When ARR is more than 25 percent above TTM revenue, the sheet notes that a buyer will ask you to reconcile the 2 numbers.
MRR times 12 equals ARR only when MRR holds recurring subscriptions only, with annual plans divided by 12. A month of cash receipts or invoices does not give that number.

Follow these steps.

1. List every recurring subscription that is active on the last day of the last full month.
2. Convert each one to a yearly value: monthly price times 12, annual price as it is, multi-year total divided by its years.
3. Leave out setup fees, services, one-time sales, usage overages, pilots, and unsigned deals.
4. Add the yearly values. The sum is ARR.

<!-- pagebreak -->

#### Worked example

Sample file: `mrr-by-customer.csv`, MRR by customer for 37 months, 2023-10 to 2026-10.

```
sum of MRR in 2026-10 x 12 = 285,837 x 12 = 3,430,044
```

Result: $3,430,044

This field is not scored. The stage and the score bands follow from it.

#### File that calculates it

The skill calculates this input from:

- Recurring revenue by customer by month, 13 months or more (37 for the 3-year CAGR)

The list at the start of Part 2 shows where to find each file in your systems.

#### Benchmark by stage

ARR sets the stage.

| Stage | ARR |
|---|---|
| 1 | Under $500,000 |
| 2 | $500,000 to under $2,000,000 |
| 3 | $2,000,000 to under $5,000,000 |
| 4 | $5,000,000 to under $20,000,000 |
| 5 | $20,000,000 and up |

#### Common mistakes

- Do not enter run rate, cash receipts, or a month of invoices as ARR.
- Do not count setup fees, pilots, usage overages, or unsigned deals.

### Average contract value

On the website: Average contract value

#### What it is

Average contract value is the average yearly value of one customer contract. It shows buyers your pricing power and your sales effort. Your answer picks the score bands for 5 inputs.

#### Why buyers care

A buyer reads contract value as a sign of pricing power and sales effort. The answer also picks score bands.

#### Formula

Follow these steps.

1. Divide ARR by the number of active customers.
2. Pick the band that holds the result.

#### Worked example

Sample file: `mrr-by-customer.csv`. ARR of $3,430,044 divided by 102 active customers gives $33,628.

Result: band $25K - $50K

This field is not scored. The stage and the score bands follow from it.

#### File that calculates it

The skill calculates this input from:

- Recurring revenue by customer by month, 13 months or more (37 for the 3-year CAGR)

The list at the start of Part 2 shows where to find each file in your systems.

#### Benchmark by stage

This field has no points. Your answer picks the score bands for 5 inputs: NRR, new customer CAC ratio, S&M percent, CAC payback, and expansion ARR.

#### Common mistakes

- Do not use your largest deal as the average.
- Do not include one-time fees in contract value.

### Go-to-market motion

On the website: Go-to-market motion

#### What it is

Go-to-market motion is how you win customers: sales-led, product-led, or marketing-led. Each motion has a different cost to win a customer, so the score bands differ. Pick the motion that wins most of your new ARR.

#### Why buyers care

Each motion has its own cost to win a customer. A buyer compares your sales cost with the norm for your motion.

#### Formula

This input is a question. The skill asks:

> Which motion wins most of your new customers?

The choices are:

- Sales-led
- Product-led
- Marketing-led

#### Worked example

Sample answer: Sales-led.

Result: Sales-led

This field is not scored. The stage and the score bands follow from it.

#### File that calculates it

None. You answer this input as a question.

#### Benchmark by stage

This field has no points. Your answer picks the score bands for 5 inputs: NRR, new customer CAC ratio, S&M percent, CAC payback, and expansion ARR.

#### Common mistakes

- Do not pick the motion you want to have.
- Pick the motion that wins most of your new ARR today.

### Pricing model

On the website: Pricing model

#### What it is

Pricing model is how customers pay you: subscription, usage-based, or hybrid. Usage pricing moves revenue with customer activity, so buyers set different targets. Pick the model that bills most of your ARR.

#### Why buyers care

A buyer sets different targets for subscription, usage, and hybrid pricing. The answer also picks score bands.

#### Formula

This input is a question. The skill asks:

> Which pricing model bills most of your ARR?

The choices are:

- Subscription
- Usage-based
- Hybrid

#### Worked example

Sample answer: Subscription.

Result: Subscription

This field is not scored. The stage and the score bands follow from it.

#### File that calculates it

None. You answer this input as a question.

#### Benchmark by stage

This field has no points. Your answer picks the score bands for 5 inputs: NRR, new customer CAC ratio, S&M percent, CAC payback, and expansion ARR.

#### Common mistakes

- A small usage add-on does not make you usage-based.
- Pick the model that bills most of your ARR.

### Company age

On the website: Company Age

#### What it is

Company age is the number of years since the company was founded. A company with a long record carries less risk for a buyer. A young company with high growth can still earn a premium.

#### Why buyers care

A buyer treats years of operation as proof that the product survived more than one market cycle. A young company can offset its age with high growth.

#### Formula

This input is a question. The skill asks:

> How many years ago was the company founded?

You give a number from 1 to 20 years.

#### Worked example

Sample answer: the company was founded 6 years ago.

Result: 6 years

Score: 3 points of 4 (Established).

#### File that calculates it

None. You answer this input as a question.

#### Benchmark by stage

The bands do not change with the stage.

| Level | Threshold | Points |
|---|---|---|
| Mature | 7 years or more | 4 |
| Established | 5 years or more | 3 |
| Growing | 3 years or more | 2 |
| Early Stage | Any other value | 1 |

To raise the score: Build a record of steady growth and clean operations. Time helps, and you cannot speed it.

#### Common mistakes

- Count from the date of founding.
- Do not restart the count after a rename or a pivot.

### Recurring revenue percent

On the website: Recurring Revenue %

#### What it is

Recurring revenue percent is the share of your revenue that comes from subscriptions. Buyers pay a high price for recurring revenue and a low price for one-time revenue.

#### Why buyers care

A buyer pays a higher multiple for revenue that repeats. Services and one-time fees earn a lower multiple.

#### Formula

Follow these steps.

1. Add the recurring revenue accounts for the last 12 months.
2. Add all revenue accounts for the same 12 months.
3. Divide the first sum by the second sum and multiply by 100.

#### Worked example

Sample file: `pnl.csv`, a profit and loss by month for 36 months. The calculation uses the last 12 months, 2025-11 to 2026-10.

```
3,045,354 / 3,169,732 x 100 = 96.08%
```

Result: 96.1%

Score with the sample profile: 4 points of 4 (Excellent).

#### File that calculates it

The skill calculates this input from:

- Profit and loss by month, last 12 months or more, with every revenue and cost account

The list at the start of Part 2 shows where to find each file in your systems.

#### Benchmark by stage

The bands do not change with the stage.

| Level | Threshold | Points |
|---|---|---|
| Excellent | 95% or more | 4 |
| Strong | 90% or more | 3 |
| Good | 80% or more | 2 |
| Concerning | Any other value | 1 |

To raise the score: Convert services and one-time fees into subscription plans. Package setup work into the plan price.

#### Common mistakes

- Do not count setup fees, services, or usage overages as recurring revenue.
- They belong in other revenue.

### Customer concentration

On the website: Customer Concentration

#### What it is

Customer concentration is the share of revenue that comes from your largest customer. A buyer fears the loss of one big customer.

#### Why buyers care

If your largest customer leaves, revenue can fall sharply. A buyer prices that risk into the multiple or into the deal terms.

#### Formula

Follow these steps.

1. Add the revenue of the largest customer for the last 12 months.
2. Add the revenue of all customers for the same 12 months.
3. Divide the first sum by the second sum and multiply by 100. Pick the option that holds the result.

#### Worked example

Sample file: `mrr-by-customer.csv`, MRR by customer for 37 months, 2023-10 to 2026-10.

```
largest customer share 8.31% of 12 months of MRR gives option 4
```

Result: 8.3% of revenue from the largest customer

Score with the sample profile: 4 points of 4 (Excellent).

#### File that calculates it

The skill calculates this input from:

- Recurring revenue by customer by month, 13 months or more (37 for the 3-year CAGR)

The list at the start of Part 2 shows where to find each file in your systems.

#### Benchmark by stage

The bands do not change with the stage.

| Level | Threshold | Points |
|---|---|---|
| Excellent | Well Diversified (<10%) | 4 |
| Good | Diversified (10-20%) | 3 |
| Average | Moderate Risk (20-30%) | 2 |
| Poor | High Risk (>30% from top customer) | 1 |

To raise the score: Add customers in your smaller segments. Lower the share of your largest customer each year.

#### Common mistakes

- Treat a parent company and its subsidiaries as one customer.
- A buyer does the same.

### ARR growth rate

On the website: ARR Growth Rate (YoY)

#### What it is

ARR growth is the rise in ARR over the last 12 months, as a percent. It carries more points than any other input except GRR.

#### Why buyers care

Buyers pay more for a company that grows. Growth shows demand, product fit, and sales execution.

#### Formula

Follow these steps.

1. Find ARR today and ARR 12 months ago.
2. Divide ARR today by ARR 12 months ago and subtract 1.
3. Multiply by 100.

#### Worked example

Sample file: `mrr-by-customer.csv`, MRR by customer for 37 months, 2023-10 to 2026-10.

```
(3,430,044 / 2,635,800 - 1) x 100 = 30.13%
```

Result: 30.1%

Score with the sample profile: 4 points of 5 (Solid).

#### File that calculates it

The skill calculates this input from:

- Recurring revenue by customer by month, 13 months or more (37 for the 3-year CAGR)

The list at the start of Part 2 shows where to find each file in your systems.

#### Benchmark by stage

The bands do not change with the stage.

| Level | Threshold | Points |
|---|---|---|
| Excellent | 40% or more | 5 |
| Solid | 25% or more | 4 |
| Moderate | 10% or more | 3 |
| Stagnant | 0% or more | 2 |
| Declining | Any other value | 1 |

To raise the score: Win new customers and expand existing ones. Put spend into the channels with the best return.

#### Common mistakes

- Do not compare the cash receipts of two years.
- Compare ARR on the same day, 12 months apart.

### 3-year ARR CAGR

On the website: 3-year ARR CAGR

#### What it is

The 3-year CAGR is the yearly growth rate of ARR over 3 years. Buyers want a record of 2 to 3 years, not one good year.

#### Why buyers care

One strong year can come from luck. Three years of growth show that the result repeats.

#### Formula

Follow these steps.

1. Find ARR today and ARR 36 months ago.
2. Divide ARR today by ARR 36 months ago.
3. Raise the result to the power of one third, subtract 1, and multiply by 100.

#### Worked example

Sample file: `mrr-by-customer.csv`, MRR by customer for 37 months, 2023-10 to 2026-10.

```
((3,430,044 / 1,183,884) ^ (1/3) - 1) x 100 = 42.56%
```

Result: 42.6%

Score at stage 3: 4 points of 4 (Meets benchmark).

#### File that calculates it

The skill calculates this input from:

- Recurring revenue by customer by month, 13 months or more (37 for the 3-year CAGR)

The list at the start of Part 2 shows where to find each file in your systems.

#### Benchmark by stage

The benchmark changes with the stage. The points are:

- 4 points at the benchmark, 3 at 75 percent of it, 2 at 50 percent, and 1 above 0.

| Stage | Benchmark |
|---|---|
| 1 | 40% |
| 2 | 30% |
| 3 | 20% |
| 4 | 20% |
| 5 | 15% |

To raise the score: Show 3 years of growth with no down year. Explain any dip with a one-line cause.

#### Common mistakes

- Do not use 3 years of calendar revenue.
- Use ARR on the same day, 36 months apart. A file of 37 months of MRR gives it.

### Gross revenue retention

On the website: Gross Revenue Retention (GRR) - Annual %

#### What it is

GRR is the share of last year's revenue that you kept, with upsell left out. Buyers price retention first, and a low GRR caps your multiple. Enter it as a whole percent, such as 92, not as a fraction such as 0.92.

#### Why buyers care

A low GRR caps your multiple, whatever your growth. A buyer prices retention before any other fact.

#### Formula

Follow these steps.

1. List every customer that paid you 12 months ago, with the MRR of each.
2. For each customer, take the smaller of the MRR today and the MRR 12 months ago.
3. Add those amounts and divide by the total MRR of 12 months ago.
4. Multiply by 100.

#### Worked example

Sample file: `mrr-by-customer.csv`, MRR by customer for 37 months, 2023-10 to 2026-10.

```
192,157 / 219,650 x 100 = 87.48% (customers active at 2025-10, MRR kept at 2026-10 with no expansion)
```

Result: 87.5%

Score with the sample profile: 2 points of 4 (Acceptable).

<!-- pagebreak -->

#### File that calculates it

The skill calculates this input from:

- Recurring revenue by customer by month, 13 months or more (37 for the 3-year CAGR)

The list at the start of Part 2 shows where to find each file in your systems.

#### Benchmark by stage

The bands do not change with the stage.

| Level | Threshold | Points |
|---|---|---|
| Excellent | 95% or more | 4 |
| Strong | 90% or more | 3 |
| Acceptable | 80% or more | 2 |
| Concerning | 70% or more | 1 |
| Critical | Any other value | 0 |

To raise the score: Find out why customers leave. Fix onboarding and support first, then lock in customers with annual contracts.

#### Common mistakes

- GRR can hide logo churn.
- A company can lose many small customers, keep its large ones, and still show a high GRR.
- Check logo churn next to GRR.
- Enter a whole percent such as 92, not a fraction such as 0.92.

### Net revenue retention

On the website: Net Revenue Retention (NRR) - Annual %

#### What it is

NRR is the share of last year's revenue that you kept, with upsell included. An NRR above 100 percent means you grow even with no new customer. Enter it as a whole percent, such as 92, not as a fraction such as 0.92.

#### Why buyers care

A high NRR shows that customers spend more after they buy. A buyer values that growth because it costs little.

#### Formula

Follow these steps.

1. List every customer that paid you 12 months ago, with the MRR of each.
2. Add the MRR that the same customers pay today.
3. Divide by the total MRR of those customers 12 months ago.
4. Multiply by 100.

#### Worked example

Sample file: `mrr-by-customer.csv`, MRR by customer for 37 months, 2023-10 to 2026-10.

```
209,833 / 219,650 x 100 = 95.53%
```

Result: 95.5%

Score with the sample profile: 2 points of 4 (Stable).

<!-- pagebreak -->

#### File that calculates it

The skill calculates this input from:

- Recurring revenue by customer by month, 13 months or more (37 for the 3-year CAGR)

The list at the start of Part 2 shows where to find each file in your systems.

#### Benchmark by stage

The bands depend on your average contract value, your motion, and your pricing model. The table shows the sample profile: $25K to $50K, sales-led, subscription.

| Level | Threshold | Points |
|---|---|---|
| Excellent | 110% or more | 4 |
| Healthy | 100% or more | 3 |
| Stable | 90% or more | 2 |
| Shrinking | 80% or more | 1 |
| Critical | Any other value | 0 |

To raise the score: Add paid tiers and extra seats that customers can buy later. Track expansion for each customer.

#### Common mistakes

- Do not count new customers in NRR.
- Count only the customers that paid you 12 months ago.
- Enter a whole percent such as 98, not a fraction.

### Monthly logo churn

On the website: Monthly logo churn

#### What it is

Monthly logo churn is the share of customers that leave in one month. It sets the cost to replace your growth, and buyers model it first.

#### Why buyers care

Each lost customer needs a replacement. A buyer uses churn to model the cost to keep your revenue level.

#### Formula

Follow these steps.

1. For each of the last 12 months, count the customers that paid last month and do not pay this month.
2. Divide that count by the customers that paid last month.
3. Average the 12 results and multiply by 100.

#### Worked example

Sample file: `mrr-by-customer.csv`, MRR by customer for 37 months, 2023-10 to 2026-10.

```
mean of 12 monthly rates = 0.836% (monthly logo churn, 12 months to 2026-10)
```

Result: 0.8% a month

Score at stage 3: 4 points of 4 (Meets benchmark).

<!-- pagebreak -->

#### File that calculates it

The skill calculates this input from:

- Recurring revenue by customer by month, 13 months or more (37 for the 3-year CAGR)

The list at the start of Part 2 shows where to find each file in your systems.

#### Benchmark by stage

The benchmark changes with the stage. The points are:

- 4 points at or below the benchmark, 3 up to 1.5 times it, 2 up to 2 times, and 1 up to 3 times.

| Stage | Benchmark |
|---|---|
| 1 | 5% |
| 2 | 5% |
| 3 | 3% |
| 4 | 2% |
| 5 | 1.5% |

To raise the score: Contact each customer that leaves and record the reason. Fix the top reason first.

#### Common mistakes

- Do not enter a yearly churn rate.
- This input is a monthly rate.

### Expansion ARR percent

On the website: Expansion ARR %

#### What it is

Expansion ARR percent is the share of new ARR that comes from existing customers. Buyers like growth that needs no new sales effort.

#### Why buyers care

Expansion shows that customers find more value after they buy. It also lowers your need for new sales spend.

#### Formula

Follow these steps.

1. Add the MRR increases of customers that paid you 12 months ago.
2. Add the MRR today of customers that are new since then.
3. Divide the first sum by the total of both sums and multiply by 100.

#### Worked example

Sample file: `mrr-by-customer.csv`, MRR by customer for 37 months, 2023-10 to 2026-10.

```
17,676 / (17,676 + 76,004) x 100 = 18.87%
```

Result: 18.9%

Score with the sample profile: 2 points of 4 (Average).

#### File that calculates it

The skill calculates this input from:

- Recurring revenue by customer by month, 13 months or more (37 for the 3-year CAGR)

The list at the start of Part 2 shows where to find each file in your systems.

#### Benchmark by stage

The bands depend on your average contract value, your motion, and your pricing model. The table shows the sample profile: $25K to $50K, sales-led, subscription.

| Level | Threshold | Points |
|---|---|---|
| Excellent | 30% or more | 4 |
| Good | 20% or more | 3 |
| Average | 10% or more | 2 |
| Low | Any other value | 1 |

To raise the score: Add upgrade paths, extra seats, and add-on products. Offer them to customers at renewal.

#### Common mistakes

- Do not count a new customer as expansion.
- The first MRR of a new customer is new ARR.

### Contract coverage

On the website: Annual or multi-year contract coverage

#### What it is

Contract coverage is the share of ARR on annual or multi-year contracts. A contract is a floor under your revenue, and buyers treat month-to-month revenue as at risk.

#### Why buyers care

A contract holds revenue in place for its term. A buyer treats month-to-month revenue as revenue that can leave at any time.

#### Formula

Follow these steps.

1. Add the MRR of customers with a contract term of 12 months or more.
2. Divide by the total MRR.
3. Multiply by 100.

#### Worked example

Sample files: `customers.csv`, a list of customers with contract terms, and `mrr-by-customer.csv`.

```
211,312 / 285,837 x 100 = 73.93% (customers missing from the list count as not covered: 0)
```

Result: 73.9%

Score at stage 3: 4 points of 4 (Meets benchmark).

<!-- pagebreak -->

#### File that calculates it

The skill calculates this input from:

- Customer list with contract term in months
- Recurring revenue by customer by month, 13 months or more (37 for the 3-year CAGR)

The list at the start of Part 2 shows where to find each file in your systems.

#### Benchmark by stage

The benchmark changes with the stage. The points are:

- 4 points at the benchmark, 3 at 75 percent of it, 2 at 50 percent, and 1 above 0.

| Stage | Benchmark |
|---|---|
| 1 | Does not apply |
| 2 | 30% |
| 3 | 50% |
| 4 | 60% |
| 5 | 70% |

To raise the score: Offer a discount for annual prepayment. Add auto-renewal terms to every contract.

#### Common mistakes

- Count the contract term, not the billing interval.
- A monthly bill on a 12-month contract is covered.

### Gross margin

On the website: Gross Margin

#### What it is

Gross margin is the share of revenue left after the direct cost of delivery. Buyers read it as the scalability of the model. New product development does not belong in the cost of delivery.

#### Why buyers care

Gross margin shows how much of each sales dollar is left to pay for growth and profit. A high margin signals a model that scales.

#### Formula

Follow these steps.

1. Add all revenue for the last 12 months.
2. Add the direct delivery costs: hosting, support, and customer success.
3. Subtract the costs from revenue, divide by revenue, and multiply by 100.

#### Worked example

Sample file: `pnl.csv`, a profit and loss by month for 36 months. The calculation uses the last 12 months, 2025-11 to 2026-10.

```
(3,169,732 - 683,920) / 3,169,732 x 100 = 78.42%
```

Result: 78.4%

Score with the sample profile: 3 points of 4 (Good).

<!-- pagebreak -->

#### File that calculates it

The skill calculates this input from:

- Profit and loss by month, last 12 months or more, with every revenue and cost account

The list at the start of Part 2 shows where to find each file in your systems.

#### Benchmark by stage

The bands do not change with the stage.

| Level | Threshold | Points |
|---|---|---|
| Excellent | 80% or more | 4 |
| Good | 70% or more | 3 |
| Average | 60% or more | 2 |
| Low | Any other value | 1 |

To raise the score: Cut the hosting and support cost for each customer. Raise prices on plans with a low margin.

#### Common mistakes

- New product development is not in COGS.
- Keep engineering for new features in R&D.
- Put hosting, support, and customer success in COGS.

### EBITDA margin

On the website: EBITDA Margin (Annual %)

#### What it is

EBITDA margin here is adjusted EBITDA divided by revenue, for the last 12 months. You add back personal costs and one-time costs. You do not add back the owner's salary, unless an operator does the owner's job. Each add-back needs an amount and a reason.

#### Why buyers care

A buyer values profit, and EBITDA is the usual measure. Adjusted EBITDA shows the profit that a new owner can expect.

#### Formula

Adjusted EBITDA is reported EBITDA plus the add-backs. The add-backs are personal costs and one-time costs. You do not add back the owner's salary, unless an operator already does the owner's job.

Follow these steps.

1. Subtract all costs except interest, tax, depreciation, and amortization from revenue. The result is reported EBITDA.
2. Add each personal cost and one-time cost that you can document. Do not add back the owner's salary.
3. Divide adjusted EBITDA by revenue and multiply by 100.

<!-- pagebreak -->

#### Worked example

Sample file: `pnl.csv`, a profit and loss by month for 36 months. The calculation uses the last 12 months, 2025-11 to 2026-10.

The add-backs are:

- One-time legal settlement, $30,000. Reason: Single event, closed.
- Owner personal vehicle, $12,000. Reason: Personal cost in the books.

```
(EBITDA -90,918 + add-backs 42,000) / 3,169,732 x 100 = -1.54%. Add-backs: One-time legal settlement 30,000 (Single event, closed); Owner personal vehicle 12,000 (Personal cost in the books)
```

Result: -1.5%

Score with the sample profile: 1 point of 4 (Burning Cash).

#### File that calculates it

The skill calculates this input from:

- Profit and loss by month, last 12 months or more, with every revenue and cost account

The list at the start of Part 2 shows where to find each file in your systems.

#### Benchmark by stage

The bands do not change with the stage.

| Level | Threshold | Points |
|---|---|---|
| Excellent | 20% or more | 4 |
| Good | 10% or more | 3 |
| Breakeven | 0% or more | 2 |
| Burning Cash | Any other value | 1 |

To raise the score: Cut costs that do not drive growth. Document each add-back with an amount and a reason.

#### Common mistakes

- Do not add back the owner's salary unless an operator does the owner's job.
- Do not add back a cost that you cannot document.

### Years profitable

On the website: Consecutive years profitable (EBITDA above 0)

#### What it is

Years profitable is the number of years in a row with EBITDA above 0. One profitable year can be a one-off, and 3 or more show that the business funds itself.

#### Why buyers care

One profitable year can be a one-off. Several years show that the business pays for itself.

#### Formula

Follow these steps.

1. Start with the last 12 months. Check if EBITDA is above 0.
2. Check each earlier 12-month block in turn.
3. Count the blocks until the first block with EBITDA of 0 or less.

#### Worked example

Sample file: `pnl.csv`, a profit and loss by month for 36 months. The calculation uses the last 12 months, 2025-11 to 2026-10.

```
count of consecutive 12-month periods with reported EBITDA above 0, counted back from the latest 12 months = 0
```

Result: 0 years

Score with the sample profile: 1 point of 4 (Not yet profitable).

<!-- pagebreak -->

#### File that calculates it

The skill calculates this input from:

- Profit and loss by month, last 12 months or more, with every revenue and cost account
- Annual profit and loss or tax returns for the last 3 to 5 years

The list at the start of Part 2 shows where to find each file in your systems.

#### Benchmark by stage

The bands do not change with the stage.

| Level | Threshold | Points |
|---|---|---|
| Proven | 3 years or more | 4 |
| Established | 2 years or more | 3 |
| Emerging | 1 year or more | 2 |
| Not yet profitable | Any other value | 1 |

To raise the score: Hold EBITDA above 0 each year. Cut spend that does not pay back in the same year.

#### Common mistakes

- A year that is profitable only after add-backs does not count.
- The count uses reported EBITDA.

### Rule of 40

On the website: Rule of 40 (Calculated)

#### What it is

The Rule of 40 adds your ARR growth percent to your EBITDA margin percent. A sum above 40 shows a healthy mix of growth and profit. The Rule of 40 is a weak guide under $50M of ARR.

#### Why buyers care

The Rule of 40 tests the balance of growth and profit. A sum of 40 or more shows a company that does not trade one for the other.

#### Formula

The skill calculates this input. Follow these steps to check it.

1. Take the ARR growth percent.
2. Take the adjusted EBITDA margin percent.
3. Add the two numbers.

#### Worked example

Sample inputs: the ARR growth and the adjusted EBITDA margin from the sample files.

```
30.1 + (-1.5) = 28.6
```

Result: 28.6

Score with the sample profile: 2 points of 4 (Acceptable).

#### File that calculates it

None. The skill adds your ARR growth and your EBITDA margin.

#### Benchmark by stage

The bands do not change with the stage.

| Level | Threshold | Points |
|---|---|---|
| Excellent | 40% or more | 4 |
| Solid | 30% or more | 3 |
| Acceptable | 20% or more | 2 |
| Needs Improvement | Any other value | 1 |

To raise the score: Raise growth or margin, and track both each quarter. Pick the lever with the lower cost.

#### Common mistakes

- The Rule of 40 is weak under $50M of ARR.
- A small company can pass it with one burst of growth or one cut in costs.

### LTV to CAC ratio

On the website: LTV:CAC Ratio

#### What it is

LTV to CAC compares the gross profit of a customer over its life with the cost to win that customer. Buyers use it to test if your growth engine pays back.

#### Why buyers care

It asks how many dollars of gross profit you get back for each dollar spent to win a customer. A high ratio shows that your growth engine scales.

#### Formula

Follow these steps.

1. Divide sales and marketing spend for 12 months by the new customers of those months. The result is CAC.
2. Multiply the average MRR per customer by the gross margin percent. Divide by the monthly logo churn percent. The result is LTV.
3. Divide LTV by CAC.

#### Worked example

Sample files: `mrr-by-customer.csv` and `pnl.csv`.

```
LTV 262,897 / CAC 37,809 = 6.95 (LTV = ARPA 2,802 x GM 78.4% / churn 0.836%)
```

Result: 7.0

Score with the sample profile: 4 points of 4 (Exceptional).

<!-- pagebreak -->

#### File that calculates it

The skill calculates this input from:

- Recurring revenue by customer by month, 13 months or more (37 for the 3-year CAGR)
- Profit and loss by month, last 12 months or more, with every revenue and cost account

The list at the start of Part 2 shows where to find each file in your systems.

#### Benchmark by stage

The bands do not change with the stage.

| Level | Threshold | Points |
|---|---|---|
| Exceptional | 5 or more | 4 |
| Efficient | 3 or more | 3 |
| Borderline | 2 or more | 2 |
| Unsustainable | Any other value | 1 |

To raise the score: Lower churn and the cost to win a customer. Raise gross margin through price or delivery cost.

#### Common mistakes

- Do not leave sales salaries and commissions out of the spend.
- A low CAC from missing costs fails diligence.

### New customer CAC ratio

On the website: New Customer CAC Ratio

#### What it is

The new customer CAC ratio is the sales and marketing spend for each dollar of new customer ARR. Lower is better. Zero spend is a red flag, not a good result.

#### Why buyers care

This ratio shows what each new dollar of ARR costs you. A low ratio means efficient sales. A buyer also questions a ratio near zero.

#### Formula

Follow these steps.

1. Add sales and marketing spend for the last 12 months.
2. Add the ARR of customers that are new in the last 12 months.
3. Divide the first sum by the second sum.

#### Worked example

Sample files: `mrr-by-customer.csv` and `pnl.csv`.

```
1,096,460 / 912,048 = 1.202
```

Result: 1.2

Score with the sample profile: 3 points of 4 (Good).

<!-- pagebreak -->

#### File that calculates it

The skill calculates this input from:

- Recurring revenue by customer by month, 13 months or more (37 for the 3-year CAGR)
- Profit and loss by month, last 12 months or more, with every revenue and cost account

The list at the start of Part 2 shows where to find each file in your systems.

#### Benchmark by stage

The bands depend on your average contract value, your motion, and your pricing model. The table shows the sample profile: $25K to $50K, sales-led, subscription.

| Level | Threshold | Points |
|---|---|---|
| Excellent | 1 or less | 4 |
| Good | 1.5 or less | 3 |
| Average | 2 or less | 2 |
| High | Any other value | 1 |

To raise the score: Move spend to the channels that win ARR at the lowest cost. Stop the channels that do not pay back.

#### Common mistakes

- Do not enter $0 of spend as a good result.
- Include sales salaries and commissions in the spend.

### Sales and marketing percent of revenue

On the website: S&M % of Revenue

#### What it is

Sales and marketing percent is the share of revenue that you spend to win customers. Lower is better when growth stays on target. Zero spend is a red flag.

#### Why buyers care

A buyer compares your sales cost with your growth. High spend with low growth shows a weak sales engine.

#### Formula

Follow these steps.

1. Add sales and marketing costs for the last 12 months.
2. Divide by revenue for the same months.
3. Multiply by 100.

#### Worked example

Sample file: `pnl.csv`, a profit and loss by month for 36 months. The calculation uses the last 12 months, 2025-11 to 2026-10.

```
1,096,460 / 3,169,732 x 100 = 34.59%
```

Result: 34.6%

Score with the sample profile: 4 points of 4 (Excellent).

<!-- pagebreak -->

#### File that calculates it

The skill calculates this input from:

- Profit and loss by month, last 12 months or more, with every revenue and cost account

The list at the start of Part 2 shows where to find each file in your systems.

#### Benchmark by stage

The bands depend on your average contract value, your motion, and your pricing model. The table shows the sample profile: $25K to $50K, sales-led, subscription.

| Level | Threshold | Points |
|---|---|---|
| Excellent | 40% or less | 4 |
| Good | 50% or less | 3 |
| Average | 60% or less | 2 |
| High | Any other value | 1 |

To raise the score: Compare spend by channel with the ARR that each channel wins. Cut the weak channels and keep the rest.

#### Common mistakes

- $0 in S&M is a red flag.
- It usually means that sales cost sits in other lines, or that the founder sells for free.

### CAC payback period

On the website: CAC Payback Period

#### What it is

CAC payback is the number of months of gross profit that repay the cost of one new customer. A short payback lets you grow faster with the same cash.

#### Why buyers care

A short payback lets you reinvest cash into growth sooner. A buyer reads a long payback as a risk to cash.

#### Formula

Follow these steps.

1. Divide sales and marketing spend by the new customers of the same 12 months. The result is CAC.
2. Multiply the average MRR per customer by the gross margin percent.
3. Divide CAC by that monthly gross profit.

#### Worked example

Sample files: `mrr-by-customer.csv` and `pnl.csv`.

```
CAC 37,809 / (ARPA 2,802 x GM 78.4%) = 17.20 months
```

Result: 17.2 months

Score with the sample profile: 3 points of 4 (Good).

<!-- pagebreak -->

#### File that calculates it

The skill calculates this input from:

- Recurring revenue by customer by month, 13 months or more (37 for the 3-year CAGR)
- Profit and loss by month, last 12 months or more, with every revenue and cost account

The list at the start of Part 2 shows where to find each file in your systems.

#### Benchmark by stage

The bands depend on your average contract value, your motion, and your pricing model. The table shows the sample profile: $25K to $50K, sales-led, subscription.

| Level | Threshold | Points |
|---|---|---|
| Excellent | 12 months or less | 4 |
| Good | 18 months or less | 3 |
| Acceptable | 24 months or less | 2 |
| Inefficient | Any other value | 1 |

To raise the score: Shorten the sales cycle and raise the first-year price. Cut the cost of each new customer.

#### Common mistakes

- Use gross profit to repay CAC, not revenue.
- Revenue makes the payback look shorter than a buyer will find it.

### ARR per employee

On the website: ARR per Employee

#### What it is

ARR per employee is your ARR divided by your full-time-equivalent headcount. Buyers read it as the lean state of your operation.

#### Why buyers care

A high ARR per employee shows a lean team. A buyer reads it as room to grow with the same staff.

#### Formula

Follow these steps.

1. Count full-time employees. Add part-time staff and contractors as fractions of a full-time job.
2. Divide ARR by that headcount.

#### Worked example

Sample answer: 12 full-time-equivalent employees, with ARR from `mrr-by-customer.csv`.

```
3,430,044 / 12 = 285,837
```

Result: $285,837

Score with the sample profile: 3 points of 4 (Good).

#### File that calculates it

The skill calculates this input from:

- Full-time-equivalent headcount, a number from you

The list at the start of Part 2 shows where to find each file in your systems.

#### Benchmark by stage

The bands do not change with the stage.

| Level | Threshold | Points |
|---|---|---|
| Excellent | $300,000 or more | 4 |
| Good | $200,000 or more | 3 |
| Average | $150,000 or more | 2 |
| Low | Any other value | 1 |

To raise the score: Automate repeat work before you hire. Check each open role against the ARR that it adds.

#### Common mistakes

- Count contractors as fractions of a full-time job.
- Leaving them out makes the number look high.

### Delivery model

On the website: Delivery Model

#### What it is

Delivery model is how much hands-on work each customer needs. Self-service delivery scales, and high-touch delivery limits growth.

#### Why buyers care

Self-service delivery scales with no added staff. High-touch delivery adds cost for each new customer.

#### Formula

This input is a question. The skill asks:

> Which description fits how you deliver the product?

The choices are:

- 1: High-Touch / Custom
- 2: Hybrid Model
- 3: Self-Service
- 4: Fully Automated

#### Worked example

Sample answer: Self-Service.

Result: option 3

Score: 3 points of 4 (Good).

#### File that calculates it

None. You answer this input as a question.

#### Benchmark by stage

The bands do not change with the stage.

| Level | Threshold | Points |
|---|---|---|
| Excellent | Fully Automated | 4 |
| Good | Self-Service | 3 |
| Average | Hybrid Model | 2 |
| Poor | High-Touch / Custom | 1 |

To raise the score: Move repeat work into the product. Document each hands-on task and automate the common ones.

#### Common mistakes

- Do not rate a service-heavy setup as self-service.
- A buyer reads the support hours for each customer.

### Product differentiation

On the website: Product Differentiation

#### What it is

Product differentiation is how hard it is for a customer to replace you. A differentiated product has pricing power, and a commodity competes on price.

#### Why buyers care

A product that is hard to replace keeps its price and its customers. A commodity product competes on price.

#### Formula

This input is a question. The skill asks:

> Which description fits your product against the competition?

The choices are:

- 1: Commodity / Me-Too
- 2: Some Unique Features
- 3: Clear Differentiation
- 4: Category Leader / Moat

#### Worked example

Sample answer: Clear Differentiation.

Result: option 3

Score: 3 points of 4 (Good).

#### File that calculates it

None. You answer this input as a question.

#### Benchmark by stage

The bands do not change with the stage.

| Level | Threshold | Points |
|---|---|---|
| Excellent | Category Leader / Moat | 4 |
| Good | Clear Differentiation | 3 |
| Average | Some Unique Features | 2 |
| Poor | Commodity / Me-Too | 1 |

To raise the score: Invest in the features that customers cite when they renew. Collect proof such as retention and win rates.

#### Common mistakes

- Do not rely on a feature list.
- A buyer asks why customers stay, and the answer needs proof such as retention.

### Technology platform

On the website: Technology Platform

#### What it is

Technology platform is the state of your code and infrastructure. A modern stack costs less to maintain and is easier for a buyer to integrate.

#### Why buyers care

A modern platform costs less to maintain. A buyer also integrates it faster.

#### Formula

This input is a question. The skill asks:

> Which description fits your technology platform?

The choices are:

- 1: Outdated & Fragile (Legacy)
- 2: Functional but Clunky
- 3: Modern & Stable
- 4: Scalable & Extensible (APIs)

#### Worked example

Sample answer: Modern & Stable.

Result: option 3

Score: 3 points of 4 (Good).

#### File that calculates it

None. You answer this input as a question.

#### Benchmark by stage

The bands do not change with the stage.

| Level | Threshold | Points |
|---|---|---|
| Excellent | Scalable & Extensible (APIs) | 4 |
| Good | Modern & Stable | 3 |
| Average | Functional but Clunky | 2 |
| Poor | Outdated & Fragile (Legacy) | 1 |

To raise the score: Retire old code that slows you down. Document the architecture.

#### Common mistakes

- Do not hide old code.
- A technical review finds it, and a hidden problem costs more than a stated one.

### Market growth

On the website: Market Growth

#### What it is

Market growth is the yearly growth rate of your market. A growing market gives you tailwinds and lowers the risk for a buyer.

#### Why buyers care

A growing market lifts your results with less effort. A shrinking market adds risk for a buyer.

#### Formula

This input is a question. The skill asks:

> Which description fits the growth of your market?

The choices are:

- 1: Stagnant / Declining
- 2: Modest (5-10%)
- 3: Healthy (10-15%)
- 4: Strong (>15%)

#### Worked example

Sample answer: Healthy (10-15%).

Result: option 3

Score: 3 points of 4 (Good).

#### File that calculates it

None. You answer this input as a question.

#### Benchmark by stage

The bands do not change with the stage.

| Level | Threshold | Points |
|---|---|---|
| Excellent | Strong (>15%) | 4 |
| Good | Healthy (10-15%) | 3 |
| Average | Modest (5-10%) | 2 |
| Poor | Stagnant / Declining | 1 |

To raise the score: Pick a segment that grows faster than the whole market. Cite a source for your growth number.

#### Common mistakes

- Quote a growth number from a source that you can name.
- A guess does not hold in diligence.

### Market attractiveness

On the website: Market Attractiveness

#### What it is

Market attractiveness is how favorable your market is for a buyer. Buyers look for room to consolidate and a high lifetime value per customer.

#### Why buyers care

A buyer looks for markets with room for consolidation and a high lifetime value for each customer.

#### Formula

This input is a question. The skill asks:

> Which description fits your market?

The choices are:

- 1: Challenging
- 2: Moderate
- 3: Attractive
- 4: Highly Attractive

#### Worked example

Sample answer: Attractive.

Result: option 3

Score: 3 points of 4 (Good).

#### File that calculates it

None. You answer this input as a question.

#### Benchmark by stage

The bands do not change with the stage.

| Level | Threshold | Points |
|---|---|---|
| Excellent | Highly Attractive | 4 |
| Good | Attractive | 3 |
| Average | Moderate | 2 |
| Poor | Challenging | 1 |

To raise the score: Focus on segments with a high lifetime value and few strong rivals. Test the segment with data.

#### Common mistakes

- Do not describe the market you wish you served.
- Describe the market of your current customers.

### Total addressable market

On the website: Total Addressable Market (TAM)

#### What it is

TAM is the total yearly revenue available to your product if you won every customer. A large and clear TAM tells a buyer that you have room to grow.

#### Why buyers care

A large market gives a buyer room to grow the business. A small market caps the upside.

#### Formula

This input is a question. The skill asks:

> Which band holds your TAM?

The choices are:

- 1: Narrow (<$100M)
- 2: Modest ($100-200M)
- 3: Well-Defined ($200-500M)
- 4: Large (>$500M)

#### Worked example

Sample answer: Well-Defined ($200-500M).

Result: option 3

Score: 3 points of 4 (Good).

#### File that calculates it

None. You answer this input as a question.

#### Benchmark by stage

The bands do not change with the stage.

| Level | Threshold | Points |
|---|---|---|
| Excellent | Large (>$500M) | 4 |
| Good | Well-Defined ($200-500M) | 3 |
| Average | Modest ($100-200M) | 2 |
| Poor | Narrow (<$100M) | 1 |

To raise the score: Build the figure from customer counts and price. Show the buyer the source of each count.

#### Common mistakes

- Do not multiply every company in the world by your price.
- Count only the customers that you can reach.

### Market position

On the website: Market Position

#### What it is

Market position is your rank in your segment. A company that owns its segment has pricing power and attracts inbound interest.

#### Why buyers care

A leader in its segment holds pricing power and gets inbound interest. A follower must pay for growth.

#### Formula

This input is a question. The skill asks:

> Which description fits your position in your segment?

The choices are:

- 1: Weak / Unclear
- 2: Competitive Player
- 3: Established Leader
- 4: Dominant / Preferred

#### Worked example

Sample answer: Established Leader.

Result: option 3

Score: 3 points of 4 (Good).

#### File that calculates it

None. You answer this input as a question.

#### Benchmark by stage

The bands do not change with the stage.

| Level | Threshold | Points |
|---|---|---|
| Excellent | Dominant / Preferred | 4 |
| Good | Established Leader | 3 |
| Average | Competitive Player | 2 |
| Poor | Weak / Unclear | 1 |

To raise the score: Narrow your segment until you lead it. Show the evidence, such as your share of new deals.

#### Common mistakes

- Define your segment with evidence.
- A segment that fits only you is not a segment.

### Financial readiness

On the website: Financial readiness

#### What it is

Financial readiness is the quality of your books and your reporting. A buyer models future cash flow from closed, consistent books. Each level builds on the level before it. Pick the highest level that is true today.

#### Why buyers care

A buyer builds a cash flow model from your books. Closed and consistent books make that model reliable. A gap between your metrics and your financials points to weak controls.

#### Formula

This input is a question. The skill asks:

> Which level describes financial readiness in your company today?

The choices are:

- 0: Informal records
- 1: Cash-basis books closed quarterly
- 2: Accrual books, SaaS chart of accounts, revenue recognized over the term
- 3: Monthly close in 30 days, billing reconciles to P&L, CPA-reviewed, 2 to 3 years history
- 4: Live dashboard, budget within 10%, 3 years history
- 5: Sell-side QoE in the last 12 months or audited

#### Worked example

Sample answer: level 2, "Accrual books, SaaS chart of accounts, revenue recognized over the term".

Result: level 2

Score: 4 points of 4 at stage 1, where the required level is 1. 1 point of 4 at stage 5, where the required level is 5.

<!-- pagebreak -->

#### File that calculates it

None. You answer this input as a question.

#### Benchmark by stage

The stage sets the level that a buyer expects.

| Stage | Required level | Level text |
|---|---|---|
| 1 | 1 | Cash-basis books closed quarterly |
| 2 | 2 | Accrual books, SaaS chart of accounts, revenue recognized over the term |
| 3 | 3 | Monthly close in 30 days, billing reconciles to P&L, CPA-reviewed, 2 to 3 years history |
| 4 | 4 | Live dashboard, budget within 10%, 3 years history |
| 5 | 5 | Sell-side QoE in the last 12 months or audited |

To raise the score: Close the books on a fixed schedule. Move to accrual books by $500K of ARR. Reconcile billing ARR to recognized revenue each quarter.

#### Common mistakes

- Do not claim accrual books if you book revenue at the invoice date.
- Level 2 needs revenue recognized over the term.

### Management depth

On the website: Management depth

#### What it is

Management depth is how many leaders run the company besides you. A buyer pays for a team that stays after the sale. Each level builds on the level before it. Pick the highest level that is true today.

#### Why buyers care

A buyer tests founder-led sales first. Revenue that depends on you earns a discount.

#### Formula

This input is a question. The skill asks:

> Which level describes management depth in your company today?

The choices are:

- 0: Founder closes every deal and runs every function
- 1: A second person closes deals; key employees on agreements
- 2: A sales lead owns the pipeline; retention plan for key staff
- 3: A GM or COO has run operations for 6+ months
- 4: Leaders for product, engineering, sales, finance, 12+ months; founder in under 10% of deals

#### Worked example

Sample answer: level 2, "A sales lead owns the pipeline; retention plan for key staff".

Result: level 2

Score: 4 points of 4 at stage 1, where the required level is 1. 2 points of 4 at stage 5, where the required level is 4.

<!-- pagebreak -->

#### File that calculates it

None. You answer this input as a question.

#### Benchmark by stage

The stage sets the level that a buyer expects.

| Stage | Required level | Level text |
|---|---|---|
| 1 | 1 | A second person closes deals; key employees on agreements |
| 2 | 1 | A second person closes deals; key employees on agreements |
| 3 | 3 | A GM or COO has run operations for 6+ months |
| 4 | 4 | Leaders for product, engineering, sales, finance, 12+ months; founder in under 10% of deals |
| 5 | 4 | Leaders for product, engineering, sales, finance, 12+ months; founder in under 10% of deals |

To raise the score: Hire or promote a second closer, then a sales lead, then a general manager. Put key people on agreements with a retention bonus that vests after close.

#### Common mistakes

- A title does not make a leader.
- Each level needs a person who has run the function for the stated time.

### Founder independence

On the website: Founder independence

#### What it is

Founder independence is how long the business runs without you. A buyer prices the business that the buyer can run without you. Each level builds on the level before it. Pick the highest level that is true today.

#### Why buyers care

A buyer pays less for a business that stops when you leave. Each function that needs you adds a discount or an earn-out.

#### Formula

This input is a question. The skill asks:

> Which level describes founder independence in your company today?

The choices are:

- 0: Revenue or service drops if the founder is away a week
- 1: The founder can leave for 2 weeks
- 2: 1 month
- 3: 3 months
- 4: The business runs without the founder

#### Worked example

Sample answer: level 2, "1 month".

Result: level 2

Score: 4 points of 4 at stage 1, where the required level is 1. 2 points of 4 at stage 5, where the required level is 3.

<!-- pagebreak -->

#### File that calculates it

None. You answer this input as a question.

#### Benchmark by stage

The stage sets the level that a buyer expects.

| Stage | Required level | Level text |
|---|---|---|
| 1 | 1 | The founder can leave for 2 weeks |
| 2 | 2 | 1 month |
| 3 | 2 | 1 month |
| 4 | 3 | 3 months |
| 5 | 3 | 3 months |

To raise the score: Plan an absence and note what breaks. Fix it and repeat until a month away changes nothing.

#### Common mistakes

- Do not count an idea of an absence as proof.
- Take the absence, then check what broke.

### Operating system

On the website: Operating system

#### What it is

Operating system is how well your roles and processes are written down. Written processes let a new owner run the company. Each level builds on the level before it. Pick the highest level that is true today.

#### Why buyers care

Written roles and processes let a new owner run the company. They also cut the risk of lost knowledge.

#### Formula

This input is a question. The skill asks:

> Which level describes operating system in your company today?

The choices are:

- 0: No written roles or processes
- 1: Every role has a written description
- 2: SOPs for every recurring process; org chart current within 90 days
- 3: Hiring and 30-day onboarding documented per role

#### Worked example

Sample answer: level 2, "SOPs for every recurring process; org chart current within 90 days".

Result: level 2

Score: 4 points of 4 at stage 1, where the required level is 1. 2 points of 4 at stage 5, where the required level is 3.

#### File that calculates it

None. You answer this input as a question.

#### Benchmark by stage

The stage sets the level that a buyer expects.

| Stage | Required level | Level text |
|---|---|---|
| 1 | 1 | Every role has a written description |
| 2 | 2 | SOPs for every recurring process; org chart current within 90 days |
| 3 | 3 | Hiring and 30-day onboarding documented per role |
| 4 | 3 | Hiring and 30-day onboarding documented per role |
| 5 | 3 | Hiring and 30-day onboarding documented per role |

To raise the score: Write one page for each role and each repeat process. Keep an org chart and update it each quarter.

#### Common mistakes

- A document that nobody follows does not count.
- Pick the level that your staff follow today.

### Engineering maturity

On the website: Engineering maturity

#### What it is

Engineering maturity is how safely and how fast your team ships code. A buyer checks deployment, testing, and who has production access. Each level builds on the level before it. Pick the highest level that is true today.

#### Why buyers care

A buyer checks how you deploy, test, and control access to production. Weak practice means risk and cost after the sale.

#### Formula

This input is a question. The skill asks:

> Which level describes engineering maturity in your company today?

The choices are:

- 0: One person can deploy; no automated tests
- 1: Version control, deploy script, 2+ people with production access and a runbook
- 2: CI/CD; architecture doc and runbooks; license inventory with no copyleft
- 3: Tests on critical paths; uptime 99.9%+ tracked; 12-month roadmap
- 4: Uptime 99.95%+; a new engineer deploys within a week

#### Worked example

Sample answer: level 2, "CI/CD; architecture doc and runbooks; license inventory with no copyleft".

Result: level 2

Score: 4 points of 4 at stage 1, where the required level is 1. 2 points of 4 at stage 5, where the required level is 4.

<!-- pagebreak -->

#### File that calculates it

None. You answer this input as a question.

#### Benchmark by stage

The stage sets the level that a buyer expects.

| Stage | Required level | Level text |
|---|---|---|
| 1 | 1 | Version control, deploy script, 2+ people with production access and a runbook |
| 2 | 2 | CI/CD; architecture doc and runbooks; license inventory with no copyleft |
| 3 | 3 | Tests on critical paths; uptime 99.9%+ tracked; 12-month roadmap |
| 4 | 3 | Tests on critical paths; uptime 99.9%+ tracked; 12-month roadmap |
| 5 | 4 | Uptime 99.95%+; a new engineer deploys within a week |

To raise the score: Require code review and automated tests before release. Limit and log access to production.

#### Common mistakes

- Do not claim code review if the founder merges alone.
- Pick the level that your team follows today.

### Security posture

On the website: Security posture

#### What it is

Security posture is the set of controls that protect customer data. Buyers ask for proof, such as a SOC 2 report. Each level builds on the level before it. Pick the highest level that is true today.

#### Why buyers care

A buyer asks for proof of security, such as a SOC 2 report. A gap can delay the deal or add a holdback.

#### Formula

This input is a question. The skill asks:

> Which level describes security posture in your company today?

The choices are:

- 0: No formal controls
- 1: MFA, tested backups, access control
- 2: Written security policy and annual penetration test
- 3: SOC 2 Type II

#### Worked example

Sample answer: level 2, "Written security policy and annual penetration test".

Result: level 2

Score: 4 points of 4 at stage 1, where the required level is 1. 2 points of 4 at stage 5, where the required level is 3.

#### File that calculates it

None. You answer this input as a question.

#### Benchmark by stage

The stage sets the level that a buyer expects.

| Stage | Required level | Level text |
|---|---|---|
| 1 | 1 | MFA, tested backups, access control |
| 2 | 1 | MFA, tested backups, access control |
| 3 | 2 | Written security policy and annual penetration test |
| 4 | 3 | SOC 2 Type II |
| 5 | 3 | SOC 2 Type II |

To raise the score: Turn on MFA and backups now, write the policy, and book a pen test. Start the SOC 2 clock 12 months before a sale.

#### Common mistakes

- Do not claim a security report that you do not hold.
- A buyer asks for the document.

### Customer operations

On the website: Customer operations

#### What it is

Customer operations is how you onboard, support, and keep customers. A buyer wants a system, not a founder who does it all. Each level builds on the level before it. Pick the highest level that is true today.

#### Why buyers care

A system for onboarding, support, and renewals shows that the business does not depend on the founder. It also protects retention.

#### Formula

This input is a question. The skill asks:

> Which level describes customer operations in your company today?

The choices are:

- 0: Customer list in a spreadsheet
- 1: One system holds every customer with MRR, start date, plan, contract
- 2: Onboarding documented, under 5 founder hours per customer
- 3: Named support owner who is not the founder; response time tracked; annual NPS
- 4: CS lead with renewal and expansion targets; quarterly NPS 40+

#### Worked example

Sample answer: level 2, "Onboarding documented, under 5 founder hours per customer".

Result: level 2

Score: 4 points of 4 at stage 1, where the required level is 2. 2 points of 4 at stage 5, where the required level is 4.

<!-- pagebreak -->

#### File that calculates it

None. You answer this input as a question.

#### Benchmark by stage

The stage sets the level that a buyer expects.

| Stage | Required level | Level text |
|---|---|---|
| 1 | 2 | Onboarding documented, under 5 founder hours per customer |
| 2 | 3 | Named support owner who is not the founder; response time tracked; annual NPS |
| 3 | 3 | Named support owner who is not the founder; response time tracked; annual NPS |
| 4 | 4 | CS lead with renewal and expansion targets; quarterly NPS 40+ |
| 5 | 4 | CS lead with renewal and expansion targets; quarterly NPS 40+ |

To raise the score: Write the onboarding and renewal steps. Track health for each customer and review it each month.

#### Common mistakes

- Do not claim a tracked process that you run by hand.
- A buyer asks for the report.

### Revenue operations

On the website: Revenue operations

#### What it is

Revenue operations is how you bill, collect, and price. Failed-payment recovery and pricing tiers add revenue with no new customers. Each level builds on the level before it. Pick the highest level that is true today.

#### Why buyers care

Good billing and collection recover revenue that you already earned. Pricing tiers add revenue with no new customers.

#### Formula

This input is a question. The skill asks:

> Which level describes revenue operations in your company today?

The choices are:

- 0: Flat pricing, no dunning
- 1: Automated failed-payment recovery
- 2: 2+ pricing tiers or a usage path
- 3: Cohort retention by month with 24 months history; CAC by channel

#### Worked example

Sample answer: level 2, "2+ pricing tiers or a usage path".

Result: level 2

Score: 4 points of 4 at stage 1, where the required level is 2. 2 points of 4 at stage 5, where the required level is 3.

#### File that calculates it

None. You answer this input as a question.

#### Benchmark by stage

The stage sets the level that a buyer expects.

| Stage | Required level | Level text |
|---|---|---|
| 1 | 2 | 2+ pricing tiers or a usage path |
| 2 | 3 | Cohort retention by month with 24 months history; CAC by channel |
| 3 | 3 | Cohort retention by month with 24 months history; CAC by channel |
| 4 | 3 | Cohort retention by month with 24 months history; CAC by channel |
| 5 | 3 | Cohort retention by month with 24 months history; CAC by channel |

To raise the score: Set up failed-payment recovery and review pricing each year. Report billing and collections each month.

#### Common mistakes

- Do not claim failed-payment recovery that nobody tracks.
- A buyer asks for the recovery rate.

### Market intelligence

On the website: Market intelligence

#### What it is

Market intelligence is how well you know your customer and your competitors. A buyer trusts a growth plan that rests on written data. Each level builds on the level before it. Pick the highest level that is true today.

#### Why buyers care

A growth plan that rests on written customer and competitor data earns more trust from a buyer.

#### Formula

This input is a question. The skill asks:

> Which level describes market intelligence in your company today?

The choices are:

- 0: No written customer profile
- 1: ICP written; 70%+ of new customers match
- 2: Market growth cited from a third-party source
- 3: Competitor map with 12 months of win rate
- 4: Last 10 acquisitions in the category tracked

#### Worked example

Sample answer: level 2, "Market growth cited from a third-party source".

Result: level 2

Score: 4 points of 4 at stage 1, where the required level is 1. 2 points of 4 at stage 5, where the required level is 4.

#### File that calculates it

None. You answer this input as a question.

#### Benchmark by stage

The stage sets the level that a buyer expects.

| Stage | Required level | Level text |
|---|---|---|
| 1 | 1 | ICP written; 70%+ of new customers match |
| 2 | 1 | ICP written; 70%+ of new customers match |
| 3 | 3 | Competitor map with 12 months of win rate |
| 4 | 4 | Last 10 acquisitions in the category tracked |
| 5 | 4 | Last 10 acquisitions in the category tracked |

To raise the score: Run a win-loss review each quarter and write the results. List your top competitors and their prices.

#### Common mistakes

- A win-loss review that lives in your head does not count.
- Write it down.

### Legal readiness

On the website: Legal readiness

#### What it is

Legal readiness is the state of your company structure, IP, and contracts. Gaps in this area become holdbacks and delays at closing. Each level builds on the level before it. Pick the highest level that is true today.

#### Why buyers care

Gaps in structure, IP, and contracts turn into holdbacks and delays at closing.

#### Formula

This input is a question. The skill asks:

> Which level describes legal readiness in your company today?

The choices are:

- 0: Informal
- 1: Corporation or LLC; clean cap table; founder agreements and customer terms current
- 2: Trademark registered; all domains in a company account
- 3: Top 10 vendor contracts assignable; compliance map with no open gaps
- 4: Data inventory current within 12 months

#### Worked example

Sample answer: level 2, "Trademark registered; all domains in a company account".

Result: level 2

Score: 4 points of 4 at stage 1, where the required level is 1. 2 points of 4 at stage 5, where the required level is 4.

<!-- pagebreak -->

#### File that calculates it

None. You answer this input as a question.

#### Benchmark by stage

The stage sets the level that a buyer expects.

| Stage | Required level | Level text |
|---|---|---|
| 1 | 1 | Corporation or LLC; clean cap table; founder agreements and customer terms current |
| 2 | 2 | Trademark registered; all domains in a company account |
| 3 | 4 | Data inventory current within 12 months |
| 4 | 4 | Data inventory current within 12 months |
| 5 | 4 | Data inventory current within 12 months |

To raise the score: Get an IP assignment from every code author. Clean up contracts and the cap table before you list.

#### Common mistakes

- Do not claim signed IP assignments until every author has signed.
- A buyer checks each one.

## Part 3 How the score becomes a value

### How the score works

Each input gives points. The points depend on the value you give.

- An input with bands gives the points of the band that holds your value.
- An input with a stage benchmark gives 4 points at the benchmark. It gives 3 points at 75 percent of the benchmark, 2 at 50 percent, and 1 above 0.
- For a lower-is-better input, 4 points need a value at or below the benchmark. Then 3 points need up to 1.5 times the benchmark, 2 up to 2 times, and 1 up to 3 times.
- A ladder gives 4 times your level divided by the level that the stage requires, rounded down, with a maximum of 4.

Each input has a weight. The weights add up to 81.

1. Multiply the points by the weight for each answered input. Add the results to get the total.
2. Multiply the maximum points by the weight for each input that applies at your stage. Add the results to get the maximum total.
3. The score is the total divided by the maximum total, times 100, rounded to a whole number.

A blank input scores 0 against the full maximum, as on the website. The percent answered is the weight of the answered inputs divided by the weight of the inputs that apply.

### The multiple table

The table shows deal multiples by ARR bracket and method. Revenue means a multiple of ARR. EBITDA and SDE mean a multiple of ARR times the margin. The source is a database of private software company sales, 2015 to 2025, software publishers only. The column Deals is the number of sales in each row.

| Bracket | Method | 25th percentile | Median | 75th percentile | Deals |
|---|---|---|---|---|---|
| $0 to $2M | Revenue | 1.31x | 1.80x | 2.91x | 42 |
| $0 to $2M | EBITDA | 3.49x | 6.29x | 13.00x | 20 |
| $0 to $2M | SDE | 2.28x | 3.02x | 4.14x | 28 |
| $2M to $5M | Revenue | 1.57x | 2.18x | 3.84x | 33 |
| $2M to $5M | EBITDA | 4.98x | 6.72x | 13.89x | 21 |
| $2M to $5M | SDE | 3.82x | 4.50x | 6.13x | 12 |
| $5M to $20M | Revenue | 1.52x | 2.45x | 4.10x | 31 |
| $5M to $20M | EBITDA | 7.89x | 10.68x | 18.60x | 17 |
| $20M to $50M | Revenue | 2.50x | 3.80x | 7.50x | 45 |
| $20M to $50M | EBITDA | 10.50x | 18.20x | 30.10x | 22 |

Your ARR picks the row. The score picks a point in that row. A score of 0 gives half of the 25th percentile. A score of 25 gives the 25th percentile. A score of 50 gives the median. A score of 75 or more gives the top multiple.

### Method and blend

The skill picks one of three methods. It tests the rules below in this order. The first rule that applies wins.

1. The founder independence level is 0 or 1, and the SDE base is above 0. Use SDE. A buyer then prices the earnings of an owner-operator. The SDE base is ARR times the EBITDA margin.
2. The founder independence level is 0 or 1, and the SDE base is 0 or less. Use Revenue.
3. In every other case, read the EBITDA margin. A margin of 0 or less, or a blank, gives Revenue. A margin of 25 percent or more gives EBITDA. A margin between 0 and 25 percent gives a blend.

A founder at level 1 with a 30 percent margin matches rules 1 and 3. Rule 1 wins, so the method is SDE.

The profit weight of a blend is the margin divided by 25. The value is the Revenue value times one minus the profit weight, plus the EBITDA value times the profit weight.

The multiple table has no SDE rows at $5M and above. For SDE at those sizes, the skill uses the EBITDA row.

A ceiling limits the top multiple. It applies to every EBITDA row and to both parts of a blend. A pure Revenue value keeps the 75th percentile as its top multiple.

The ceiling is the median times the ratio of the 75th percentile to the median. That ratio is raised to the power of the ceiling percentile minus 50, divided by 25. The ceiling percentile is 60, 60, 60, 65, 65 for stages 1 to 5.

Example: in the $0 to $2M Revenue row at stage 1, the ceiling percentile is 60. The blended top multiple is 1.80 times (2.91 divided by 1.80) to the power of 0.4, which is 2.18x. A pure Revenue value keeps 2.91x.

### Caps

A cap lowers the multiple. The multiple is the lowest of the score multiple and every cap that applies.

The GRR gate caps the multiple by your GRR.

| GRR | Revenue method | EBITDA and SDE methods |
|---|---|---|
| Below 70 | The lower of 1 and the 25th percentile | The lower of 4 and the 25th percentile |
| 70 to 79 | The median | The 25th percentile |
| 80 to 89 | The square root of the median times the 75th percentile | The median |
| 90 or more, or blank | No cap | No cap |

A deal-breaker answered "no" also caps the multiple. A "not sure" does not cap it.

| Deal-breaker | Stages | Cap | Why buyers care |
|---|---|---|---|
| No open litigation, claims, or regulatory issues | 1 to 5 | The 25th percentile multiple | Any open claim becomes an escrow at close. |
| Every code author signed an IP assignment | 1 to 5 | The 25th percentile multiple | One missing assignment from an early contractor is a closing condition and a holdback. |
| Tax filings current; all revenue in the books | 1 to 5 | The 25th percentile multiple | Late filings or off-book cash make the deal an asset sale with a holdback. |
| No flat or down year in the last 3 | 1 to 3 | The lower of 1 (Revenue) or 4 (EBITDA and SDE), and the 25th percentile | At stages 1 to 3 a flat or down year makes the business difficult to sell, whatever the total. |
| No cash-flow crisis in 24 months; 3 months cash on hand | 1 to 5 | The median multiple | A recent cash squeeze pushes buyers toward earn-outs instead of cash at close. |
| Largest customers on contracts that assign on change of control | 2 to 5 | The median multiple | Contracts that block assignment delay closing and give key customers leverage. |

### The range

The range shows how sure the estimate is. The half width is 10 percent at full coverage. It grows to 35 percent at 30 percent coverage or less.

The half width is 0.10 plus 0.25 times the lower of 1 and (1 minus coverage) divided by 0.70. The low value is the value times (1 minus the half width). The high value is the value times (1 plus the half width).

### Worked example

This example uses Sample SaaS Co., with all inputs answered. It shows each step.

- ARR is $3,430,044. The website records $3,400,000, because it rounds ARR to steps of $100,000. The company sits in stage 3, so the row is $2M to $5M.
- The adjusted EBITDA margin is negative, so the method is Revenue.
- The score is 70. At that score the multiple is about 3.43x, between the median of 2.18x and the 75th percentile of 3.84x.
- GRR is 87 percent, so the GRR gate for the Revenue method applies. It caps the multiple at the square root of 2.18 times 3.84, which is 2.89x.
- Every deal-breaker is "yes", so no other cap applies.
- The multiple is 2.89x. The value is $3,400,000 times 2.8933, which is $9,837,229.
- Coverage is 100 percent, so the half width is 10 percent. The range is $8,853,506 to $10,820,952.

Owner-prepared estimate, not an appraisal or a fairness opinion. The skill states engine version 3.0.0. If the website shows a different value, the website is current.

## Part 4 What to do next

### The website

Enter your numbers at [saasvaluation.livmo.com](https://saasvaluation.livmo.com). The website saves them and tracks your value over time. Open the output sheet, enter the values in order, and save.

Come back each quarter. Update the inputs that changed, and watch the score and the value move.

### Related tools

Two more LIVMO tools help with the gaps that the score shows.

- [SaaS Sellability Checklist](https://github.com/livmo-public/exit-engineering/tree/main/saas/saas-sellability-checklist) lists what a buyer checks at your stage. Use it to fix the ladder inputs.
- [QoE Readiness](https://github.com/livmo-public/exit-engineering/tree/main/qoe-readiness) prepares your books for a Quality of Earnings report. Use it to raise financial readiness.

This guidebook is licensed under CC BY-NC-ND 4.0.
