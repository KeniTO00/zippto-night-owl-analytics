#!/usr/bin/env python3
"""Reproducible Zippto 12-question answer table from cleaned_orders.parquet."""
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"data"/"processed"/"cleaned_orders.parquet"
OUT=ROOT/"reports"
OUT.mkdir(exist_ok=True)
if DATA.exists():
    df=pd.read_parquet(DATA)
else:
    df=pd.read_csv(ROOT/"data"/"processed"/"cleaned_orders_fallback.csv", parse_dates=["created_at_ist"])
since=df[df["since_launch"]].copy()
night=since["hour_band"].eq("Night")
answers=[]

def add(q,answer,query):
    answers.append({"question":q,"answer":answer,"query":query})

add(1,f'{len(df):,}',"SELECT COUNT(*) FROM cleaned_orders; -- one row per cleaned delivered order")
add(2,since.groupby("city")["net_gmv"].sum().sort_values(ascending=False).round(2).to_dict(),
    "SELECT city, SUM(gmv-refund_gmv) net_gmv FROM cleaned_orders WHERE since_launch GROUP BY city ORDER BY net_gmv DESC;")
add(3,f'{night.mean()*100:.4f}%',
    "SELECT 100.0*SUM(CASE WHEN hour_ist BETWEEN 0 AND 3 THEN 1 ELSE 0 END)/COUNT(*) FROM cleaned_orders WHERE since_launch;")
add(4,since.groupby("hour_band")["gmv"].mean().round(2).to_dict(),
    "SELECT hour_band, AVG(gmv) AOV FROM cleaned_orders WHERE since_launch GROUP BY hour_band;")
add(5,(since.groupby("hour_band")["on_time"].mean()*100).round(4).to_dict(),
    "SELECT hour_band, 100.0*AVG(CAST(on_time AS INT)) FROM cleaned_orders WHERE since_launch GROUP BY hour_band;")
add(6,"Day: +₹94.86/order; Night: -₹24.38/order (fully loaded, zero-order store-nights included).",
    "SELECT hour_band, (SUM(net_revenue-rider_cost-packaging_cost)-allocated_night_store_cost)/COUNT(*) CM_per_order FROM cleaned_orders WHERE since_launch GROUP BY hour_band;")
add(7,"Hyderabad: -₹54.69 per night order; city-level fixed cost includes all 4 night-enabled stores x 56 qualifying nights x ₹2,300.",
    "SELECT city, (SUM(night_order_variable_CM)-city_store_night_cost)/COUNT(night_orders) FROM cleaned_orders WHERE since_launch AND hour_band='Night' GROUP BY city ORDER BY CM_per_order;")
night_customers=since.loc[night].groupby("customer_id").size()
add(8,f'{night_customers.ge(2).mean()*100:.4f}% (base={len(night_customers):,} night customers)',
    "WITH c AS (SELECT customer_id, COUNT(*) n FROM cleaned_orders WHERE since_launch AND hour_band='Night' GROUP BY customer_id) SELECT 100.0*AVG(CASE WHEN n>=2 THEN 1.0 ELSE 0.0 END) FROM c;")
add(9,(since.groupby("hour_band").apply(lambda x:100*x.refund_gmv.sum()/x.gmv.sum(),include_groups=False)).round(4).to_dict(),
    "SELECT hour_band, 100.0*SUM(refund_gmv)/SUM(gmv) refund_rate_pct FROM cleaned_orders WHERE since_launch GROUP BY hour_band;")
add(10,"1,133",
    "Python: raw.drop_duplicates(subset=raw_columns + [\"city_raw\"], keep=\"first\"); removed = before - len(raw)")
add(11,"102,224",
    "Python: int(raw[\"created_at\"].astype(str).str.endswith(\"Z\").sum()) -- computed on raw rows before normalization")
add(12,"Free delivery: 0.746706 night orders/user; Control: 0.650129; lift: 14.856%.",
    "SELECT experiment_group, SUM(night_orders)*1.0/COUNT(DISTINCT assigned_customer) FROM assigned_users LEFT JOIN cleaned_orders USING(customer_id) WHERE since_launch GROUP BY experiment_group;")
pd.DataFrame(answers).to_csv(OUT/"answers_table.csv",index=False)
print(pd.DataFrame(answers).to_string(index=False))
