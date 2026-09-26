# per-wallet TAKER-only ledger PnL from trades.jsonl (complete taker ledger per market)
import json,collections,pickle,sys
mk={m['slug']:m for m in json.load(open('markets.json'))}
W=collections.defaultdict(lambda: collections.defaultdict(lambda: [0.0,0.0,0.0,0.0,0.0,0,0.0,1e9,0]))
# per wallet per slug: [cash, sh0, sh1, fee, usd_bought, nfills, sum px*usd, min tl, nsell]
nm=0;trunc=0
for l in open('trades.jsonl'):
    r=json.loads(l); nm+=1; trunc+=r['trunc']
    ws=int(r['slug'].rsplit('-',1)[1])
    for w,s,oi,sz,px,t,tx in r['t']:
        a=W[w][r['slug']]
        usd=sz*px; fee=sz*0.07*px*(1-px)
        if s=='B': a[0]-=usd; a[1+oi]+=sz; a[4]+=usd; a[6]+=px*usd
        else: a[0]+=usd; a[1+oi]-=sz; a[8]+=1
        a[3]+=fee; a[5]+=1; a[7]=min(a[7],ws+300-t)
print('markets',nm,'trunc',trunc,'wallets',len(W),file=sys.stderr)
rows=[]
for w,d in W.items():
    for slug,a in d.items():
        op=mk[slug]['op']
        gross=a[0]+a[1]*op[0]+a[2]*op[1]
        coin,_,_,ws=slug.split('-')
        rows.append((w,coin,int(ws),gross,a[3],a[4],a[5],a[6]/a[4] if a[4] else 0,a[7],a[8],1 if (a[1]>0.01 and a[2]>0.01) else 0))
pickle.dump(rows,open('taker_rows.pkl','wb'))
