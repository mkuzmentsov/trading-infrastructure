import json,glob,pandas as pd,pickle
out,B=pickle.load(open('scored.pkl','rb'))
W={'A':['0x20d2309cd9','0x75cc3b63a2','0x5e2b9261b0','0x5d4aba8ad4','0x05a5741a02','0x361528e242','0xd9013df863','0xbdac93eab9'],
   'B':['0x41e2e1ccf1','0xc53375ff94','0x0ca4e9d27f'],
   'L':['0x88ec5ba618','0xd30d67e84a','0xe8d68fd271','0x4228048ea2','0xe593ed212d'],
   'M':['0x3725d52f3c','0xc387c2a40d','0xb0f85baa97','0xcd30457c79','0x21d0a97aac'],
   'S':['0x04c2b85b83','0x09b7c7435b','0xefdf6abc3e']}
rows=[]
for g,ps in W.items():
    for p in ps:
        w=[k for k in out if k.startswith(p)][0]
        for b in B[w]:
            if not b['nf']: continue
            for tl,px,tk,sd,oi,u in zip(b['tl'],b['px'],b['tk'],b['sd'],b['oi'],b['usdl']):
                rows.append((g,p,b['coin'],b['ws'],b['ws']+300-tl,tl,px,tk,sd,oi,u,b['res'][oi]))
df=pd.DataFrame(rows,columns=['g','w','coin','ws','t','tl','px','tk','side','oi','usd','win'])
df.to_parquet('fills.parquet'); print(df.groupby(['g','w']).size())
