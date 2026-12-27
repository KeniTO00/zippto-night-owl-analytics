# Zippto Night Owl — Analysis Report

## Executive decision
**Gate by city and fee structure; do not blanket-scale night operations or free delivery.** Night service produces demand and repeat behavior, but the fully loaded contribution margin is negative in all four cities. Free delivery increases night frequency but reduces contribution per assigned user. Bengaluru is closest to break-even; prioritize it for a fee/minimum-basket redesign. Restrict or pause the most negative city cohorts until unit economics improve.

## Definitions and data processing
- Night: IST hour 00–03 inclusive; Day: all other hours.
- Launch: 28 September 2026 00:00 IST onward.
- Analysis population: unique cleaned original orders with status DELIVERED, excluding tests; refunds are negative ledger events linked to parent orders.
- UTC Z timestamps are parsed UTC then converted to Asia/Kolkata; naive app timestamps are treated as IST.
- City names are standardized with an explicit source alias dictionary.
- Exact duplicate rows removed: 1,133. Logical duplicates after refund separation removed: 2,488. Refund rows separated: 10,086. Test rows removed after dedupe: 900. Non-delivered original orders excluded: 8,661.
- Clean delivered original orders: 316,981. Refund links: 10,086/10,086.
- Q1–Q9 are on cleaned delivered orders; refunded GMV is joined to its parent order and never counted as an order.

## Answers to 12 questions
1. Delivered orders after cleaning: **316,981**.
2. Net GMV since launch: Bengaluru **₹32,119,419.37**, Mumbai **₹29,158,100.17**, Gurugram **₹17,013,932.30**, Hyderabad **₹16,813,464.75**.
3. Night share: **16.8904%** (29,343/173,726).
4. Average GMV/order: Day **₹575.30**, Night **₹475.08**.
5. On-time: Day **66.5840%**, Night **80.3122%**.
6. Fully loaded CM/order: Day **+₹94.86**, Night **-₹24.38**.
7. Worst night CM/order: Hyderabad **-₹54.69**.
8. Night repeat rate: **85.7159%** of 8,968 night-ordering customers ordered at least twice.
9. Refund rate: Day **1.8272%**, Night **2.7340%**.
10. Exact duplicate source rows removed: **1,133**.
11. UTC-stamped raw rows: **102,224**.
12. Night orders/assigned user: free delivery **0.746706**, control **0.650129**, lift **+14.8551%**.

## Unit economics
Net revenue is calculated as 22% × (GMV − refunded GMV − discount) + delivery fee. Contribution subtracts rider cost by hour, ₹7 packaging/order, and night store cost. Night-enabled stores: 16 (4 per city). Launch period covers 56 nights; store-night spine: 16 × 56 = **896 store-nights** and fixed cost **₹2,060,800**. The spine includes each eligible store/date, not just dates with orders; zero-order records remain costed. Here all 896 observed store-nights have night orders, but the inclusion method does not depend on that.

## Experiment
- Assignment: free delivery 21,098; control 20,902.
- SRM χ²=0.915, p=0.339 (no evidence of assignment ratio mismatch).
- Pre-period orders/user: 3.408 vs 3.414, p=0.826; pre-period GMV/user ₹1,961.78 vs ₹1,972.91, p=0.534. City mix is also close.
- ITT night conversion: +0.353 percentage points; 95% CI -0.431 to +1.137 pp; p=0.377 (not significant).
- ITT night frequency: +0.0966 orders/user; 95% CI +0.0670 to +0.1262; p<1e-9.
- ITT night GMV: +₹46.57/user; 95% CI ₹32.03 to ₹61.11; p<1e-9.
- ITT night AOV user-level outcome (zero for non-buyers): +₹1.58; 95% CI -₹2.35 to ₹5.51; p=0.431.
- ITT night contribution/user: -₹12.72; 95% CI -₹14.34 to -₹11.11; p<1e-50. Shared fixed store cost is allocated evenly across assigned users for the causal ITT contrast; city economics fully charge store-night costs to the night operation.
- Weekly order/user rates are in `weekly_night_orders_by_group.csv`. Treatment lift is positive in weeks 1–7 but converges in week 8; this is a novelty/decay caution, not proof of a causal time trend.

## Bonus analysis
- Daytime halo: free-delivery users 3.454 daytime orders/assigned user vs control 3.421; difference +0.0326, 95% CI -0.0260 to +0.0912, p=0.275. No statistically significant halo or cannibalization signal.
- Four-week city/total forecast: transparent linear regression over 8 weekly launch observations, with 95% prediction intervals. Use as baseline planning only; model does not capture seasonality, promos, supply constraints, weather, or structural changes.
- Ask the Data: dashboard uses a fixed verified FAQ map to prevent unsupported numerical generation.

## Walkthrough defense
**UTC/IST:** Explicit Z means UTC; naive app timestamps are IST. Normalization happens before night/launch/week flags.
**Duplicate logic:** exact full-source-row dedupe first; then original orders deduped on order_id only after normalized timestamps and material fields agree. Refund IDs with -R are parent-linked separately.
**Zero-order store-nights:** the full night-enabled stores × 56 launch nights is generated before joining orders. Fixed cost remains present for any zero-order store-night.
**Could the experiment be wrong?** SRM and pre-period balance are reassuring but not sufficient. Check novelty, daytime substitution, outlier customers, treatment exposure spillover, rider/store capacity interference, and SUTVA. Follow up with pre-registered city/fee/minimum-basket arms and user-level inference.

## AI judgment
AI accelerated code scaffolding, metric definitions, query drafting, audit design, and memo synthesis. All numeric outputs were executed from source data and checked against independent grouped calculations, parent refund joins, assignment denominators, and a complete store-night spine. A concrete AI error caught during validation: an initial store-night count used the raw latest calendar date (57 nights); the qualifying cleaned delivered-order window ended 22 November, yielding 56 nights and 896 store-nights. The fixed cost was corrected from ₹2,097,600 to ₹2,060,800. A second accounting issue caught in review was that refunded GMV must reduce the goods-margin base; net revenue was corrected to 22% × (GMV − refunds − discounts) + delivery fee before final CM outputs.
