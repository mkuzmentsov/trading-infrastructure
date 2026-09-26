import json,collections,math,re,sys,os
mk={m['cid']:m for m in json.load(open('markets.json'))}
TX=None
def taker_tx(w):
    global TX
    if TX is None:
        TX=collections.defaultdict(set)
        for l in open('trades.jsonl'):
            r=json.loads(l)
            for x in r['t']: TX[x[0]].add(x[6])
    return TX.get(w,set())
def score(w,act,verbose=True):
    tk=taker_tx(w)
    M=collections.defaultdict(lambda: dict(cash=0.,sh=[0.,0.],fee=0.,reb=0.,fills=[]))
    other=collections.Counter()
    for r in act:
        c=r['cid']
        if c not in mk: 
            if r['ty']=='TRADE': other['non5m_trade_usd']+=r['usd']
            else: other['n5_'+r['ty']]+=r['usd']
            continue
        a=M[c]; ty=r['ty']
        if ty=='TRADE':
            px=r['px'];sz=r['sz'];oi=r['oi']
            fchg=abs(r['usd']-sz*px)
            taker=(r['tx'] in tk) or fchg>0.0005
            f=sz*0.07*px*(1-px)
            if r['side']=='BUY': a['cash']-=r['usd']; a['sh'][oi]+=sz
            else: a['cash']+=r['usd']; a['sh'][oi]-=sz
            if taker: a['fee']+=fchg
            else: a['reb']+=0.2*f
            a['fills'].append((r['t'],r['side'],oi,sz,px,taker,r['usd']))
        elif ty=='SPLIT': a['cash']-=r['usd']; a['sh'][0]+=r['sz']; a['sh'][1]+=r['sz']
        elif ty=='MERGE': a['cash']+=r['usd']; a['sh'][0]-=r['sz']; a['sh'][1]-=r['sz']
        elif ty=='REDEEM': pass
        else: other[ty]+=r['usd']
    bars=[]
    for c,a in M.items():
        m=mk[c]; op=m['op']; coin,_,_,ws=m['slug'].split('-'); ws=int(ws)
        gross=a['cash']+a['sh'][0]*op[0]+a['sh'][1]*op[1]
        fl=a['fills']
        if not fl: 
            bars.append(dict(coin=coin,ws=ws,gross=gross,fee=0,reb=0,net=gross,usd=0,nf=0,nt=0,buys=0,sells=0,both=0,tl=None,vwap=None,res=op)); continue
        bu=[f for f in fl if f[1]=='BUY']; se=[f for f in fl if f[1]=='SELL']
        busd=sum(f[6] for f in bu)
        sides={f[2] for f in bu}
        bars.append(dict(coin=coin,ws=ws,gross=gross,fee=a['fee'],reb=a['reb'],net=gross,usd=busd,nf=len(fl),nt=sum(f[5] for f in fl),
            buys=len(bu),sells=len(se),both=int(len(sides)==2),tl=[ws+300-f[0] for f in fl],px=[f[4] for f in fl],tk=[f[5] for f in fl],sd=[f[1] for f in fl],oi=[f[2] for f in fl],usdl=[f[6] for f in fl],res=op))
    return bars,other
def summarize(w,bars,other,name=''):
    import datetime
    net=sum(b['net'] for b in bars); gross=sum(b['gross'] for b in bars); fee=sum(b['fee'] for b in bars); reb=sum(b['reb'] for b in bars)
    usd=sum(b['usd'] for b in bars)
    day=collections.defaultdict(float)
    for b in bars: day[datetime.datetime.utcfromtimestamp(b['ws']).strftime('%m-%d')]+=b['net']
    dv=list(day.values()); n=len(dv)
    mu=net/n if n else 0; sd=(sum((x-mu)**2 for x in dv)/(n-1))**.5 if n>1 else 0
    t=mu/(sd/n**.5) if sd else 0
    top5=sum(sorted((b['net'] for b in bars),reverse=True)[:5])
    wk=collections.defaultdict(float)
    for b in bars: wk['w1' if b['ws']<1789776000 else 'w2']+=b['net']
    coin=collections.defaultdict(float)
    for b in bars: coin[b['coin']]+=b['net']
    nf=sum(b['nf'] for b in bars); nt=sum(b['nt'] for b in bars)
    return dict(w=w,name=name,net=net,gross=gross,fee=fee,reb=reb,usd=usd,roi=net/usd if usd else 0,bars=len(bars),days=n,t=t,
        maxday=max(dv) if dv else 0,top5=top5,ex5=net-top5,wk=dict(wk),coin=dict(coin),taker_frac=nt/nf if nf else 0,day=dict(day),other=dict(other))
