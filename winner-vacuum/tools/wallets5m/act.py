import json,urllib.request,time,os,sys
H={'User-Agent':'Mozilla/5.0'}
T0=1789171200
def get(u):
    for i in range(8):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=40))
        except Exception as e: time.sleep(2*(i+1))
    return None
def pull(w,start=T0-86400,maxrows=400000):
    fn=f'act/{w}.json'
    if os.path.exists(fn): return json.load(open(fn))
    os.makedirs('act',exist_ok=True)
    rows={};end=int(time.time())+60
    while True:
        got=None
        for off in (0,):
            got=get(f'https://data-api.polymarket.com/activity?user={w}&limit=500&start={start}&end={end}&sortBy=TIMESTAMP&sortDirection=DESC')
        if not got: break
        new=0
        for r in got:
            k=(r['transactionHash'],r.get('asset'),r['type'],r['size'],r['timestamp'],r.get('side'))
            if k not in rows: rows[k]=r;new+=1
        mt=min(r['timestamp'] for r in got)
        if len(got)<500: break
        if new==0 or mt>=end:  # >500 rows in one second: step past
            end=mt-1
        else: end=mt
        if len(rows)>maxrows: break
    out=[dict(t=r['timestamp'],ty=r['type'],slug=r.get('slug',''),cid=r.get('conditionId'),oi=r.get('outcomeIndex'),side=r.get('side'),sz=r['size'],usd=r['usdcSize'],px=r.get('price'),tx=r['transactionHash'][:18]) for r in rows.values()]
    json.dump(out,open(fn,'w'))
    return out
if __name__=='__main__':
    o=pull(sys.argv[1]); import collections
    print(len(o),collections.Counter(r['ty'] for r in o), min(r['t'] for r in o))
