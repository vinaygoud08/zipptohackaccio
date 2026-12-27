import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
import hashlib
from model import ROOT,FILES,LAUNCH,load,economics,experiment

st.set_page_config(page_title="Zippto · Night Owl",page_icon="🌙",layout="wide")
st.markdown("""<style>
.block-container{padding-top:2.8rem;max-width:1550px}
[data-testid=stMetric], [data-testid=stPlotlyChart] {background:white;border:1px solid #dae3ee;border-radius:14px;padding:14px}
[data-testid=stMetricValue]{font-size:clamp(19px,2vw,32px);font-weight:650}
h1{letter-spacing:-1.4px} [data-testid=stSidebar]{border-right:1px solid #dae3ee}
</style>""",unsafe_allow_html=True)
pages=['Overview','City performance','Day vs night','Unit economics','Store operations','Customer repeat','Delivery experiment','Quality & refunds','Answer table','Data & export']
with st.sidebar:
    st.markdown("### 🌙  Zippto  /  Night Owl")
    page=st.radio('Report pages',pages,label_visibility='collapsed')
    with st.expander('Connect data'):
        mode=st.radio('Source',['Repository','Upload files'])
        st.caption('Use all seven source files. Orders may be compressed as orders.csv.gz.')
        if mode=='Upload files':
            uploads=st.file_uploader('CSV, JSON or GZ',accept_multiple_files=True,type=['csv','gz','json'])
        st.code('\n'.join(FILES))
        refresh=st.button('Reload data')
@st.cache_resource(max_entries=2)
def connect(signature,_files):
    return load(_files)
if refresh:
    connect.clear()
if mode=='Repository':
    files={p.name:p.read_bytes() for p in ROOT.iterdir() if p.name in FILES+['orders.csv.gz']}
else:
    files={p.name:p.getvalue() for p in uploads}
missing=set(FILES)-files.keys()
if 'orders.csv.gz' in files:
    missing.discard('orders.csv')
if missing:
    st.info('Waiting for '+', '.join(sorted(missing)))
    st.stop()
sig=hashlib.sha256(b''.join(hashlib.sha256(files[k]).digest() for k in sorted(files))).hexdigest()
try:
    all_d,all_s,people,cost,audit=connect(sig,files)
    if all_d.empty:
        raise ValueError('No delivered orders in source.')
except Exception as ex:
    st.error(f'Check the source schema and values. {ex}')
    st.stop()
lo,hi=all_d.date.min(),all_d.date.max()
fixed=page=='Answer table'
with st.sidebar:
    st.divider()
    st.markdown('**Slicers**')
    if st.button('Reset slicers'):
        for k in ['cities','shops','window','dates']:
            st.session_state.pop(k,None)
    if st.session_state.get('snapshot')!=sig:
        for k in ['cities','shops','window','dates']:
            st.session_state.pop(k,None)
        st.session_state.snapshot=sig
    cities=st.multiselect('City',sorted(all_s.city.unique()),key='cities',placeholder='All cities',disabled=fixed)
    s=all_s if not cities or fixed else all_s[all_s.city.isin(cities)]
    shops=st.multiselect('Store',sorted(s.store_id),key='shops',placeholder='All stores',disabled=fixed)
    if shops and not fixed:
        s=s[s.store_id.isin(shops)]
    window=st.selectbox('Reporting window',['Since launch','All dates','Custom'],key='window',disabled=fixed)
    start,end=(max(lo,LAUNCH),hi) if window=='Since launch' or fixed else (lo,hi)
    if window=='Custom' and not fixed:
        dates=st.date_input('Date range',(lo.date(),hi.date()),lo.date(),hi.date(),key='dates')
        if len(dates)!=2:
            st.stop()
        start,end=map(pd.Timestamp,dates)
    st.caption(f'{mode} · {sig[:8]}  \nLaunch · 28 Sep 2026 IST')
st.caption(f'ZIPPTO    /    NIGHT OWL                                     •    REPORT {pages.index(page)+1:02d} OF {len(pages)}')
st.title(page)
if fixed:
    st.caption('Official scope · All cities and stores · Q1, Q10 and Q11 use the full source. Other questions use the launch period.')
else:
    st.caption(f'{start:%d %b %Y} – {end:%d %b %Y}   •   {len(s)} stores   •   IST   •   Night 00:00–03:59')
