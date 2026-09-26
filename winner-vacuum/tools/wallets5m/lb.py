import json,urllib.request,time
H={'User-Agent':'Mozilla/5.0'}
def get(u):
    for i in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=30))
        except Exception as e: err=e; time.sleep(2)
    print('ERR',u,err); return []
out={}
for tp in ['WEEK','MONTH']:
  for ob in ['PNL','VOL']:
    for off in range(0,500,50):
        r=get(f'https://data-api.polymarket.com/v1/leaderboard?category=CRYPTO&timePeriod={tp}&orderBy={ob}&limit=50&offset={off}')
        if not r: break
        for x in r: out.setdefault(x['proxyWallet'].lower(),{})[f'{tp}_{ob}']=(int(x['rank']),x['pnl'],x['vol'],x.get('userName'))
json.dump(out,open('lb.json','w'))
print(len(out))
