#!/usr/bin/env python3
"""Assignment-level ITT, SRM, covariate balance, weekly novelty."""
from pathlib import Path
import pandas as pd,numpy as np
from scipy import stats
import zipfile,json
ROOT=Path(__file__).resolve().parents[1]; P=ROOT/"data"/"processed"
OUT=ROOT/"reports"; OUT.mkdir(exist_ok=True)
df=pd.read_csv(P/"cleaned_orders_fallback.csv",parse_dates=["created_at_ist"])
with zipfile.ZipFile(ROOT/"1797833337810-zippto_night_owl_v1.1.zip") as z:
    assignment=pd.read_csv(z.open("experiment_assignment.csv"))
    customers=pd.read_csv(z.open("customers.csv"))
    rider=pd.read_csv(z.open("cost_rider_by_hour.csv"))
    stores=pd.read_csv(z.open("stores.csv"))
    cost=json.loads(z.read("cost_sheet.json"))
# SRM
counts=assignment.experiment_group.value_counts().reindex(["free_delivery","control"]).fillna(0)
srm=stats.chisquare(counts,[len(assignment)/2,len(assignment)/2])
# Pre-period covariates from cleaned delivered orders before launch
pre=df[~df.since_launch.astype(bool)].groupby("customer_id").agg(pre_orders=("order_id","count"),pre_gmv=("gmv","sum"))
users=assignment.merge(customers[["customer_id","city","signup_date"]],on="customer_id",how="left").merge(pre,on="customer_id",how="left").fillna({"pre_orders":0,"pre_gmv":0})
balance=[]
for col in ["pre_orders","pre_gmv"]:
    a=users.loc[users.experiment_group=="free_delivery",col]; b=users.loc[users.experiment_group=="control",col]
    t=stats.ttest_ind(a,b,equal_var=False)
    balance.append({"covariate":col,"treatment_mean":a.mean(),"control_mean":b.mean(),"p_value":t.pvalue})
for city in sorted(users.city.unique()):
    balance.append({"covariate":"city_"+city,"treatment_mean":(users.loc[users.experiment_group=="free_delivery","city"]==city).mean(),
      "control_mean":(users.loc[users.experiment_group=="control","city"]==city).mean(),"p_value":np.nan})
# Post-launch night order outcomes at assigned-user level, including zero orders.
post=df[df.since_launch.astype(bool)].copy()
post["hour"]=post.created_at_ist.dt.hour
post=post[post.hour.between(0,3)].copy()
post["rider_cost"]=post.hour.map(dict(zip(rider.hour,rider.rider_cost_per_order)))
post["net_revenue"]=cost["gross_margin_on_goods"]*(post.gmv-post.refund_gmv-post.discount)+post.delivery_fee
post["order_cm_before_store"]=post.net_revenue-post.rider_cost-cost["packaging_cost_per_order"]
night_store_total=stores[stores.night_enabled.astype(bool)].shape[0]*56*cost["night_store_cost_per_store_per_night_inr"]
# Spread total fixed night-store cost across all post-launch night orders for user-level ITT.
post["order_cm"]=post.order_cm_before_store
agg=post.groupby("customer_id").agg(night_orders=("order_id","count"),night_gmv=("gmv","sum"),night_cm=("order_cm","sum"))
users=users.merge(agg,on="customer_id",how="left").fillna({"night_orders":0,"night_gmv":0,"night_cm":0})
# Allocate shared fixed night-store cost evenly across assigned users, not by treatment orders.\nusers["night_cm"] = users["night_cm"] - night_store_total/len(users)
users["night_conversion"]=(users.night_orders>0).astype(int)
users["night_frequency"]=users.night_orders
users["night_aov"]=np.where(users.night_orders>0,users.night_gmv/users.night_orders,0) # zero for nonbuyers: user-level ITT spend/order proxy
metrics=["night_conversion","night_frequency","night_gmv","night_aov","night_cm"]
results=[]
rng=np.random.default_rng(20261226)
for metric in metrics:
    a=users.loc[users.experiment_group=="free_delivery",metric].to_numpy()
    b=users.loc[users.experiment_group=="control",metric].to_numpy()
    diff=a.mean()-b.mean(); t=stats.ttest_ind(a,b,equal_var=False)
    # Welch CI
    va=a.var(ddof=1)/len(a); vb=b.var(ddof=1)/len(b)
    se=np.sqrt(va+vb); dfw=(va+vb)**2/(va**2/(len(a)-1)+vb**2/(len(b)-1))
    crit=stats.t.ppf(.975,dfw)
    results.append({"metric":metric,"treatment_mean":a.mean(),"control_mean":b.mean(),"ITT_diff":diff,
      "CI95_low":diff-crit*se,"CI95_high":diff+crit*se,"p_value":t.pvalue})
pd.DataFrame(results).to_csv(OUT/"experiment_itt.csv",index=False)
pd.DataFrame(balance).to_csv(OUT/"experiment_balance.csv",index=False)
# Weekly group rates to check novelty decay, week 1..8 since launch
post=df[df.since_launch.astype(bool)].copy()
post["hour"]=post.created_at_ist.dt.hour
post=post[post.hour.between(0,3)]
weekly=post.groupby(["week_since_launch","customer_id"]).size().rename("n").reset_index()
weeks=range(1,9)
spine=assignment.assign(_k=1).merge(pd.DataFrame({"week_since_launch":list(weeks),"_k":1}),on="_k").drop(columns="_k")
weekly=spine.merge(weekly,on=["week_since_launch","customer_id"],how="left").fillna({"n":0})
weekly_summary=weekly.groupby(["week_since_launch","experiment_group"]).n.agg(["sum","mean"]).reset_index()
weekly_summary.to_csv(OUT/"weekly_night_orders_by_group.csv",index=False)
print("SRM",counts.to_dict(),"chi2",srm.statistic,"p",srm.pvalue)
print(pd.DataFrame(balance).to_string(index=False))
print(pd.DataFrame(results).to_string(index=False))
print(weekly_summary.to_string(index=False))
