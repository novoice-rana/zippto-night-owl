"""M4 experiment readout + bonus analyses. Run after run.py."""
import os, numpy as np, pandas as pd, duckdb
from scipy import stats
os.chdir(os.path.dirname(os.path.abspath(__file__)))
c = duckdb.connect(); c.execute(open('sql/01_clean.sql').read())
o = c.execute('SELECT * FROM orders').df()
e = c.execute('SELECT * FROM experiment').df()
cu = c.execute('SELECT * FROM customers').df()
u = e.merge(cu, on='customer_id', how='left').set_index('customer_id')
pre, post = o[~o.since_launch], o[o.since_launch]
night = post[post.period=='night']
F, C = 'free_delivery', 'control'
isF = u.experiment_group == F
def per_user(df, col=None):
    g = df.groupby('customer_id')
    return (g.size() if col is None else g[col].sum()).reindex(u.index, fill_value=0).astype(float)
def compare(x, name):
    a, b = x[isF], x[~isF]
    d = a.mean()-b.mean(); se = np.sqrt(a.var()/len(a)+b.var()/len(b))
    p = stats.ttest_ind(a, b, equal_var=False).pvalue
    r = a.mean()/b.mean() if b.mean() else np.nan
    se_r = abs(r)*np.sqrt(a.var()/len(a)/a.mean()**2 + b.var()/len(b)/b.mean()**2)
    return dict(metric=name, free=a.mean(), control=b.mean(), diff=d, lo=d-1.96*se, hi=d+1.96*se,
                lift_pct=100*(r-1), lift_lo=100*(r-1.96*se_r-1), lift_hi=100*(r+1.96*se_r-1), p=p)

print('== Randomisation')
n = isF.sum(), (~isF).sum()
print('split', n, 'SRM p', stats.chisquare(n).pvalue)
ct = pd.crosstab(u.city, u.experiment_group); print(ct, '\ncity p', stats.chi2_contingency(ct)[1])
u['tenure'] = (pd.Timestamp('2026-09-28')-pd.to_datetime(u.signup_date)).dt.days
bal = [compare(u.tenure.astype(float),'days since signup'), compare(per_user(pre),'pre-launch orders'),
       compare((per_user(pre)>0).astype(float),'ordered pre-launch'), compare(per_user(pre,'gmv'),'pre-launch GMV')]
bal = pd.DataFrame(bal)[['metric','free','control','lift_pct','p']]; print(bal.to_string(index=False))

print('== Effects per assigned user, 8 weeks')
post = post.assign(cm_var=post.cm+post.store_cost, net_cm=post.cm+post.store_cost-0.22*post.refund)
night = post[post.period=='night']; day = post[post.period=='day']
M = {'night conversion':(per_user(night)>0).astype(float), 'night orders':per_user(night), 'day orders':per_user(day),
     'all orders':per_user(post), 'night GMV':per_user(night,'gmv'), 'all GMV':per_user(post,'gmv'),
     'night CM before store cost':per_user(night,'cm_var'), 'night CM after store cost':per_user(night,'cm'),
     'all CM before store cost':per_user(post,'cm_var'), 'all CM after store cost':per_user(post,'cm')}
eff = pd.DataFrame([compare(v,k) for k,v in M.items()]); print(eff.round(4).to_string(index=False))
# ratio metrics (per order), delta method clustered by customer
for name,df,col in [('night AOV',night,'gmv'),('all AOV',post,'gmv'),('night CM/order',night,'cm'),('night CM/order before store',night,'cm_var')]:
    res=[]
    for g in (isF,~isF):
        y=per_user(df,col)[g]; x=per_user(df)[g]; r=y.sum()/x.sum()
        res.append((r, ((y-r*x).var()/len(x))/x.mean()**2))
    d=res[0][0]-res[1][0]; se=np.sqrt(res[0][1]+res[1][1])
    print(name, 'free %.2f control %.2f diff %.2f CI [%.2f, %.2f] p %.4g'%(res[0][0],res[1][0],d,d-1.96*se,d+1.96*se,2*stats.norm.sf(abs(d/se))))

print('== Adjusted for pre-launch behaviour and tenure (regression)')
X=np.column_stack([np.ones(len(u)), isF.astype(float), per_user(pre), (per_user(pre)>0), u.tenure, per_user(pre,'gmv')]).astype(float)
for k in ['night orders','all orders','night CM before store cost','all CM before store cost']:
    y=M[k].values; b=np.linalg.lstsq(X,y,rcond=None)[0]; r=y-X@b
    inv=np.linalg.inv(X.T@X); V=inv@(X.T*(r**2))@X@inv
    print(k, round(b[1],4), round(b[1]-1.96*V[1,1]**.5,4), round(b[1]+1.96*V[1,1]**.5,4))

