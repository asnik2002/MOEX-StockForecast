"""Explicit accrued-interest component in a documented bond transaction. No inference from quotes."""
from bonds431 import FIELDS431,event431
from validation422 import event,batch
from replay423 import replay
from model import need
BOND_TRADES={'BOND_BUY','BOND_SELL'}
FIELDS434={**FIELDS431,**{k:FIELDS431[k[5:]]+('accruedInterest',) for k in BOND_TRADES}}

def event434(x):
    if not isinstance(x,dict) or x.get('type') not in BOND_TRADES:return event431(x)
    v=event(x,fields_map=FIELDS434)
    need(v['sessionDate']<=v['settlementDate'],'settlement before trade')
    return v

def batch434(x):
    return batch(x,validate=event434)

def replay434(ctx,events,calendar):
    return replay(ctx,events,calendar,validate=event434,bond_events=True,bond_amortization=True,bond_trades=True)
