import json,concurrent.futures as cf,act,time
cand=json.load(open('cand.json'))
def run(w):
    t=time.time()
    try: o=act.pull(w,maxrows=250000); return w,len(o),time.time()-t
    except Exception as e: return w,str(e),0
with cf.ThreadPoolExecutor(6) as ex:
    for r in ex.map(run,list(cand)): print(*r,flush=True)
