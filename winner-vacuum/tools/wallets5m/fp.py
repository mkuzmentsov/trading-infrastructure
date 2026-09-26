import pickle,collections,statistics as st,sys
out,B=pickle.load(open('scored.pkl','rb'))
def q(xs,p): 
    xs=sorted(xs); return xs[int(p*(len(xs)-1))] if xs else None
def tlb(t): return 'pre' if t>300 else '300-240' if t>240 else '240-120' if t>120 else '120-60' if t>60 else '60-30' if t>30 else '30-10' if t>10 else '10-0' if t>0 else 'post'
def pxb(p): return '<.10' if p<.1 else '.10-.30' if p<.3 else '.30-.45' if p<.45 else '.45-.55' if p<.55 else '.55-.70' if p<.7 else '.70-.90' if p<.9 else '.90-.98' if p<.98 else '>=.98'
def fp(w):
    s=out[w]; bars=[b for b in B[w] if b['nf']]
    fills=[(tl,px,tk,sd,oi,u,b) for b in bars for tl,px,tk,sd,oi,u in zip(b['tl'],b['px'],b['tk'],b['sd'],b['oi'],b['usdl'])]
    buys=[f for f in fills if f[3]=='BUY']; sells=[f for f in fills if f[3]=='SELL']
    U=sum(f[5] for f in buys)
    print(f"=== {w} net {s['net']:.0f} roi {s['roi']*100:.2f}% bars {len(bars)} fills {len(fills)} buys {len(buys)} sells {len(sells)} taker {s['taker_frac']:.2f}")
    print(' clip$ med %.1f p90 %.1f | $/bar med %.0f | both-sides bars %.0f%% | sell$/buy$ %.2f'%(q([f[5] for f in buys],.5),q([f[5] for f in buys],.9),q([b['usd'] for b in bars],.5),100*sum(b['both'] for b in bars)/len(bars),sum(f[5] for f in sells)/U if U else 0))
    # did they buy the side that eventually won? winner frac of buy $
    win=sum(f[5] for f in buys if f[6]['res'][f[4]]==1)/U if U else 0
    print(' buy$ on eventual winner %.0f%% | buy vwap %.3f'%(win*100,sum(f[1]*f[5] for f in buys)/U))
    d=collections.defaultdict(lambda:[0,0.]) 
    for f in buys: d[tlb(f[0])][0]+=1; d[tlb(f[0])][1]+=f[5]
    print(' buy$ by tl:', {k:'%.0f%%'%(100*v[1]/U) for k,v in sorted(d.items(),key=lambda x:['pre','300-240','240-120','120-60','60-30','30-10','10-0','post'].index(x[0]))})
    d=collections.defaultdict(float)
    for f in buys: d[pxb(f[1])]+=f[5]
    print(' buy$ by px:', {k:'%.0f%%'%(100*v/U) for k,v in sorted(d.items())})
    tkU=sum(f[5] for f in buys if f[2]); print(' taker share of buy$ %.0f%%; sells taker %.0f%%'%(100*tkU/U, 100*sum(1 for f in sells if f[2])/len(sells) if sells else 0))
    # pnl attribution by first-buy tl bucket and vwap band (per bar)
    pb=collections.defaultdict(lambda:[0,0.,0.]); pp=collections.defaultdict(lambda:[0,0.,0.])
    for b in bars:
        bb=[(tl,px,u) for tl,px,sd,u in zip(b['tl'],b['px'],b['sd'],b['usdl']) if sd=='BUY']
        if not bb: continue
        ft=max(x[0] for x in bb); vw=sum(x[1]*x[2] for x in bb)/sum(x[2] for x in bb)
        k=tlb(ft); pb[k][0]+=1; pb[k][1]+=b['net']; pb[k][2]+=b['usd']
        k=pxb(vw); pp[k][0]+=1; pp[k][1]+=b['net']; pp[k][2]+=b['usd']
    print(' net by first-buy tl:', {k:(v[0],round(v[1]),'%.1f%%'%(100*v[1]/v[2] if v[2] else 0)) for k,v in pb.items()})
    print(' net by bar vwap:', {k:(v[0],round(v[1]),'%.1f%%'%(100*v[1]/v[2] if v[2] else 0)) for k,v in sorted(pp.items())})
for a in sys.argv[1:]:
    for w in out:
        if w.startswith(a): fp(w)
