import streamlit as st
import pandas as pd
import numpy as np
from pathlib import Path
import zipfile, json, subprocess, sys
ROOT=Path(__file__).resolve().parent
P=ROOT/'data'/'processed'

st.set_page_config(page_title='Zippto Night Owl | CFO Analytics',page_icon='🦉',layout='wide')

@st.cache_data
def load_data():
    pq=P/'cleaned_orders.parquet'; csv=P/'cleaned_orders_fallback.csv'
    if pq.exists(): return pd.read_parquet(pq)
    if csv.exists(): return pd.read_csv(csv,parse_dates=['created_at_ist'])
    # On fresh Streamlit Cloud deploy, build cleaned data from the included raw archive.
    subprocess.run([sys.executable,str(ROOT/'clean.py')],cwd=ROOT,check=True)
    if pq.exists(): return pd.read_parquet(pq)
    return pd.read_csv(csv,parse_dates=['created_at_ist'])

@st.cache_data
def get_costs():
    with zipfile.ZipFile(ROOT/'1797833337810-zippto_night_owl_v1.1.zip') as z:
        stores=pd.read_csv(z.open('stores.csv'))
        rider=pd.read_csv(z.open('cost_rider_by_hour.csv'))
        cost=json.loads(z.read('cost_sheet.json'))
        assignment=pd.read_csv(z.open('experiment_assignment.csv'))
    return stores,rider,cost,assignment

df=load_data().copy(); stores,rider,cost,assignment=get_costs()
df['created_at_ist']=pd.to_datetime(df['created_at_ist'])
df['week_label']=df['week_since_launch'].apply(lambda x: f'W{x}' if x>0 else 'Pre-launch')

st.title('🦉 Zippto Night Owl | CFO Analytics')
st.caption('Reproducible decision dashboard • Cleaned delivered orders • Refund events linked to parent orders • All timestamps normalized to IST')

with st.sidebar:
    st.header('Filters')
    cities=st.multiselect('City',sorted(df.city.dropna().unique()),default=sorted(df.city.dropna().unique()))
    bands=st.multiselect('Hour band',['Night','Day'],default=['Night','Day'])
    weeks=st.multiselect('Week',sorted(df.week_label.unique()),default=sorted(df.week_label.unique()))
    period=st.radio('Period',['Since launch','All 16 weeks'],index=0)
    group=st.selectbox('Experiment assignment',['All users','Free delivery','Control'])
    st.caption('Experiment group filter applies at customer level. Assignment users with no orders remain included in experiment readout, not order tables.')

x=df[df.city.isin(cities)&df.hour_band.isin(bands)&df.week_label.isin(weeks)].copy()
if period=='Since launch': x=x[x.since_launch.astype(bool)]
if group!='All users':
    target='free_delivery' if group=='Free delivery' else 'control'
    x=x.merge(assignment[['customer_id','experiment_group']],on='customer_id',how='left')
    x=x[x.experiment_group.eq(target)]

# Filter-aware contribution margin. Fixed night store costs are charged once per selected city/store-night,
# not allocated only over nights with transactions. Customer-group filtered CM is shown as variable CM plus
# fixed cost allocated to that group by share of night orders for transparent segment comparison.
x['hour']=x['created_at_ist'].dt.hour
x['rider_cost']=x.hour.map(dict(zip(rider.hour,rider.rider_cost_per_order))).fillna(0)
x['net_revenue']=cost['gross_margin_on_goods']*(x.gmv-x.refund_gmv-x.discount)+x.delivery_fee
x['packaging_cost']=cost['packaging_cost_per_order']
x['variable_cm']=x.net_revenue-x.rider_cost-x.packaging_cost
night_x=x[x.hour_band.eq('Night')]
fixed_cost=0.0
if len(night_x):
    eligible=stores[stores.night_enabled.astype(bool)&stores.city.isin(cities)]
    # Build a calendar spine for every selected launch week, not just dates with orders.
    launch_start=pd.Timestamp('2026-09-28', tz='Asia/Kolkata')
    all_dates=pd.date_range(df.created_at_ist.min().normalize(),df.created_at_ist.max().normalize(),freq='D')
    if period=='Since launch': all_dates=all_dates[all_dates>=launch_start]
    selected_dates=[]
    for date in all_dates:
        if date<launch_start: week_label='Pre-launch'
        else: week_label=f'W{((date-launch_start).days//7)+1}'
        if week_label in weeks and (period=='All 16 weeks' or date>=launch_start): selected_dates.append(date.date())
    fixed_cost=len(eligible)*len(selected_dates)*cost['night_store_cost_per_store_per_night_inr']
    if group!='All users':
        # Segment-level shared fixed cost allocation uses group share of night orders;
        # total operating CM still charges the full fixed-cost spine once.
        all_night=df[df.city.isin(cities)&df.hour_band.eq('Night')&df.week_label.isin(weeks)]
        if period=='Since launch': all_night=all_night[all_night.since_launch.astype(bool)]
        all_night=all_night.merge(assignment[['customer_id','experiment_group']],on='customer_id',how='left')
        all_night=all_night[all_night.experiment_group.eq('free_delivery' if group=='Free delivery' else 'control')]
        fixed_cost*=len(night_x)/max(1,len(all_night))
cm_total=x.variable_cm.sum()-fixed_cost
cm_order=cm_total/len(x) if len(x) else np.nan
repeat_base=night_x.groupby('customer_id').size()
repeat_rate=(repeat_base.ge(2).mean()*100) if len(repeat_base) else np.nan
on_time=x.on_time.mean()*100 if len(x) else np.nan

