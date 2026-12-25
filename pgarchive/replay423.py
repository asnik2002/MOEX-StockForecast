"""Economic replay using fixed-point integers; no database or wall-clock dependencies."""
from collections import defaultdict,deque
from datetime import timezone,timedelta
from model import need,day,canonical,digest
from validation421 import code,stamp
from validation422 import event,decimal,currency,session422
from reference418 import isin_check
from review420 import sha
S=100000000
def dec(v):
    decimal(v);a,_,b=v.partition('.');return int(a)*S+int(b.ljust(8,'0') or '0')
def fmt(n):
    return ('-' if n<0 else '')+str(abs(n)//S)+'.'+str(abs(n)%S).zfill(8)
def mul(a,b):return (a*b+S//2)//S
def rd(a,b):
    need(a>=0 and b>0,'rounding domain');return (a+b//2)//b
def exact(a,b,c):
    need(c>0 and a*b%c==0,'fractional corporate quantity');return a*b//c
def context(x):
    need(isinstance(x,dict) and set(x)=={'account','market','board','zone','instruments','evidenceId'},'exact account context')
    need(code(x['account']) and code(x['market']) and code(x['board']) and x['zone'] in ('Europe/Moscow','UTC') and sha(x['evidenceId']),'invalid context')
    ii=x['instruments'];need(isinstance(ii,list) and 0<len(ii)<=1000,'instrument limit')
    for i in ii:
        need(isinstance(i,dict) and set(i)=={'isin','currency','lotSize'} and isin_check(i['isin']) and currency(i['currency']),'invalid instrument')
        decimal(i['lotSize'],True)
    need(len({i['isin'] for i in ii})==len(ii),'duplicate instrument')
    return {**x,'instruments':sorted(ii,key=lambda i:i['isin'])}
def replay(ctx,events,calendar, *, validate=event, bond_events=False, bond_amortization=False, bond_trades=False):
    ctx=context(ctx);need(isinstance(events,list) and len(events)<=20000,'event count');need(isinstance(calendar,list) and len(calendar)<=30000,'calendar count')
    ins={i['isin']:i for i in ctx['instruments']};cal={};intervals=[]
    for raw in calendar:
        s=session422(raw);need((s['market'],s['board'],s['zone'])==(ctx['market'],ctx['board'],ctx['zone']) and s['date'] not in cal,'calendar scope or duplicate')
        cal[s['date']]=s
        intervals.extend((stamp(i['open']),stamp(i['close'])) for i in s['intervals'])
    intervals.sort();need(all(a[1]<=b[0] for a,b in zip(intervals,intervals[1:])),'overlapping calendar')
    cash=defaultdict(int);reserved=defaultdict(int);real=defaultdict(int);lots=defaultdict(deque);pending={};ent={};seen=set();action_ids=set();grants={};order=set()
    ev=sorted([validate(e) for e in events],key=lambda e:(stamp(e['at']),e['sequence']))
    def civil(t):return (t+timedelta(hours=3 if ctx['zone']=='Europe/Moscow' else 0)).date().isoformat()
    def move(c,n):
        cash[c]+=n;need(cash[c]>=reserved[c]>=0,'insufficient settled cash '+c)
    def qty(i):return sum(l['q'] for l in lots[i])
    def add(i,q,k,e):
        need(q>0 and k>=0,'invalid lot');lots[i].append({'id':e,'q':q,'k':k})
    def consume(i,q):
        need(q>0 and qty(i)>=q,'insufficient inventory');k=0
        while q:
            l=lots[i][0];n=min(q,l['q']);b=l['k'] if n==l['q'] else rd(l['k']*n,l['q']);k+=b;l['k']-=b;l['q']-=n;q-=n
            if l['q']==0:lots[i].popleft()
        return k
    for e in ev:
        id=e['id'];t=stamp(e['at']);k=e['type'];c=e['currency'];i=e.get('isin');inst=ins.get(i)
        need(id not in seen and (t,e['sequence']) not in order,'duplicate event/order');seen.add(id);order.add((t,e['sequence']));cash[c]+=0
        if k in ('DEPOSIT','WITHDRAW','FEE','TAX'):
            n=dec(e['amount']);move(c,n if k=='DEPOSIT' else -n)
            if k in ('FEE','TAX'):real[c]-=n
        elif k=='FX':
            move(c,-dec(e['amount']));move(e['toCurrency'],dec(e['toAmount']))
        elif k in ('BUY','SELL') or (bond_trades and k in ('BOND_BUY','BOND_SELL')):
            need(inst and inst['currency']==c,'instrument/currency mismatch');s=cal.get(e['sessionDate'])
            need(s and s['status']=='trading' and any(stamp(a['open'])<=t<stamp(a['close']) for a in s['intervals']) and s['settlementDate']==e['settlementDate'],'trade outside reviewed session/settlement')
            q=dec(e['quantity']);clean=mul(q,dec(e['price']));f=dec(e['fee']);need(q%dec(inst['lotSize'])==0 and clean>0,'lot/gross invalid')
            g=clean+(dec(e['accruedInterest']) if k.startswith('BOND_') else 0)
            side='BUY' if k in ('BUY','BOND_BUY') else 'SELL'
            if side=='BUY':
                n=g+f;need(cash[c]-reserved[c]>=n,'insufficient available cash');reserved[c]+=n;add(i,q,n,id)
            else:
                need(g>=f,'negative sell proceeds');n=g-f;real[c]+=n-consume(i,q)
            pending[id]={'currency':c,'isin':i,'date':e['settlementDate'],'side':side,'amount':n}
        elif k=='SETTLE':
            p=pending.get(e['tradeId']);need(p and p['currency']==c and p['date']==civil(t) and dec(e['amount'])==p['amount'],'settlement mismatch')
            if p['side']=='BUY':reserved[c]-=p['amount'];move(c,-p['amount'])
            else:move(c,p['amount'])
            del pending[e['tradeId']]
        elif k=='DIVIDEND_ENTITLEMENT' or (bond_events and k=='COUPON_ENTITLEMENT'):
            need(inst and inst['currency']==c and e['paymentDate']>=civil(t),'dividend terms');q=dec(e['entitledQuantity']);gross=mul(q,dec(e['perShare']));need(gross>0,'zero dividend')
            # Broker-certified record-date quantity can differ from current trade-date quantity.
            ent[id]={'currency':c,'date':e['paymentDate'],'gross':gross,'isin':i}
            if k=='COUPON_ENTITLEMENT':
                need(q==qty(i),'coupon record-date quantity mismatch')
                ent[id]['type']=k
        elif k=='DIVIDEND_PAY' or (bond_events and k=='COUPON_PAY'):
            p=ent.get(e['entitlementId']);gross=dec(e['gross']);tax=dec(e['tax'])
            needed='COUPON_ENTITLEMENT' if k=='COUPON_PAY' else 'DIVIDEND_ENTITLEMENT'
            need(p and p.get('type','DIVIDEND_ENTITLEMENT')==needed and p['currency']==c and civil(t)>=p['date'] and gross==p['gross'] and tax<=gross,'coupon/dividend payment mismatch' if bond_events else 'dividend mismatch')
            move(c,gross-tax);real[c]+=gross-tax;del ent[e['entitlementId']]
        elif bond_amortization and k=='BOND_AMORTIZATION':
            need(inst and inst['currency']==c and e['actionId'] not in action_ids,'invalid or duplicate reviewed amortization')
            need(not any(p['isin']==i for p in pending.values()),'pending trade on amortized security')
            q=dec(e['entitledQuantity']);gross=mul(q,dec(e['perShare']));tax=dec(e['tax']);f=dec(e['basisFraction'])
            need(q>0 and q==qty(i) and gross>0 and tax<=gross and 0<=f<=S,'invalid amortization terms')
            action_ids.add(e['actionId']);relief=0
            for lot in lots[i]:
                cost=mul(lot['k'],f);lot['k']-=cost;relief+=cost
            move(c,gross-tax);real[c]+=gross-tax-relief
        elif bond_events and k=='REDEMPTION':
            need(inst and inst['currency']==c and e['actionId'] not in action_ids,'invalid or duplicate reviewed redemption')
            need(not any(p['isin']==i for p in pending.values()),'pending trade on redeemed security')
            q=dec(e['quantity']);gross=mul(q,dec(e['perShare']));tax=dec(e['tax'])
            need(0<q<=qty(i) and gross>0 and tax<=gross,'invalid redemption terms')
            action_ids.add(e['actionId']);cost=consume(i,q);move(c,gross-tax);real[c]+=gross-tax-cost
        elif k in ('SPLIT','REVERSE_SPLIT','MERGER','SPIN_OFF','RIGHTS_GRANT','RIGHTS_EXERCISE'):
            j=e.get('successorISIN');need(inst and inst['currency']==c and not any(p['isin'] in (i,j) for p in pending.values()),'corporate action with unsettled trade or unknown instrument')
            if k!='RIGHTS_EXERCISE':need(e['actionId'] not in action_ids,'duplicate action');action_ids.add(e['actionId'])
            n,d=dec(e['ratioTo']),dec(e['ratioFrom'])
            if k in ('SPLIT','REVERSE_SPLIT'):
                need((n>d if k=='SPLIT' else n<d) and qty(i)>0,'split direction/position')
                for l in lots[i]:l['q']=exact(l['q'],n,d)
            else:
                need(j in ins and j!=i and ins[j]['currency']==c,'successor instrument')
                if k=='MERGER':
                    q=qty(i);b=consume(i,q);add(j,exact(q,n,d),b,id)
                elif k=='RIGHTS_EXERCISE':
                    # Require separately documented grant id. No automatic exercise of ungranted rights.
                    need(grants.get(e['actionId'])==i,'rights exercise without reviewed grant');q=dec(e['quantity']);b=consume(i,q);q2=exact(q,n,d);pay=mul(q2,dec(e['subscriptionPrice']));move(c,-pay);add(j,q2,b+pay,id)
                else:
                    f=dec(e['basisFraction']);need(f<=S and qty(i)>0,'basis allocation')
                    q=b=0
                    for l in lots[i]:
                        q+=exact(l['q'],n,d);a=mul(l['k'],f);l['k']-=a;b+=a
                    add(j,q,b,id)
                    if k=='RIGHTS_GRANT':grants[e['actionId']]=j
        else:raise ValueError('unsupported event')
    result={'cash':[{'currency':c,'settled':fmt(cash[c]),'reserved':fmt(reserved[c]),'available':fmt(cash[c]-reserved[c]),'realized':fmt(real[c])} for c in sorted(cash)],'positions':[{'isin':i,'quantity':fmt(qty(i)),'basis':fmt(sum(l['k'] for l in lots[i])),'lots':[{'id':l['id'],'quantity':fmt(l['q']),'basis':fmt(l['k'])} for l in lots[i]]} for i in sorted(lots)],'pending':[{'id':id,**p,'amount':fmt(p['amount'])} for id,p in sorted(pending.items())],'entitlements':[{'id':id,**p,'gross':fmt(p['gross'])} for id,p in sorted(ent.items())],'events':len(ev),'contextHash':digest(ctx),'calendarHash':digest([cal[d] for d in sorted(cal)]),'eventsHash':digest(ev)}
    return {**result,'stateHash':digest(result)}
def compensation(old,new):
    need(old['type'] in ('DEPOSIT','WITHDRAW') and new['type']==('WITHDRAW' if old['type']=='DEPOSIT' else 'DEPOSIT') and old['currency']==new['currency'] and dec(old['amount'])==dec(new['amount']) and (stamp(new['at']),new['sequence'])>(stamp(old['at']),old['sequence']),'only actual later full inverse deposit/withdrawal supported')
    return True
