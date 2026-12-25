from bonds430 import FIELDS430
from validation422 import event, batch
from replay423 import replay
from model import need
from replay423 import dec,S

FIELDS431={**FIELDS430,'BOND_AMORTIZATION':('isin','actionId','entitledQuantity','perShare','tax','basisFraction')}

def event431(x):
    v=event(x,fields_map=FIELDS431)
    if v['type']=='BOND_AMORTIZATION':
        need(dec(v['basisFraction'])<=S,'basisFraction above one')
    return v

def batch431(x):
    return batch(x,validate=event431)

def replay431(ctx,events,calendar):
    return replay(ctx,events,calendar,validate=event431,bond_events=True,bond_amortization=True)
