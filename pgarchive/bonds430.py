"""Schema 12 ledger options, with the legacy validator/replay still defaulting to schema 11."""
from validation422 import FIELDS, event, batch
from replay423 import replay

BOND_FIELDS = {
    'COUPON_ENTITLEMENT': ('isin','paymentDate','entitledQuantity','perShare'),
    'COUPON_PAY': ('entitlementId','gross','tax'),
    'REDEMPTION': ('isin','actionId','quantity','perShare','tax'),
}
FIELDS430 = {**FIELDS, **BOND_FIELDS}

def event430(x):
    return event(x, fields_map=FIELDS430)

def batch430(x):
    return batch(x, validate=event430)

def replay430(ctx, events, calendar):
    return replay(ctx, events, calendar, validate=event430, bond_events=True)
