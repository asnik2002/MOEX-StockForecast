"""Fixed decision-time FX reference conversion for 455 RUB tape, not actual settlement."""
from decimal import Decimal,ROUND_CEILING,ROUND_FLOOR
from model import need,digest
from calendar_compare442 import timestamp
from policy456 import effective,validate_chain,policy
DIGITS={'JPY':0}
def convert_reference(result,rev,capital):
    p=result['packet'];a=result['inputs']['prior'];b=result['inputs']['later'];e=rev['document']
    need(digest(p)==result['packetSha256'] and digest(e)==rev['sha256'],'reference hash mismatch')
    need(p['state']=='REFERENCE_ONLY' and p['currency']=='RUB' and p['priorPacketSha256']==digest(a) and p['laterPacketSha256']==digest(b) and p['tapeSha256']==digest(result['inputs']['tape']),'reference input mismatch')
    q=effective(rev,a['request'],p['session'],p['currency']);cut=timestamp(a['origin']['cutoff'])
    need(rev['publication']<=a['origin']['publication'] and timestamp(rev['knownAt'])<=cut and p['terms']['lotSize']==q['lotSize'],'policy not visible at decision or lot mismatch')
    need(type(capital) is int and 0<capital<=10**16,'account capital')
    f=q['fx'];rate=Decimal(1)
    if f:
        need(timestamp(f['observedAt'])<=cut<=timestamp(f['validUntil']),'stale/future reviewed FX')
        rate=Decimal(f['rate'])
    factor=Decimal(10)**DIGITS.get(q['accountCurrency'],2)/100
    def amount(n,ceil):return int((Decimal(n)*rate*factor).to_integral_value(rounding=ROUND_CEILING if ceil else ROUND_FLOOR))
    buy=amount(p['buy']['grossMinor'],True);bf=amount(p['buy']['feeMinor'],True)
    sell=amount(p['sell']['grossMinor'],False);sf=amount(p['sell']['feeMinor'],True)
    need(buy+bf<=capital,'insufficient account currency capital')
    last=b['rawReport']['rows'][-1];volume=last.get('volume');trades=sum(t['trade']['quantity'] for t in result['inputs']['tape'])
    # Quantity units are not inferred; only descriptive diagnostic, never certification.
    coverage={'archivedPrintCount':len(result['inputs']['tape']),'archivedQuantity':trades,'dailyReportedVolume':volume,'state':'UNVERIFIED','note':'Daily volume may differ in units, scope or session; equality does not prove completeness'}
    doc={'tapeCoverage':coverage,'kind':'moex-policy-execution456','schema':1,'state':'FIXED_FX_SCENARIO_ONLY','native':p,'nativeSha256':result['packetSha256'],'policy':rev,'accountCurrency':q['accountCurrency'],'rate':str(rate),'digits':DIGITS.get(q['accountCurrency'],2),'accountCapitalMinor':capital,'buyMinor':buy,'buyFeeMinor':bf,'sellMinor':sell,'sellFeeMinor':sf,'pnlMinor':sell-buy-bf-sf,'scope':'Reviewed decision-time fixed reference; excludes actual FX execution, spread and settlement. Tape completeness unproven.','productionReady':False}
    return {'packet':doc,'packetSha256':digest(doc),'inputs':result['inputs']}
