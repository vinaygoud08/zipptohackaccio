from model import *
files={p.name:p.read_bytes() for p in ROOT.iterdir() if p.suffix in ['.gz','.csv','.json']}
d,s,u,c,a=load(files)
print(a,d.date.min(),d.date.max())
p=d[d.date>=LAUNCH]
n=p[p.period=='Night']
print(economics(p,s,LAUNCH,d.date.max(),c,'period').to_string(),experiment(n,u))
print(n.groupby('city').size(),len(n)/len(p),n.customer_id.value_counts().ge(2).mean())
