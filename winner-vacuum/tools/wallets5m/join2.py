import pandas as pd,numpy as np,glob,pyarrow.parquet as pq
TP='/Users/maxkuzmentsov/development/projects/my/hummingbot/hummingbot-infra/every-tick-single/data/pq-pm/5m/'
f=pd.read_parquet('fills.parquet'); f=f[(f.side=='BUY')]
f=f[(f.t>=1789200000)&(f.t<1789948800)].copy(); f['fid']=np.arange(len(f))
out=[]
for coin,fc in f.groupby('coin'):
    tf=sorted(glob.glob(TP+f'trade/{coin}-*.parquet')); sf=sorted(glob.glob(TP+f'snap/{coin}-*.parquet'))
    if not sf: continue
    tr=pd.concat([pd.read_parquet(x) for x in tf]); tr=tr[tr.side=='BUY']
    fc=fc.copy(); fc['tok']=np.where(fc.oi==0,'U','D')
    # recover size from usd/px not available -> match on px & ws & tok & time window; activity sz lost -> use px only
    m=fc.merge(tr[['ws','tok','px','ts']],on=['ws','tok'],suffixes=('','_tp'))
    m=m[((m.px-m.px_tp).abs()<0.0006)&(m.ts-m.t>-5)&(m.ts-m.t<-0.5)]
    m['d']=(m.ts-(m.t-2.7)).abs(); m=m.sort_values('d').drop_duplicates('fid')
    fc=fc.merge(m[['fid','ts']],on='fid',how='left')
    fc['tm']=fc.ts.fillna(fc.t-2.7)
    s=pd.concat([pq.read_table(x,columns=['t','ws','role','spot','ub','ua','db','da']).to_pandas() for x in sf])
    s=s[(s.role=='cur')&(s.spot>0)].drop(columns='role'); s['t']=s.t.astype(float); s=s.sort_values('t')
    s['um']=(s.ub+s.ua)/2; s['dm']=(s.db+s.da)/2
    res=fc.copy()
    for lab,off in [('pre5',-5.2),('pre',-0.2),('p2',2),('p5',5),('p30',30),('p60',60)]:
        q=fc[['fid','tm','ws']].copy(); q['tq']=(q.tm+off).astype(float); q=q.sort_values('tq')
        mm=pd.merge_asof(q,s.rename(columns={'t':'tsn'}),left_on='tq',right_on='tsn',by='ws',direction='backward',tolerance=1.5).set_index('fid')
        for c in ['spot','um','dm','ua','da']: res[f'{c}_{lab}']=res.fid.map(mm[c])
    out.append(res); print(coin,len(fc),'matched',fc.ts.notna().mean().round(3),'snap',res.spot_pre.notna().mean().round(3),flush=True)
r=pd.concat(out)
sg=np.where(r.oi==0,1,-1)
for lab in ['pre5','pre','p2','p5','p30','p60']: r['tok_'+lab]=np.where(r.oi==0,r['um_'+lab],r['dm_'+lab])
r['ask_pre']=np.where(r.oi==0,r.ua_pre,r.da_pre)
r['bin_pre']=sg*(r.spot_pre/r.spot_pre5-1)*1e4
r['bin_post']=sg*(r.spot_p5/r.spot_pre-1)*1e4
r['pm_pre']=r.tok_pre-r.tok_pre5
for h in ['p2','p5','p30','p60']: r['mk_'+h]=r['tok_'+h]-r.px
r['mk_res']=r.win-r.px; r['vs_mid']=r.px-r.tok_pre; r['vs_ask']=r.px-r.ask_pre
r.to_parquet('joined2.parquet'); print(len(r))
