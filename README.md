# Zippto Night Owl — Analytics Case Submission

**Decision:** Gate midnight delivery by city and fee structure. Night demand is real, but fully loaded contribution is negative in every city. Free delivery raises night frequency while reducing contribution per assigned user. Bengaluru is closest to break-even and should be the first city for a fee/minimum-basket redesign—not a blanket scale recommendation.

## Live dashboard
Deploy this repository to Streamlit Community Cloud using `app.py` as the entry point. The dashboard builds its cleaned dataset from the included original v1.1 archive on first startup if the processed data is absent. It exposes city, hour band, week, time period, and experiment group filters; KPI cards; unit-economics waterfall; city drill-down; order-level table/download; experiment ITT, randomization, novelty; forecast; and a deterministic Ask the Data panel.

> **Deployment status:** dashboard code is prepared and locally syntax-checked. It is not yet publicly deployed; deployment requires the user's GitHub and Streamlit accounts. Do not represent a local app as a live URL.

## Main verified outputs
- Clean delivered orders: **316,981**
- Post-launch delivered orders: **173,726**; night orders **29,343** (**16.8904%**)
- Night/day GMV AOV: **₹475.08 / ₹575.30**
- Night/day on-time: **80.3122% / 66.5840%**
- Night/day fully loaded CM/order: **−₹24.38 / +₹94.86**
- Night repeat: **85.7159%** among 8,968 customers with at least one night order
- Worst city night CM/order: **Hyderabad −₹54.69**
- Free/control night orders per assigned user: **0.746706 / 0.650129**, lift **14.8551%**
- Night frequency ITT difference **+0.09658 orders/user**, 95% CI **0.06696 to 0.12619**, p **1.66e−10**
- Night contribution ITT **−₹12.72/user**, 95% CI **−₹14.34 to −₹11.11**, p **8.28e−54**
- Daytime halo ITT **+0.03263 orders/user**, 95% CI **−0.02598 to +0.09124**, p **0.275** (not significant)

## Cleaning definitions and audit
- Night = local IST hour 00–03; Day = all other hours.
- Launch = 28 Sep 2026 00:00 IST onward.
- Explicit UTC `Z` timestamps convert from UTC to Asia/Kolkata; naive app timestamps are interpreted as IST.
- Exact duplicate full source rows: 1,133 removed.
- Refund rows: 10,086 separated and linked by `-R` parent ID; they are negative financial events, not orders.
- Logical duplicate original-order rows: 2,488 removed after material-field/timestamp conflict checks.
- Test/internal orders: 900 excluded.
- Non-delivered statuses: 8,661 excluded from Q1–Q9.
- Final cleaned delivered orders: 316,981.
- Raw UTC-stamped rows: 102,224.

## Unit economics
Goods net revenue = `gross_margin_on_goods × (GMV − refunds − discounts) + delivery_fee`.
Contribution = net revenue − rider cost by hour − packaging − night store fixed cost.
The fixed night store cost is calculated using all eligible stores × 56 launch night dates = **896 store-nights**, total **₹2,060,800**. The store-night spine is generated before joining transactions and retains zero-order store-nights.

## Run locally (Windows)
1. Install Python 3.11+ from python.org and check “Add Python to PATH”.
2. Extract this repository ZIP into a folder such as `C:\ZipptoNightOwl`.
3. Open that folder in Command Prompt or VS Code terminal.
4. Run:

```bat
python -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python src\clean.py
python src\unit_economics.py
python src\experiment.py
python src\bonus.py
python src\queries_12.py
streamlit run app.py
```

The browser opens the dashboard at the local Streamlit address. The app can also create the cleaned data automatically on first launch. `pyarrow` creates the Parquet output; the cleaner writes a CSV fallback if Parquet is unavailable.

## Files
- `src/clean.py` — cleaning and audit log
- `src/queries_12.py` — all 12 answer values and SQL-style query definitions
- `src/unit_economics.py` — revenue waterfall and complete store × night-date spine
- `src/experiment.py` — SRM, baseline balance, ITT CIs/p-values, weekly novelty
- `src/bonus.py` — daytime halo and four-week forecast
- `sql/queries.sql` — SQL reference queries
- `reports/answers_table.csv` — answers plus query text
- `reports/analysis_report.md` — full report and defense notes
- `reports/CFO_memo_1page.pdf` — one-page CFO decision memo
- `reports/*.csv` — financial, experiment, halo, forecast, audit outputs
- `1797833337810-zippto_night_owl_v1.1.zip` — original source archive for reproducibility

## Experiment interpretation
Assignment is close to 50/50 (SRM χ²=0.915, p=0.339). Pre-period orders/user and GMV/user balance are not statistically different. Frequency lift is statistically significant; conversion and the zero-filled user-level ticket proxy are not. Contribution per assigned user is materially lower in free delivery. Week 8 frequency lift nearly disappears, consistent with a possible novelty-decay pattern but not sufficient alone to establish causality. Daytime halo is not significant.

## AI judgment
AI accelerated the scaffolding, metric definitions, code drafting, audit design, and report synthesis. All reported figures were recomputed by scripts from the supplied raw archive and cross-checked through refund-parent joins, assignment-level denominators, and the store-night spine. A concrete error caught in validation: the first store-night estimate counted 57 calendar nights, while the qualifying delivered-order window ends 22 Nov and contains 56 launch nights. The fixed-cost total was corrected to 896 × ₹2,300 = ₹2,060,800. Another correction ensured refunded GMV reduces the goods-margin revenue base. AI-generated code and results should be reviewed by the entrant before submission and walkthrough.

## Walkthrough preparation
See `WALKTHROUGH.md` for a concise 20-minute defense script. This is a case project, not production financial advice; the forecast is a simple 8-week linear baseline and may not capture seasonality, promotions, weather, or capacity constraints.
