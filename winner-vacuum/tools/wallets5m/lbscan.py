import json,urllib.request,time,concurrent.futures as cf,re
H={'User-Agent':'Mozilla/5.0'}
lb=json.load(open('lb.json'))
def get(u):
    for i in range(5):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=30))
        except Exception: time.sleep(2*(i+1))
    return []
def run(w):
    r=get(f'https://data-api.polymarket.com/activity?user={w}&limit=500&type=TRADE')
    n5=sum(1 for x in r if re.search(r'-updown-5m-',x.get('slug','')))
    u5=sum(x['usdcSize'] for x in r if re.search(r'-updown-5m-',x.get('slug','')))
    span=(r[0]['timestamp']-r[-1]['timestamp'])/3600 if r else 0
    return w,len(r),n5,u5,span
out={}
with cf.ThreadPoolExecutor(4) as ex:
    for w,n,n5,u5,sp in ex.map(run,list(lb)): out[w]=(n,n5,u5,sp)
json.dump(out,open('lbscan.json','w'))
c=[(w,v) for w,v in out.items() if v[1]>=50]
print(len(out),len(c))
