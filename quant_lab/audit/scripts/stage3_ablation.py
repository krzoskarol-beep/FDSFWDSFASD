import collections, dataclasses, sys
from quant_lab import db, guard, lab
from quant_lab import strategies as S
from quant_lab.simulator import simulate, Recorder
class R(Recorder):
    def __init__(s): s.c=collections.Counter(); s.ev=collections.Counter()
    def fill(s, sid, f, d, stress):
        if not stress: s.c[f.reason]+=1
    def protection(s, sid, ts, e, info): s.ev[e]+=1
conn=db.connect(sys.argv[1]); ctx=lab.load_context(conn); limits=guard.load_limits(); costs=lab.costs_for(lab.load_research_config())
for sid in sys.argv[2:]:
    sp=[x for x in lab.load_specs(conn,"main") if x.strategy_id==sid][0]
    W=S.weights(sp,ctx,limits); base=sp.risk_obj(limits)
    for name, rk in [("all", base)] + [(f"bez {k}", dataclasses.replace(base, **{k:v})) for k,v in
            [("take_profit",()),("breakeven_at",None),("trail_atr_k",None),("defensive_auto",False),("daily_loss",None),("close_cooldown",0),("flash_drop",None)]]:
        r=R(); res=simulate(sid,W,ctx,costs,rk,start=300,recorder=r,crash_block=limits["crash_block_buys_at"])
        print(sid, name.ljust(18), "net %+.3f"%(res.equity[-1]/6000-1), "fills", res.fills, dict(r.c.most_common(6)), dict(r.ev))
