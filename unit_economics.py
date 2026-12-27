#!/usr/bin/env python3
"""Unit economics waterfall with complete night-enabled store x night-date cost spine."""
from pathlib import Path
import pandas as pd
import zipfile,json
ROOT=Path(__file__).resolve().parents[1]
P=ROOT/"data"/"processed"
OUT=ROOT/"reports"; OUT.mkdir(exist_ok=True)
def load():
    if (P/"cleaned_orders.parquet").exists(): return pd.read_parquet(P/"cleaned_orders.parquet")
    return pd.read_csv(P/"cleaned_orders_fallback.csv",parse_dates=["created_at_ist"])
with zipfile.ZipFile(ROOT/"1797833337810-zippto_night_owl_v1.1.zip") as z:
    stores=pd.read_csv(z.open("stores.csv"))
    rider=pd.read_csv(z.open("cost_rider_by_hour.csv"))
    cost=json.loads(z.read("cost_sheet.json"))
df=load(); df=df[df.since_launch.astype(bool)].copy()
df["hour"]=pd.to_datetime(df.created_at_ist).dt.hour
df["rider_cost"]=df.hour.map(dict(zip(rider.hour,rider.rider_cost_per_order)))
df["net_revenue"]=cost["gross_margin_on_goods"]*(df.gmv-df.refund_gmv-df.discount)+df.delivery_fee
df["packaging_cost"]=cost["packaging_cost_per_order"]
df["night_order"]=df.hour.between(0,3)
night_dates=pd.date_range("2026-09-28",pd.to_datetime(df.created_at_ist).max().date(),freq="D")
eligible=stores[stores.night_enabled.astype(bool)]
spine=eligible.assign(_key=1).merge(pd.DataFrame({"night_date":night_dates,"_key":1}),on="_key").drop(columns="_key")
spine["store_night_cost"]=cost["night_store_cost_per_store_per_night_inr"]
counts=df[df.night_order].groupby(["store_id",pd.to_datetime(df.created_at_ist).dt.date]).size().rename("night_orders").reset_index()
counts.columns=["store_id","night_date","night_orders"]
counts["night_date"]=pd.to_datetime(counts["night_date"])
spine=spine.merge(counts,on=["store_id","night_date"],how="left")
spine["night_orders"]=spine.night_orders.fillna(0).astype(int)
spine["allocated_cost_per_order"]=spine.store_night_cost/spine.night_orders.replace(0,pd.NA)
fixed=spine.store_night_cost.sum()
var=df.net_revenue-df.rider_cost-df.packaging_cost
df["variable_cm"]=var
night=df[df.night_order]; day=df[~df.night_order]
night_cm=(night.variable_cm.sum()-fixed)/len(night)
day_cm=day.variable_cm.mean()
# City allocation: complete city store-night spine, zero-order nights remain charged.
city_fixed=spine.groupby("city").store_night_cost.sum()
city_rows=[]
for city,g in night.groupby("city"):
    city_rows.append({"city":city,"night_orders":len(g),"night_variable_cm":g.variable_cm.sum(),
                      "store_night_cost":city_fixed.get(city,0),
                      "night_cm_total":g.variable_cm.sum()-city_fixed.get(city,0),
                      "night_cm_per_order":(g.variable_cm.sum()-city_fixed.get(city,0))/len(g)})
pd.DataFrame(city_rows).to_csv(OUT/"city_night_margin.csv",index=False)
water=[]
for band,g in df.groupby("night_order"):
    store_cost=fixed if band else 0
    water.append({"hour_band":"Night" if band else "Day","orders":len(g),"GMV":g.gmv.sum(),
      "refunds":g.refund_gmv.sum(),"discounts":g.discount.sum(),"net_revenue":g.net_revenue.sum(),
      "rider_cost":g.rider_cost.sum(),"packaging_cost":g.packaging_cost.sum(),
      "night_store_cost":store_cost,"contribution_margin":g.net_revenue.sum()-g.rider_cost.sum()-g.packaging_cost.sum()-store_cost,
      "CM_per_order":(g.net_revenue.sum()-g.rider_cost.sum()-g.packaging_cost.sum()-store_cost)/len(g)})
pd.DataFrame(water).to_csv(OUT/"unit_economics_waterfall.csv",index=False)
spine.to_csv(OUT/"store_night_spine.csv",index=False)
print("Store-night spine rows:",len(spine),"zero-order store-nights:",int((spine.night_orders==0).sum()),"fixed cost:",fixed)
print(pd.DataFrame(water).to_string(index=False))
print(pd.DataFrame(city_rows).sort_values("night_cm_per_order").to_string(index=False))
