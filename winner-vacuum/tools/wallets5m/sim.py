# Pre-registered: Binance-lead mid-bar latency taker (archetype A mechanism), latency ladder on fixed row set.
import pandas as pd,numpy as np,glob,pyarrow.parquet as pq,sys
TP='/Users/maxkuzmentsov/development/projects/my/hummingbot/hummingbot-infra/every-tick-single/data/pq-pm/5m/'
coins=sys.argv[1].split(',')
THS=[1.0,2.0,3.0]; LAT=[0.0,0.3,0.6,1.0]
allrows=[]
for coin in coins:
    sf=sorted(glob.glob(TP+f'snap/{coin}-*.parquet'))
    rs=pd.concat([pd.read_parquet(x) for x in glob.glob(TP+f'res/{coin}-*.parquet')]).drop_duplicates('ws').set_index('ws').win
    for f in sf:
        s=pq.read_table(f,columns=['t','ws','role','tl','spot','ua','da','uas','das']).to_pandas()
        s=s[(s.role=='cur')&(s.spot>0)].drop(columns='role').sort_values('t'); s['t']=s.t.astype(float)
        if s.empty: continue
        q=s[['t','ws']].copy(); q['tq']=q.t-2.0
        m=pd.merge_asof(q.sort_values('tq'),s[['t','ws','spot']].rename(columns={'t':'t2'}),left_on='tq',right_on='t2',by='ws',direction='backward',tolerance=0.5)
        m.index=q.sort_values('tq').index
        s['r2']=(s.spot/m.spot.reindex(s.index)-1)*1e4
        cand=s[(s.tl>=60)&(s.tl<=285)&(s.r2.abs()>=THS[0])].copy()
        if cand.empty: continue
        # cooldown 10s per bar
        keep=[];last={}
        for i,(t,ws) in enumerate(zip(cand.t.values,cand.ws.values)):
            if t-last.get(ws,-1e9)>=10: keep.append(i); last[ws]=t
        cand=cand.iloc[keep].copy()
        cand['side']=np.where(cand.r2>0,'U','D')
        for L in LAT:
            z=cand[['t','ws']].copy(); z['tq']=z.t+L
            mm=pd.merge_asof(z.sort_values('tq'),s[['t','ws','ua','da','uas','das']].rename(columns={'t':'tl2'}),left_on='tq',right_on='tl2',by='ws',direction='backward',tolerance=0.5)
            mm.index=z.sort_values('tq').index
            cand[f'ask{L}']=np.where(cand.side=='U',mm.ua.reindex(cand.index),mm.da.reindex(cand.index))
        for L in [5.0]:
            z=cand[['t','ws']].copy(); z['tq']=z.t+L
            mm=pd.merge_asof(z.sort_values('tq'),s[['t','ws','ua','da']].rename(columns={'t':'tl2'}),left_on='tq',right_on='tl2',by='ws',direction='backward',tolerance=0.5)
            mm.index=z.sort_values('tq').index
            cand['ask5s']=np.where(cand.side=='U',mm.ua.reindex(cand.index),mm.da.reindex(cand.index))
        cand['win']=[ (1.0 if rs.get(ws)==('UP' if sd=='U' else 'DOWN') else 0.0) if ws in rs.index else np.nan for ws,sd in zip(cand.ws,cand.side)]
        cand['coin']=coin
        allrows.append(cand)
X=pd.concat(allrows); X=X[X.win.notna()]
X['day']=pd.to_datetime(X.t,unit='s').dt.strftime('%m-%d')
X.to_parquet(f'sim_{"_".join(coins)}.parquet')
band=lambda a:(a>=0.30)&(a<=0.90)
print('rows',len(X))
for th in THS:
    base=X[(X.r2.abs()>=th)]
    ok=base[[f'ask{L}' for L in LAT]].notna().all(axis=1)&band(base['ask0.0'])
    b=base[ok]
    line=f'th {th}: n={len(b)} bars={b.ws.nunique()} '
    for L in LAT:
        a=b[f'ask{L}']; net=b.win-a-0.07*a*(1-a)
        d=net.groupby(b.day).mean(); t=d.mean()/(d.std()/np.sqrt(len(d)))
        line+=f'| L{L}: ask {a.mean():.3f} net {100*net.mean():+.2f}c tday {t:+.1f} pos {int((d>0).sum())}/{len(d)} '
    print(line)
    # repricing: how much ask moves 0->5s
    print('   ask move 0->0.3 %.2fc 0->1 %.2fc 0->5s %.2fc'%(100*(b['ask0.3']-b['ask0.0']).mean(),100*(b['ask1.0']-b['ask0.0']).mean(),100*(b['ask5s']-b['ask0.0']).mean()))
