#!/usr/bin/env bash
# Hourly vacmaker fleet report — per-coin fills / W-L / PnL / maxDD for today-UTC
# (from PF_TE_LIVE_SETTLE in each pod's event log), last-7-day fleet day series
# (risk-state.json live_day_pnl), errors/halts in the last 70 min, REAL on-chain
# balance + open positions, Kyiv time.
# USAGE: cd <repo root> && source .dev-env-source && every-tick-single/tools/vacreport.sh
set -uo pipefail
NS=every-tick-single
ctx=$(kubectl config current-context 2>/dev/null)
[[ "$ctx" == "hetzner-k3s-cluster-master1" ]] || { echo "ERROR: kube context '$ctx' — source .dev-env-source first" >&2; exit 1; }
HERE="$(cd "$(dirname "$0")" && pwd)"
python3 -c "import datetime as d;u=d.datetime.now(d.timezone.utc);print('Kyiv',(u+d.timedelta(hours=3)).strftime('%Y-%m-%d %H:%M'),'| UTC',u.strftime('%H:%M'))"
COINS=$(kubectl get deploy -n $NS --no-headers 2>/dev/null | awk '$2 ~ /^1\/1/ && $1 ~ /-vacmaker-every-tick-single$/ {sub(/-vacmaker.*/,"",$1); print $1}' | sort)
printf '%-5s %5s %6s %9s %8s %7s  %s\n' coin fills W-L PnL maxDD lastfire dayPnL_riskstate
TOT=""
for c in $COINS; do
  kubectl exec -i -n $NS deploy/$c-vacmaker-every-tick-single -- env COIN=$c python3 - <<'PY'
import json, time, os
day0 = time.time() - time.time() % 86400
st = {}
try: st = json.load(open('/app/logs/risk-state.json'))
except Exception: pass
dp = st.get('live_day_pnl', {})
today = time.strftime('%Y-%m-%d', time.gmtime())
fills=[]; last=None; errs=0; halts=0
cut70 = time.time() - 4200
import glob, gzip
srcs = sorted(glob.glob('/app/logs/logs-training-events.jsonl.*.gz'))[-1:] + ['/app/logs/logs-training-events.jsonl']
def lines():
    for f in srcs:
        fh = gzip.open(f, 'rt') if f.endswith('.gz') else open(f)
        for line in fh: yield line
for line in lines():
    try: r = json.loads(line)
    except Exception: continue
    t = r.get('t', 0); ev = r.get('ev')
    if ev == 'PF_TE_LIVE_SETTLE' and t >= day0: fills.append(r)
    if ev == 'PF_TE_WHALE_ORDER' and r.get('matched') and r.get('filled'): last = t
    if t >= cut70 and (ev or '').startswith('PF_TE_LIVE_HALT'): halts += 1
    if t >= cut70 and ev in ('PF_TE_ERR','PF_TE_WHALE_ERR'): errs += 1
w = sum(1 for f in fills if f.get('pnl',0) > 0); l = len(fills) - w
pnl = sum(f.get('pnl',0) for f in fills)
eq=0; pk=0; mdd=0
for f in sorted(fills, key=lambda f: f['t']):
    eq += f.get('pnl',0); pk = max(pk, eq); mdd = min(mdd, eq-pk)
lf = time.strftime('%d/%H:%M', time.gmtime(last)) if last else '—'
coin = os.environ.get('COIN','?')
print(f"{coin:<5} {len(fills):5d} {w:3d}-{l:<2d} {pnl:+9.2f} {mdd:8.2f} {lf:>7}  {dp.get(today,0):+.2f}  halts70m={halts} errs70m={errs}")
print("DAYS " + json.dumps(dp))
PY
done | sed "s/^?/xx/" | python3 -c "
import sys, json, collections, statistics as st
rows=[]; days=collections.defaultdict(float)
for l in sys.stdin:
    if l.startswith('DAYS '):
        for k,v in json.loads(l[5:]).items(): days[k]+=v
    else: rows.append(l.rstrip())
print('\n'.join(rows))
ks=sorted(days)[-7:]
print('fleet last 7 UTC days:', '  '.join(f'{k[5:]} {days[k]:+.1f}' for k in ks))
v=[days[k] for k in sorted(days)[-21:]]
if len(v)>1: print(f'21d: mean {st.mean(v):+.2f}/day  sd {st.pstdev(v):.1f}  worst {min(v):+.1f}')
"
echo
bash "$HERE/balance.sh" 2>/dev/null | tail -1
W=$(grep -oE 'polymarketFunder\s*:\s*"?0x[0-9a-fA-F]{40}' "$HERE/../chart/bots/crypto.secret.yaml" | grep -oE '0x[0-9a-fA-F]{40}')
curl -s "https://data-api.polymarket.com/positions?user=$W&sizeThreshold=0.1" | python3 -c "
import sys,json
try: d=json.load(sys.stdin)
except Exception: d=[]
if not isinstance(d,list): print('positions: data-api returned', str(d)[:80]); d=[]
v=sum(p.get('currentValue',0) for p in d)
print(f'open positions: {len(d)}  value \${v:.2f}' + ''.join(f'\n  {p.get(\"title\",\"\")[:45]} {p.get(\"outcome\")} {p.get(\"size\",0):.1f}sh \${p.get(\"currentValue\",0):.2f}' for p in d[:8]))"
