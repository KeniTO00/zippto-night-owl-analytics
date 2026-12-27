#!/usr/bin/env python3
"""Daytime halo/cannibalization and simple transparent 4-week night-demand forecast."""
from pathlib import Path
import pandas as pd,numpy as np
from scipy import stats
import zipfile
ROOT=Path(__file__).resolve().parents[1]; P=ROOT/"data"/"processed"; OUT=ROOT/"reports"; OUT.mkdir(exist_ok=True)
df=pd.read_csv(P/"cleaned_orders_fallback.csv",parse_dates=["created_at_ist"])
with zipfile.ZipFile(ROOT/"1797833337810-zippto_night_owl_v1.1.zip") as z:
    assignment=pd.read_csv(z.open("experiment_assignment.csv"))
post=df[df.since_launch.astype(bool)].copy()
# Daytime outcome ITT, assigned users including zero orders
post["day"]=post.hour_band.eq("Day")
day=post[post.day].groupby("customer_id").size().rename("day_orders")
u=assignment.merge(day,on="customer_id",how="left").fillna({"day_orders":0})
a=u[u.experiment_group=="free_delivery"].day_orders;b=u[u.experiment_group=="control"].day_orders
tt=stats.ttest_ind(a,b,equal_var=False)
diff=a.mean()-b.mean(); se=np.sqrt(a.var(ddof=1)/len(a)+b.var(ddof=1)/len(b))
halo={"treatment_day_orders_per_user":a.mean(),"control_day_orders_per_user":b.mean(),"ITT_diff":diff,
      "p_value":tt.pvalue,"CI95_low":diff-1.96*se,"CI95_high":diff+1.96*se}
pd.DataFrame([halo]).to_csv(OUT/"daytime_halo.csv",index=False)
# Weekly total/city night orders; OLS trend with 95% prediction interval (simple, transparent baseline)
night=post[post.hour_band.eq("Night")]
night["week"]=night.week_since_launch
forecasts=[]
for city in ["All"]+sorted(df.city.unique()):
    g=night if city=="All" else night[night.city==city]
    y=g.groupby("week").size().reindex(range(1,9),fill_value=0).to_numpy(dtype=float)
    x=np.arange(1,9,dtype=float)
    slope,intercept,r,p,stderr=stats.linregress(x,y)
    resid=y-(intercept+slope*x); s=np.sqrt((resid@resid)/(len(y)-2))
    for w in range(9,13):
        pred=intercept+slope*w
        se_pred=s*np.sqrt(1+1/len(y)+(w-x.mean())**2/((x-x.mean())@(x-x.mean())))
        lo=max(0,pred-stats.t.ppf(.975,len(y)-2)*se_pred); hi=max(0,pred+stats.t.ppf(.975,len(y)-2)*se_pred)
        forecasts.append({"city":city,"forecast_week":w,"forecast_night_orders":max(0,pred),"prediction_interval_95_low":lo,"prediction_interval_95_high":hi,"method":"OLS linear trend on 8 observed launch weeks"})
pd.DataFrame(forecasts).to_csv(OUT/"night_order_forecast_4w.csv",index=False)
print("Daytime halo ITT:",halo)
print(pd.DataFrame(forecasts).to_string(index=False))
