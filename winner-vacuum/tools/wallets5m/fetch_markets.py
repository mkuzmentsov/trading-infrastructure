import json,urllib.request,time,concurrent.futures as cf
H={'User-Agent':'Mozilla/5.0'}
COINS='btc eth sol xrp doge bnb hype zec'.split()
T0=1789171200  # 2026-09-12 00:00 UTC
T1=(int(time.time())//300-4)*300
def get(u):
    for i in range(6):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=30))
        except Exception as e: time.sleep(2*(i+1))
    return None
jobs=[]
for c in COINS:
    wss=list(range(T0,T1,300))
    for i in range(0,len(wss),40): jobs.append((c,wss[i:i+40]))
def run(j):
    c,wss=j
    q='&'.join(f'slug={c}-updown-5m-{w}' for w in wss)
    d=get(f'https://gamma-api.polymarket.com/markets?closed=true&limit=100&{q}')
    out=[]
    for m in d or []:
        try: op=[float(x) for x in json.loads(m['outcomePrices'])]
        except Exception: op=None
        out.append(dict(slug=m['slug'],cid=m['conditionId'],op=op,vol=float(m.get('volume') or 0)))
    return out
res=[]
with cf.ThreadPoolExecutor(8) as ex:
    for o in ex.map(run,jobs): res+=o
json.dump(res,open('markets.json','w'))
print(len(res), sum(1 for m in res if m['op'] in ([1,0],[0,1])))
