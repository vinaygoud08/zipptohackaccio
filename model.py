import pandas as pd
import json
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).parent / 'data'
FILES = ['orders.csv','customers.csv','stores.csv','riders.csv','experiment_assignment.csv','cost_rider_by_hour.csv','cost_sheet.json']
LAUNCH = pd.Timestamp('2026-09-28')

def load(files):
    def read(name):
        key = name+'.csv'
        if key not in files:
            return pd.read_csv(BytesIO(files[key+'.gz']), compression='gzip')
        return pd.read_csv(BytesIO(files[key]))
    cost = json.loads(files['cost_sheet.json'])
    stores = read('stores')
    people = read('customers').merge(read('experiment_assignment'),on='customer_id',validate='1:1',how='outer')
    riders = read('riders')
    raw = read('orders')
    utc = raw.created_at.str.contains(r'(?:Z|[+]00:00)$')
    unique = raw.drop_duplicates('order_id')
    live = unique.loc[~unique.is_test]
    refunds = live.loc[live.status.eq('REFUNDED')].copy()
    refunds.index = refunds.order_id.str.removesuffix('-R')
    d = live.loc[live.status.eq('DELIVERED')].copy()
    d['refund'] = -d.order_id.map(refunds.groupby(level=0).gmv.sum()).fillna(0)
    t = d.created_at
    z = utc.loc[d.index]
    local = pd.to_datetime(t[~z],format='mixed')
    converted = pd.to_datetime(t[z],utc=True,format='mixed').dt.tz_convert('Asia/Kolkata').dt.tz_localize(None)
    d['ist'] = pd.concat([local,converted])
    d['date'] = d.ist.dt.normalize()
    d['hour'] = d.ist.dt.hour
    d['period'] = d.hour.lt(4).map({True:'Night',False:'Day'})
    d['city'] = d.store_id.map(stores.set_index('store_id').city)
    d['group'] = d.customer_id.map(people.set_index('customer_id').experiment_group)
    d['rider_cost'] = d.hour.map(read('cost_rider_by_hour').set_index('hour').rider_cost_per_order)
    if d[['city','group','rider_cost','ist']].isna().any().any():
        raise ValueError('Check store IDs, experiment assignments, timestamps and hourly costs.')
    d['net'] = d.gmv-d.refund
    d['on_time'] = 100*d.delivered_minutes.le(d.promised_minutes)
    d['revenue'] = cost['gross_margin_on_goods']*(d.gmv-d.discount)+d.delivery_fee
    d['pack'] = cost['packaging_cost_per_order']
    d['variable_cm'] = d.revenue-d.pack-d.rider_cost
    audit = dict(raw=len(raw),utc=int(utc.sum()),duplicates=len(raw)-len(unique),tests=len(unique)-len(live),
                 refunds=len(refunds),other=len(live)-len(d)-len(refunds),delivered=len(d),
                 unknown_riders=int((~d.rider_id.isin(riders.rider_id)).sum()))
    return d.reset_index(drop=True), stores, people, cost, audit

def economics(d,stores,start,end,cost,key):
    days = max(0,(end-max(start,LAUNCH)).days+1)
    fixed = cost['night_store_cost_per_store_per_night_inr']
    enabled = stores[stores.night_enabled]
    if key=='period':
        charges = pd.Series({'Night':len(enabled)*days*fixed,'Day':0})
    else:
        charges = enabled.groupby(key).size()*days*fixed
    a = d.groupby(key).agg(orders=('order_id','size'),net=('net','sum'),gmv=('gmv','sum'),
        refund=('refund','sum'),on_time=('on_time','mean'),revenue=('revenue','sum'),
        rider=('rider_cost','sum'),pack=('pack','sum'),variable=('variable_cm','sum'))
    a = a.reindex(a.index.union(charges.index))
    cols = a.columns.drop('on_time')
    a[cols] = a[cols].fillna(0)
    a['fixed'] = charges.reindex(a.index,fill_value=0)
    a['margin'] = a.variable-a.fixed
    a['CM/order'] = a.margin/a.orders.replace(0,float('nan'))
    a['AOV'] = a.gmv/a.orders.replace(0,float('nan'))
    a['refund %'] = 100*a.refund/a.gmv.replace(0,float('nan'))
    return a.rename_axis(key).reset_index()

def experiment(n,people):
    users = people.dropna(subset=['experiment_group']).copy()
    users['orders'] = users.customer_id.map(n.customer_id.value_counts()).fillna(0)
    a = users.groupby('experiment_group').orders.agg(['size','sum','mean','sem']).rename(
        columns={'size':'Assigned','sum':'Orders','mean':'Orders/user'})
    rates = a['Orders/user'].to_dict()
    lift = 100*(rates.get('free_delivery',float('nan'))/rates['control']-1) if rates.get('control') else float('nan')
    return a.reset_index(),lift
