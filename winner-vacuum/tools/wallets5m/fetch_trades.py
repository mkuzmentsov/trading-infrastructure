import json,urllib.request,time,concurrent.futures as cf,os,threading
H={'User-Agent':'Mozilla/5.0'}
mk=json.load(open('markets.json'))
done=set()
if os.path.exists('trades.jsonl'):
    for l in open('trades.jsonl'): done.add(json.loads(l)['slug'])
lock=threading.Lock(); fo=open('trades.jsonl','a')
def get(u):
    for i in range(8):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=30))
        except urllib.error.HTTPError as e:
            if e.code==400: return []
            time.sleep(2*(i+1))
        except Exception: time.sleep(2*(i+1))
    return None
def run(m):
    rows=[];trunc=False;err=False
    for off in range(0,20000,500):
        r=get(f"https://data-api.polymarket.com/trades?market={m['cid']}&limit=500&offset={off}&takerOnly=true")
        if r is None: err=True;break
        rows+=r
        if len(r)<500: break
    else: trunc=True
    t=[[x['proxyWallet'],x['side'][0],x['outcomeIndex'],x['size'],x['price'],x['timestamp'],x['transactionHash'][:18]] for x in rows]
    rec=dict(slug=m['slug'],n=len(t),trunc=trunc,err=err,t=t)
    with lock: fo.write(json.dumps(rec)+'\n'); fo.flush()
todo=[m for m in mk if m['slug'] not in done]
print('todo',len(todo),flush=True)
with cf.ThreadPoolExecutor(12) as ex:
    for i,_ in enumerate(ex.map(run,todo)):
        if i%1000==0: print(i,time.strftime('%X'),flush=True)
