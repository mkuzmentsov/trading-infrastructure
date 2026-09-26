import pandas as pd,numpy as np,glob,pyarrow.parquet as pq
TP='/Users/maxkuzmentsov/development/projects/my/hummingbot/hummingbot-infra/every-tick-single/data/pq-pm/5m/'
r=pd.read_parquet('joined2.parquet'); r=r[r.ts.notna()&(r.coin=='btc')]
OFF=[-10,-5,-2,-1,-0.5,-0.2,0,0.2,0.5,1,2,5,10]
days=['20260913','20260914','20260915','20260916','20260917']
sf=[x for d in days for x in sorted(glob.glob(TP+f'snap/btc-{d}-*.parquet'))]
s=pd.concat([pq.read_table(x,columns=['t','ws','role','spot','ub','ua','db','da']).to_pandas() for x in sf])
s=s[(s.role=='cur')&(s.spot>0)].drop(columns='role'); s['t']=s.t.astype(float); s=s.sort_values('t'); s['um']=(s.ub+s.ua)/2
t0,t1=s.t.min()+20,s.t.max()-20
r=r[(r.ts>t0)&(r.ts<t1)]
# population baseline: all tape taker BUYs on btc these days (sample 60k)
tr=pd.concat([pd.read_parquet(x) for d in days for x in glob.glob(TP+f'trade/btc-{d}-*.parquet')])
tr=tr[(tr.side=='BUY')&(tr.ts>t0)&(tr.ts<t1)].sample(60000,random_state=1)
tr['oi']=np.where(tr.tok=='U',0,1); tr['g']='POP'; tr['w']='all'; 
def paths(q):
    q=q[['ts','ws','oi','g','w','px']].copy().reset_index(drop=True); q['k']=np.arange(len(q))
    sg=np.where(q.oi==0,1,-1)
    res={}
    for o in OFF:
        z=q[['k','ts','ws']].copy(); z['tq']=(z.ts+o).astype(float); z=z.sort_values('tq')
        m=pd.merge_asof(z,s[['t','ws','spot','um']],left_on='tq',right_on='t',by='ws',direction='backward',tolerance=1.0).set_index('k').sort_index()
        res[o]=m
    base=res[0]
    out=pd.DataFrame({'g':q.g,'w':q.w})
    for o in OFF:
        out[f'b{o}']=sg*(res[o].spot/base.spot-1)*1e4
        out[f'p{o}']=np.where(q.oi==0,res[o].um-base.um,-(res[o].um-base.um))  # token-mid change (down token = -(up mid))
    return out
A=paths(r); P=paths(tr)
X=pd.concat([A,P])
pd.set_option('display.width',300); pd.set_option('display.max_columns',40)
print('Binance signed move (bps) vs match time')
print(X.groupby(['g']).agg({f'b{o}':'mean' for o in OFF}).round(2))
print('PM token mid change (c) vs match time')
print((100*X.groupby(['g']).agg({f'p{o}':'mean' for o in OFF})).round(2))
print(X.groupby(['g','w']).agg({**{f'b{o}':'mean' for o in [-2,-0.5,0.5,2]}}).round(2))