k=st.columns(6)
k[0].metric('Delivered orders',f'{len(x):,}')
k[1].metric('GMV',f'₹{x.gmv.sum():,.0f}')
k[2].metric('AOV',f'₹{x.gmv.mean():,.2f}' if len(x) else '—')
k[3].metric('CM / order',f'₹{cm_order:,.2f}' if len(x) else '—')
k[4].metric('Night repeat rate',f'{repeat_rate:.1f}%' if len(repeat_base) else '—')
k[5].metric('On-time',f'{on_time:.1f}%' if len(x) else '—')

st.subheader('Operating performance')
left,right=st.columns(2)
with left:
    st.write('Orders by week and hour band')
    st.line_chart(x.groupby(['week_label','hour_band']).size().unstack(fill_value=0))
with right:
    st.write('Contribution margin per order by city and hour band')
    city_band=x.groupby(['city','hour_band']).agg(orders=('order_id','count'),variable_cm=('variable_cm','sum')).reset_index()
    city_band['fixed_store_cost']=np.where(city_band.hour_band.eq('Night'),fixed_cost/max(1,len(city_band[city_band.hour_band.eq('Night')])),0)
    city_band['CM/order']=(city_band.variable_cm-city_band.fixed_store_cost)/city_band.orders
    st.dataframe(city_band[['city','hour_band','orders','CM/order']],use_container_width=True)

st.subheader('Financial waterfall')
water=x.groupby('hour_band').agg(orders=('order_id','count'),GMV=('gmv','sum'),refunds=('refund_gmv','sum'),discounts=('discount','sum'),net_revenue=('net_revenue','sum'),rider_cost=('rider_cost','sum'),packaging_cost=('packaging_cost','sum'),variable_CM=('variable_cm','sum')).reset_index()
water['night_store_cost']=np.where(water.hour_band.eq('Night'),fixed_cost,0)
water['contribution_margin']=water.variable_CM-water.night_store_cost
water['CM_per_order']=water.contribution_margin/water.orders
st.dataframe(water.drop(columns=['variable_CM']).round(2),use_container_width=True)
st.caption('Net Revenue = goods gross margin × (GMV − refunds − discounts) + delivery fees. Night store cost is the eligible store × selected night-date spine; customer-group filter allocates fixed cost proportionally to night orders for comparison.')

st.subheader('Drill-down: cleaned order records')
cols=[c for c in ['order_id','customer_id','city','created_at_ist','hour_band','week_since_launch','gmv','refund_gmv','discount','delivery_fee','net_gmv','on_time','experiment_group'] if c in x.columns]
if 'experiment_group' not in x.columns: x=x.merge(assignment[['customer_id','experiment_group']],on='customer_id',how='left')
st.dataframe(x[cols].sort_values('created_at_ist',ascending=False).head(500),use_container_width=True)
st.download_button('Download filtered rows CSV',x[cols].to_csv(index=False).encode(),file_name='zippto_filtered_orders.csv',mime='text/csv')

st.subheader('Experiment ITT — all assigned users, including zero-order users')
itt=pd.read_csv(ROOT/'reports'/'experiment_itt.csv')
balance=pd.read_csv(ROOT/'reports'/'experiment_balance.csv')
weekly=pd.read_csv(ROOT/'reports'/'weekly_night_orders_by_group.csv')
a,b,c=st.tabs(['ITT effects','Randomization checks','Novelty by week'])
with a: st.dataframe(itt,use_container_width=True)
with b: st.write('SRM: χ² = 0.915, p = 0.339'); st.dataframe(balance,use_container_width=True)
with c:
    weekly=weekly.rename(columns={'mean':'orders_per_assigned_user'})
    st.line_chart(weekly.pivot(index='week_since_launch',columns='experiment_group',values='orders_per_assigned_user'))
    st.dataframe(weekly,use_container_width=True)

st.subheader('Bonus analyses')
halo=pd.read_csv(ROOT/'reports'/'daytime_halo.csv'); forecast=pd.read_csv(ROOT/'reports'/'night_order_forecast_4w.csv')
st.write('Daytime halo / cannibalization ITT'); st.dataframe(halo,use_container_width=True)
st.write('Four-week forecast with 95% prediction intervals'); st.dataframe(forecast,use_container_width=True)

st.subheader('Ask the Data — verified answers')
faq={
 'How many cleaned delivered orders?':'316,981 cleaned delivered orders across all 16 weeks.',
 'Are night orders profitable?':'No. Fully loaded night contribution is -₹24.38/order; daytime is +₹94.86/order.',
 'Which city loses the most per night order?':'Hyderabad at -₹54.69/night order.',
 'Does free delivery increase night frequency?':'Yes: 0.746706 vs 0.650129 night orders per assigned user, +14.8551% lift. The frequency ITT 95% CI is +0.0670 to +0.1262 orders/user; p=1.66e-10.',
 'Does free delivery improve night contribution?':'No. Contribution per assigned user falls by ₹12.72 (95% CI -₹14.34 to -₹11.11; p=8.28e-54).',
 'Is there a daytime halo?':'No statistically significant daytime lift: +0.0326 orders/user, 95% CI -0.0260 to +0.0912; p=0.275.',
 'What is the night repeat rate?':'85.7159% of 8,968 customers with at least one night order placed 2+ night orders.'
}
q=st.selectbox('Choose a question',list(faq)); st.info(faq[q])
st.caption('Guardrail: this interface selects from deterministic, reviewed answers. It does not invent figures or run arbitrary natural-language SQL.')

st.subheader('Executive recommendation')
st.warning('Gate by city and fee structure. Night demand and repeat are strong, but fully loaded night contribution is negative in all cities. Bengaluru is closest to break-even; do not blanket-scale free delivery.')
st.caption('Analysis limitations: observational weekly trend is not causal; possible novelty, outlier, spillover, rider/store capacity, and SUTVA risks remain. Forecast is an 8-week linear baseline with wide prediction intervals.')