d=all_d[all_d.date.between(start,end)&all_d.store_id.isin(s.store_id)]
if d.empty and page!='Data & export':
    st.warning('No deliveries in this selection. Try All dates or reset the slicers.')
    st.stop()
n=d[(d.period=='Night')&(d.date>=LAUNCH)]
a=economics(d,s,start,end,cost,'period')
night=a.set_index('period').loc['Night']
freq=n.customer_id.value_counts()
repeat=100*freq.ge(2).mean()
palette=['#087f78','#5345ad','#d88731','#398bcc','#cf5268']
colors={'Night':palette[1],'Day':palette[0]}
def fmt(v,unit=''):
    if pd.isna(v): return '—'
    if unit=='₹': return f'₹{v:,.2f}'
    if unit=='%': return f'{v:.2f}%'
    return f'{v:,.0f}'
def cards(*items):
    for col,(label,value) in zip(st.columns(len(items)),items):
        col.metric(label,value)
def draw(col,fig,title):
    fig.update_layout(title=dict(text=title,font_size=16),height=345,margin=dict(l=8,r=15,t=55,b=12),
        paper_bgcolor='white',plot_bgcolor='white',font_color='#213852',legend=dict(orientation='h',title_text=''),
        colorway=palette, separators='.,')
    fig.update_yaxes(gridcolor='#edf1f6',zerolinecolor='#acbbcc')
    col.plotly_chart(fig,use_container_width=True,theme=None,config={'displaylogo':False})
def bar(col,data,x,y,title,color=None):
    fig=px.bar(data,x=x,y=y,color=color,barmode='group',color_discrete_map=colors,
        color_discrete_sequence=palette,text_auto='.3s')
    fig.update_traces(textposition='outside',cliponaxis=False)
    draw(col,fig,title)
def table(data):
    st.dataframe(data.round(3),hide_index=True,use_container_width=True)
def download(data,name):
    st.download_button('Download '+name,data.to_csv(index=False).encode('utf-8-sig'),name,'text/csv')
def summary():
    return d.groupby(['city','period'],as_index=False).agg(Orders=('order_id','size'),Net=('net','sum'),AOV=('gmv','mean'),OnTime=('on_time','mean'))
def trend(col,data,metric,title):
    x=data.groupby(['date','period'],as_index=False)[metric].agg('size' if metric=='order_id' else 'sum')
    if metric=='order_id': x=x.rename(columns={'size':'Orders'})
    draw(col,px.line(x,x='date',y='Orders' if metric=='order_id' else metric,color='period',color_discrete_map=colors),title)
if page=='Overview':
    cards(('Delivered orders',fmt(len(d))),('Net GMV',fmt(d.net.sum(),'₹')),('Night share',fmt(100*len(n)/len(d),'%')),('Night CM / order',fmt(night['CM/order'],'₹')))
    st.info(f"Night contribution totals {fmt(night.margin,'₹')} after {fmt(night.fixed,'₹')} in store costs. {fmt(repeat,'%')} of night buyers ordered at least twice since launch within this selection.")
    l,r=st.columns([1.55,1])
    trend(l,d,'order_id','Daily deliveries')
    draw(r,px.pie(a[a.orders>0],names='period',values='orders',color='period',color_discrete_map=colors,hole=.66),'Delivery mix')
    l,r=st.columns(2)
    bar(l,summary(),'city','Net','Net GMV by city · ₹','period')
    bar(r,a,'period','CM/order','Contribution per order · ₹','period')
elif page=='City performance':
    rank=d.groupby('city',as_index=False).agg(Net=('net','sum'),Orders=('order_id','size'),Buyers=('customer_id','nunique'),AOV=('gmv','mean')).sort_values('Net',ascending=False)
    rank.insert(0,'Rank',range(1,len(rank)+1))
    l,r=st.columns(2)
    bar(l,rank,'city','Net','Net GMV ranking · ₹')
    bar(r,economics(n,s,start,end,cost,'city'),'city','CM/order','Night contribution per order · ₹')
    table(rank)
    download(rank,'city_rank.csv')
