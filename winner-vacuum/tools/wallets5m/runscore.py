import json,score,pickle
cand=json.load(open('cand.json'))
out={};B={}
for w in cand:
    act=json.load(open(f'act/{w}.json'))
    if not act: continue
    bars,other=score.score(w,act)
    if not bars: continue
    s=score.summarize(w,bars,other); s['src']=cand[w]; s['nrows']=len(act); s['tmin']=min(r['t'] for r in act)
    out[w]=s; B[w]=bars
pickle.dump((out,B),open('scored.pkl','wb'))
for s in sorted(out.values(),key=lambda s:-s['net']):
    tr='TRUNC' if s['tmin']>1789171200+3600 else ''
    print(f"{s['w'][:12]} {s['src']:5} net {s['net']:9.0f} fee {s['fee']:7.0f} reb {s['reb']:6.0f} usd {s['usd']:10.0f} roi {s['roi']*100:6.2f}% bars {s['bars']:5d} d {s['days']:2d} t {s['t']:5.2f} top5 {s['top5']/s['net']*100 if s['net']>0 else 0:5.0f}% maxd {s['maxday']/s['net']*100 if s['net']>0 else 0:4.0f}% w1 {s['wk'].get('w1',0):8.0f} w2 {s['wk'].get('w2',0):8.0f} tk {s['taker_frac']:.2f} {tr} {s['other']}")