print('== Novelty: weekly night orders per user')
post['wk'] = (post.created_ist.dt.normalize()-pd.Timestamp('2026-09-28')).dt.days//7+1
night = post[post.period=='night']
wk = pd.DataFrame([dict(week=w, **compare(per_user(night[night.wk==w]),'n')) for w in range(1,9)])
print(wk[['week','free','control','lift_pct','lift_lo','lift_hi','p']].round(4).to_string(index=False))
early, late = per_user(night[night.wk<=4]), per_user(night[night.wk>4])
print('late minus early effect', compare(late-early,'x'))
wk.to_csv('outputs/experiment_weekly.csv', index=False); eff.to_csv('outputs/experiment_effects.csv', index=False)

print('== City')
for city in sorted(u.city.unique()):
    m = u.city==city
    for k in ['night orders','all CM before store cost']:
        x=M[k]; a=x[m&isF]; b=x[m&~isF]; d=a.mean()-b.mean(); se=np.sqrt(a.var()/len(a)+b.var()/len(b))
        print(city,k,round(d,3),round(d-1.96*se,3),round(d+1.96*se,3))

print('== Bonus: do night users order more by day?')
adopt = per_user(night)>0
pre_day = per_user(pre[pre.period=='day'])/8; post_day = per_user(post[post.period=='day'])/8
for k,m in [('night users',adopt),('others',~adopt)]:
    print(k, m.sum(), 'pre', round(pre_day[m].mean(),4), 'post', round(post_day[m].mean(),4))
ch = post_day-pre_day
d=ch[adopt].mean()-ch[~adopt].mean(); se=np.sqrt(ch[adopt].var()/adopt.sum()+ch[~adopt].var()/(~adopt).sum()); print('DiD per week',d,d-1.96*se,d+1.96*se)
# habit: night users of weeks 1-2 still ordering at night in weeks 7-8
s = set(night[night.wk<=2].customer_id); l=set(night[night.wk>=7].customer_id)
for g in (F,C):
    ids = s & set(u[u.experiment_group==g].index); print('retention',g,len(ids),round(100*len(ids&l)/len(ids),1))

print('== Bonus: 4-week night demand forecast')
daily = night.groupby(night.created_ist.dt.normalize()).size()
def fit(tr, idx):
    t = np.arange(len(tr)); dow = tr.index.dayofweek
    f = tr.groupby(dow).mean()/tr.mean()
    slope, icpt = np.polyfit(t, tr/f.loc[dow].values, 1)
    th = (idx - tr.index[0]).days.values
    return (icpt+slope*th)*f.loc[idx.dayofweek].values
def flat(tr, idx):  # weekday average of last 4 weeks
    m = tr[-28:].groupby(tr[-28:].index.dayofweek).mean(); return m.loc[idx.dayofweek].values
for h in [14]:
    tr,te = daily[:-h], daily[-h:]
    for name,fn in [('trend+weekday',fit),('weekday average',flat)]:
        pr=fn(tr,te.index); print(name,'backtest MAPE %.1f%%'%(100*np.mean(abs(pr-te.values)/te.values)))
idx = pd.date_range(daily.index[-1]+pd.Timedelta(days=1), periods=28)
fc = pd.DataFrame({'date':idx.date, 'forecast':flat(daily,idx).round()})
resid = daily.values - daily.groupby(daily.index.dayofweek).transform('mean').values
fc['low']=(fc.forecast-1.96*resid.std()).round(); fc['high']=(fc.forecast+1.96*resid.std()).round()
fc.to_csv('outputs/night_forecast.csv', index=False)
print(daily.groupby(daily.index.dayofweek).mean().round(1).to_dict()); print(fc.head(7)); print('weekly total', fc.forecast[:7].sum(), 'trend fit', fit(daily,idx)[[0,-1]])

print('== Scenarios (8 weeks, night CM in rupees)')
nt = o[o.since_launch & (o.period=='night')].copy(); nt['var']=nt.cm+nt.store_cost
rows=[]
ctl = nt[nt.experiment_group==C]; users=u.city.value_counts(); cusers=u[u.experiment_group==C].city.value_counts()
m_ctl = ctl['var'].sum()/len(ctl)
for city in sorted(u.city.unique()):
    orders_all = nt[nt.city==city]; uc = ctl.customer_id.map(u.city).eq(city).sum()/cusers[city]*users[city]
    rows.append(dict(city=city, today=orders_all.cm.sum(), fee_all=uc*m_ctl-4*56*2300, orders_fee=uc,
        per_store_night=uc/224, close2_nolost=uc*m_ctl-2*56*2300, close2_halflost=uc*.75*m_ctl-2*56*2300, stop=0))
t=pd.DataFrame(rows).set_index('city'); t.loc['Total']=t.sum(); print(t.round(1).to_string()); print('control unit margin',m_ctl, 'breakeven orders/store-night',2300/m_ctl)
t.round(1).to_csv('outputs/scenarios.csv')