elif page=='Day vs night':
    l,r=st.columns(2)
    bar(l,a,'period','AOV','Average basket · ₹','period')
    bar(r,a,'period','on_time','Within promise · %','period')
    heat=d.groupby([d.ist.dt.dayofweek,'hour']).size().unstack().reindex(index=range(7),columns=range(24)).fillna(0)
    heat.index=['Mon','Tue','Wed','Thu','Fri','Sat','Sun']
    draw(st,px.imshow(heat,color_continuous_scale='Teal',aspect='auto',labels={'color':'Orders'}),'Delivered orders by weekday and hour · IST')
    table(a[['period','orders','AOV','on_time','refund %','CM/order']])
elif page=='Unit economics':
    cards(('Night revenue',fmt(night.revenue,'₹')),('Night fixed cost',fmt(night.fixed,'₹')),('Night contribution',fmt(night.margin,'₹')))
    l,r=st.columns(2)
    draw(l,go.Figure(go.Waterfall(x=['Revenue','Riders','Packaging','Stores','CM'],y=[night.revenue,-night.rider,-night.pack,-night.fixed,0],measure=['relative']*4+['total'])),'Night margin bridge · ₹')
    bar(r,a,'period','CM/order','Margin per delivery · ₹','period')
    table(a)
    st.caption('Revenue uses the cost sheet margin × (GMV − discount) + fee. Refunds reduce net GMV. Fixed costs include all enabled store-nights from launch.')
    change=st.slider('Simulate a reduction in night store costs (%)',0,100,20)
    st.write('Projected night contribution at unchanged demand and rider costs',fmt(night.margin+night.fixed*change/100,'₹'))
    download(a,'economics.csv')
elif page=='Store operations':
    x=economics(n,s,start,end,cost,'store_id').merge(s,on='store_id')
    x['idle nights']=(end-max(start,LAUNCH)).days+1-n.groupby('store_id').date.nunique().reindex(x.store_id,fill_value=0).to_numpy()
    x['idle nights']=x['idle nights'].clip(lower=0).where(x.night_enabled,0)
    cards(('Enabled stores',fmt(s.night_enabled.sum())),('Idle store-nights',fmt(x['idle nights'].sum())),('Loss-making stores',fmt((x.margin<0).sum())))
    if len(x):
        bar(st,x.sort_values('margin'),'store_id','margin','Night contribution by store · ₹','city')
        table(x[['store_id','city','orders','idle nights','fixed','margin','CM/order']])
        download(x,'store_nights.csv')
    else: st.info('No enabled stores or night orders in this selection.')
elif page=='Customer repeat':
    st.caption('Night orders since launch within the selected dates and stores. Repeat means two or more deliveries.')
    cards(('Night buyers',fmt(len(freq))),('Repeat buyers',fmt(freq.ge(2).sum())),('Repeat rate',fmt(repeat,'%')))
    if len(n):
        l,r=st.columns(2)
        counts=freq.clip(upper=8).value_counts().sort_index().rename_axis('Orders').reset_index(name='Buyers')
        bar(l,counts,'Orders','Buyers','Orders per buyer · 8 includes 8+')
        city=n.groupby(['city','customer_id']).size().ge(2).groupby(level=0).mean().mul(100).reset_index(name='Repeat %')
        bar(r,city,'city','Repeat %','Repeat within each city · %')
        table(city)
elif page=='Delivery experiment':
    st.caption('Launch onward. City filters use customer home city. Store filters restrict counted deliveries. Every assigned user in the selected cities stays in the denominator, including non-buyers.')
    cohort=people if not cities else people[people.city.isin(cities)]
    exp,lift=experiment(n,cohort)
    cards(('Assigned users',fmt(exp.Assigned.sum())),('Night orders',fmt(exp.Orders.sum())),('Free delivery lift',fmt(lift,'%')))
    l,r=st.columns(2)
    draw(l,px.bar(exp,x='experiment_group',y='Orders/user',error_y=1.96*exp['sem'],color='experiment_group',color_discrete_sequence=palette),'Orders per assigned user · 95% normal intervals')
    bar(r,exp,'experiment_group','Orders','Night orders by group')
    table(exp)
    st.caption('Lift compares free delivery with control. Repeat purchases during the offer cannot establish whether the habit persists after it ends.')
