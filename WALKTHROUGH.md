# 20-minute walkthrough defense — Zippto Night Owl

## Suggested timing
- 0–2 min: business question, decision, dashboard tour
- 2–6 min: cleaning, UTC/IST and refunds
- 6–10 min: unit economics and fixed-store-cost spine
- 10–15 min: experiment design, ITT and uncertainty
- 15–18 min: bonus analysis, forecast and Ask the Data
- 18–20 min: limitations, AI judgment and questions

## 1. Cleaning defense
**UTC/IST rule:** explicit `Z` means UTC and is parsed as UTC then converted to Asia/Kolkata. Naive timestamps from the app source are treated as IST. The source system is retained so timezone conversion happens before night/day, launch, or week classification. There are 102,224 UTC rows.

**Duplicates:** exact full-row duplicate removal is 1,133. Refund rows are separated first because they are ledger events, not placed orders. Remaining original orders are deduplicated by `order_id` only after checking customer/store/rider/city, normalized timestamp, status and financial/delivery fields for conflicts. 2,488 extra logical duplicates are removed. If conflicting material fields existed, the pipeline would stop rather than silently choose one.

**Refunds:** 10,086 negative rows with `-R` IDs are parent-linked, checked for negative GMV and parent existence, aggregated to `refund_gmv`, then joined to delivered parent orders. Refund rows do not count as orders.

**Status and tests:** 900 test/internal records removed; 8,661 non-delivered original records excluded. Final Q1–Q9 population: 316,981 unique cleaned delivered orders.

## 2. Contribution margin defense
Net revenue is goods margin × (GMV − refunds − discounts) + delivery fee. Then subtract rider cost by hour, packaging ₹7/order, and night store fixed cost ₹2,300 per eligible store-night.

There are 16 night-enabled stores and 56 qualifying launch nights: 896 store-nights, ₹2,060,800. Build the store × night-date spine first, then left-join night order counts. This design preserves cost when a store has zero orders. Night variable contribution is not enough to cover the fixed store cost; fully loaded night CM/order is −₹24.38. Day is +₹94.86. City CM uses the full city store-night costs.

## 3. Experiment defense
Assignment is 21,098 free delivery and 20,902 control. SRM χ²=0.915, p=0.339; no SRM evidence. Pre-period orders/user p=0.826 and GMV/user p=0.534; city mix is close. ITT aggregates outcomes to every assigned customer, including zero-order customers.

Free delivery lifts night orders/user by 0.09658 (95% CI 0.06696–0.12619; p=1.66e−10), but night contribution/user falls ₹12.72 (95% CI −₹14.34 to −₹11.11; p=8.28e−54). Conversion lift +0.353 pp is not significant (p=0.377). Weekly lift nearly vanishes in week 8; this may indicate novelty decay, but eight weeks do not prove a causal decay mechanism. Daytime halo is +0.0326 orders/user and not significant (p=0.275).

## Could the experiment be wrong?
- SRM and baseline balance are useful diagnostics, not proof that all assignment assumptions hold.
- Users may share stores, riders, households, or capacity; interference can violate SUTVA.
- Outlier heavy users can affect mean frequency/GMV; show distribution and robust sensitivity checks if asked.
- Promo exposure or delivery-fee eligibility could differ from assignment; analyze ITT by assignment, not treatment received.
- Novelty and seasonality can affect weekly patterns; run a longer follow-up.
- A simple linear forecast on eight weekly observations has wide intervals and cannot model holidays, supply, promo, weather or city shocks.

## AI judgment answer
AI helped scaffold Python/SQL, propose audit checks, summarize experiment outputs and draft the memo. I executed scripts against the archive, checked output counts, refund parent links, assignment denominators and fixed-cost spine. One AI error was the first 57-night estimate; date-boundary verification showed 56 qualifying nights and 896 store-nights. Refunds also needed to reduce the goods-margin base; this was reconciled before the final figures. I reviewed and understand each shipped script; I will not claim an AI-generated line is correct without validation.
