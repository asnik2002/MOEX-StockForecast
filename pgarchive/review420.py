from model import need,day,digest
from reference418 import isin_check
from adjust419 import ts
import re
from decimal import Decimal
from fractions import Fraction

def sha(x):return isinstance(x,str) and re.fullmatch('[a-f0-9]{64}',x)
def base(x):
    need(isinstance(x,dict) and isin_check(x.get('isin')) and sha(x.get('evidenceId')) and isinstance(x.get('note'),str) and 1<=len(x['note'].strip())<=1000,'ISIN, evidence and review note required')
    return {k:x[k] for k in ('isin','evidenceId','note')}
def reconciliation(x):
    r=base(x);members=x.get('members');keep=x.get('keep')
    need(isinstance(members,list) and 2<=len(members)<=20 and all(isinstance(m,dict) and set(m)=={'key','publication'} and sha(m['key']) and type(m['publication']) is int and m['publication']>0 for m in members),'exact revision members required')
    need(len({m['key'] for m in members})==len(members) and keep in [m['key'] for m in members],'invalid keep/member')
    return {**r,'members':sorted(members,key=lambda m:m['key']),'keep':keep}
def coverage(x):
    r=base(x);a,b=day(x['from']),day(x['to']);need(a<=b and type(x.get('complete')) is bool,'invalid coverage')
    return {**r,'from':a,'to':b,'complete':x['complete']}
def economics(a):
    x=a['action'];t=x['actionType']
    k=(x['isin'],x['effectiveDate'],x['status'],t)
    if t in ('split','reverse_split'):return k+(Fraction(x['ratioTo'])/Fraction(x['ratioFrom']),)
    if t=='dividend':return k+(Decimal(x['amount']),x['currency'],x.get('paymentDate'),x.get('recordDate'))
    raise ValueError('unsupported event cannot be auto-reconciled')
def resolve(actions,reviews,cut,p):
    latest={}
    for a in actions:
        if a['publication']<=p and ts(a['knownAt'])<=ts(cut):
            old=latest.get(a['key'])
            if old is None or a['publication']>old['publication']:latest[a['key']]=a
            elif a['publication']==old['publication']:need(a==old,'conflicting action revision')
    removed=set();applied=[];used=set()
    for r in sorted(reviews,key=lambda z:z['publication']):
        if r['publication']>p:continue
        v=reconciliation(r['value']);m=v['members']
        if any(k['key'] not in latest or latest[k['key']]['publication']!=k['publication'] for k in m):continue # superseded
        keys={k['key'] for k in m};need(not keys&used,'overlapping active reconciliations')
        aa=[latest[k['key']] for k in m];need(all(a['action']['status']=='confirmed' and economics(a)==economics(aa[0]) for a in aa),'different economic terms cannot be deduplicated')
        need(all(a['action']['isin']==v['isin'] for a in aa),'review ISIN mismatch')
        removed.update(keys-{v['keep']});used.update(keys);applied.append({'id':r['id'],'publication':r['publication'],'keep':v['keep'],'members':m})
    return [a for k,a in sorted(latest.items()) if k not in removed],applied
def coverage_status(rows,records,p):
    if not rows:return {'status':'unknown'}
    a,b=rows[0]['date'],rows[-1]['date'];rs=[r for r in records if r['publication']<=p and r['value']['from']<=b and r['value']['to']>=a]
    if not rs:return {'status':'unknown'}
    # Conservative: one whole-window attestation; any overlapping negative review invalidates it (even older).
    whole=[r for r in rs if r['value']['complete'] and r['value']['from']<=a and r['value']['to']>=b]
    if not whole or any(not r['value']['complete'] for r in rs):return {'status':'not-attested','reviewIds':[r['id'] for r in rs]}
    return {'status':'operator-attested-not-audited','reviewIds':[r['id'] for r in whole]}