elif page=='Quality & refunds':
    cards(('On time',fmt(d.on_time.mean(),'%')),('Refunded GMV',fmt(d.refund.sum(),'₹')),('Refund rate',fmt(100*d.refund.sum()/d.gmv.sum() if d.gmv.sum() else None,'%')))
    l,r=st.columns(2)
    bar(l,a,'period','refund %','Refunds as share of GMV','period')
    bar(r,summary(),'city','OnTime','On-time deliveries · %','period')
    trend(st,d,'refund','Refund value by original order date · ₹')
    table(d.groupby('rider_id',as_index=False).agg(Orders=('order_id','size'),Minutes=('delivered_minutes','mean'),OnTime=('on_time','mean')).sort_values('Orders',ascending=False))
elif fixed:
    rows=[]
    def answer(q,label,value,query):
        rows.append(dict(Q=q,Metric=label,Answer=value,Python=query))
    answer(1,'Delivered orders',fmt(len(all_d)),'len(all_d)')
    for i,(city,v) in enumerate(d.groupby('city').net.sum().sort_values(ascending=False).items(),1):
        answer(2,f'{i}. {city}',fmt(v,'₹'),"d.groupby('city').net.sum().sort_values(ascending=False)")
    answer(3,'Night share',fmt(100*len(n)/len(d),'%'),'100*len(n)/len(d)')
    for q,key,unit in [(4,'AOV','₹'),(5,'on_time','%'),(6,'CM/order','₹'),(9,'refund %','%')]:
        for _,row in a.iterrows():
            answer(q,row.period+' · '+key,fmt(row[key],unit),f"a.set_index('period').loc['{row.period}','{key}']")
    worst=economics(n,s,start,end,cost,'city').dropna(subset=['CM/order']).nsmallest(1,'CM/order')
    answer(7,'Lowest night CM/order',worst.iloc[0].city+' '+fmt(worst.iloc[0]['CM/order'],'₹') if len(worst) else '—',"economics(n,s,start,end,cost,'city').dropna(subset=['CM/order']).nsmallest(1,'CM/order')")
    answer(8,'Night repeat',fmt(repeat,'%'),'100*n.customer_id.value_counts().ge(2).mean()')
    answer(10,'Duplicates',fmt(audit['duplicates']),"audit['duplicates']")
    answer(11,'UTC rows',fmt(audit['utc']),"audit['utc']")
    exp,lift=experiment(n,people)
    for _,row in exp.iterrows():
        answer(12,row.experiment_group+' · orders/user',f"{row['Orders/user']:.6f}","experiment(n,people)[0]")
    answer(12,'Lift',fmt(lift,'%'),'experiment(n,people)[1]')
    results=pd.DataFrame(rows).sort_values('Q',kind='stable')
    st.dataframe(results,hide_index=True,use_container_width=True,height=735)
    download(results,'answers.csv')
    with st.expander('Calculation source'):
        st.code("all_d,s,people,cost,audit=load(files)\nstart,end=LAUNCH,all_d.date.max()\nd=all_d[all_d.date>=start]\nn=d[d.period=='Night']\na=economics(d,s,start,end,cost,'period')")
        st.code((ROOT.parent/'model.py').read_text())
else:
    st.caption('Source audit uses every raw row. The preview and CSV use your slicers. Choose All dates to export the full cleaned dataset.')
    cards(('Raw rows',fmt(audit['raw'])),('Duplicates',fmt(audit['duplicates'])),('UTC rows',fmt(audit['utc'])),('Delivered',fmt(audit['delivered'])))
    bar(st,pd.DataFrame({'Reason':['Duplicate ID','Test','Refund linked separately','Other status'],'Rows':[audit[k] for k in ['duplicates','tests','refunds','other']]}),'Reason','Rows','Rows excluded from the delivery count')
    st.write('Unknown rider IDs on deliveries',audit['unknown_riders'])
    st.caption('Naive timestamps are IST. UTC rows are converted before bucketing. Store city is authoritative. Refund IDs lose the -R suffix before matching. Variable CM excludes fixed store costs.')
    period=st.multiselect('Delivery period',['Day','Night'])
    promo=st.multiselect('Promo code',sorted(d.promo_code.dropna().unique()))
    if period: d=d[d.period.isin(period)]
    if promo: d=d[d.promo_code.isin(promo)]
    st.write(f'{len(d):,} matching deliveries · preview of first 500')
    table(d.head(500))
    if st.checkbox('Prepare cleaned CSV'):
        download(d,'cleaned_orders.csv')
