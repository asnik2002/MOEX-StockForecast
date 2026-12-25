"""Conservative next-session tape reference. Never a broker fill or order router."""
from datetime import datetime,timedelta,timezone
from decimal import Decimal,ROUND_CEILING,ROUND_FLOOR
import re
from model import need,digest
from calendar_compare442 import timestamp

def estimate(prior,later,tape,terms,ledger=None):
    need(prior['state']==later['state']=='READY','PIT blocked')
    a,b=prior['request'],later['request'];key=lambda q:{**q, 'base':{**q['base'],'originId':None,'to':None}}
    need(a['adjustment']=='raw' and key(a)==key(b) and prior['source']==later['source'],'raw same-source required')
    need(timestamp(prior['origin']['cutoff'])<timestamp(later['origin']['cutoff']),'origin order')
    r,s=prior['rows'],later['rows'];need(len(s)==len(r)+1 and all(x['date']==y['date'] for x,y in zip(r,s)),'exactly one new session required')
    day=s[-1]['date'];cal=next((c for c in later['rawReport']['calendarProof'] if c['date']==day),None)
    need(cal and cal['intervals'],'session calendar missing')
    intervals=[(timestamp(i['open']),timestamp(i['close'])) for i in cal['intervals']]
    start=min(x[0] for x in intervals);end=max(x[1] for x in intervals)
    need(timestamp(prior['origin']['cutoff'])<start<end<=timestamp(later['origin']['cutoff']),'decision after open or session unfinished')
    need(set(terms)=={'quantity','lotSize','participationBps','slippageBps','feeBps','capitalMinor','windowMinutes'},'exact terms')
    for k,lo,hi in [('quantity',1,10**8),('lotSize',1,10**6),('participationBps',1,10000),('slippageBps',0,500),('feeBps',0,500),('capitalMinor',1,10**14),('windowMinutes',1,30)]:
        need(type(terms[k]) is int and lo<=terms[k]<=hi,'invalid '+k)
    n=terms['quantity'];need(n%terms['lotSize']==0,'quantity not a multiple of reviewed lot')
    currency=prior['rawReport']['rows'][-1]['currency'];need(currency=='RUB' and all(x['currency']==currency for p in (prior,later) for x in p['rawReport']['rows']),'RUB only; no inferred currency or FX')
    need(0<len(tape)<=10000,'empty or oversized tape');seen=set();prints=[]
    for row in tape:
        v=row['trade'];need(v['id'] not in seen and digest(v)==row['sha256'],'duplicate / integrity error');seen.add(v['id'])
        need(v['board']==prior['source']['board'] and timestamp(row['knownAt'])<=timestamp(later['origin']['cutoff']) and row['publication']<=later['origin']['publication'],'trade scope or visibility mismatch')
        need(day>='2015-01-01' and re.fullmatch(r'\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?',v['time']),'unsupported MOEX time')
        at=datetime.fromisoformat(day+'T'+v['time']).replace(tzinfo=timezone(timedelta(hours=3)))
        need(any(x<=at<=y for x,y in intervals),'trade outside calendar')
        price=Decimal(str(v['price']));need(price.is_finite() and price>0 and type(v['quantity']) is int and v['quantity']>0,'trade price/quantity')
        prints.append((at,int(v['id']),row,price))
    prints.sort(key=lambda x:(x[0],x[1]));delta=timedelta(minutes=terms['windowMinutes'])
    opening=[x for x in prints if x[0]<=start+delta];closing=[x for x in prints if x[0]>=end-delta]
    need(opening and closing and opening[0][0]<closing[-1][0],'opening/closing evidence absent')
    buy,sell=opening[0],closing[-1];need(buy[1]!=sell[1],'same print')
    def side(x,isbuy):
        need(n*10000<=x[2]['trade']['quantity']*terms['participationBps'],'participation limit on reference print')
        px=x[3]*(Decimal(10000+(1 if isbuy else -1)*terms['slippageBps'])/10000)
        minor=int((px*n*100).to_integral_value(rounding=ROUND_CEILING if isbuy else ROUND_FLOOR))
        fee=(minor*terms['feeBps']+9999)//10000
        return {'trade':x[2],'at':x[0].isoformat(),'referencePrice':str(x[3]),'scenarioPrice':str(px),'grossMinor':minor,'feeMinor':fee}
    buy,sell=side(buy,True),side(sell,False);need(buy['grossMinor']+buy['feeMinor']<=terms['capitalMinor'],'insufficient cash')
    out={'kind':'moex-execution455','schema':1,'state':'REFERENCE_ONLY','currency':currency,'session':day,'isin':a['base']['isin'],'decisionOrigin':prior['origin'],'evidenceOrigin':later['origin'],'priorPacketSha256':digest(prior),'laterPacketSha256':digest(later),'tapeSha256':digest(tape),'terms':terms,'buy':buy,'sell':sell,'pnlMinor':sell['grossMinor']-buy['grossMinor']-buy['feeMinor']-sell['feeMinor'],'coverage':'Archived prints only; no proof of tape completeness, fill, order-book liquidity or actual execution','productionReady':False}
    if ledger:
        snap,ids=ledger;ev=[next((e for e in snap['events'] if e['id']==i),None) for i in ids]
        need(len(ids)==2 and len(set(ids))==2 and all(ev),'reviewed event IDs absent')
        for e,k in zip(ev,('BUY','SELL')):
            need(e['type']==k and e['isin']==out['isin'] and e['currency']==currency and e['sessionDate']==day and Decimal(e['quantity'])==n,'ledger scope/quantity mismatch')
        out['reconciliation']={'state':'OPERATOR_REVIEWED_LEDGER_NOT_BROKER_AUTHENTICATED','head':snap['head'],'origin':snap['origin'],'account':snap['account'],'snapshotSha256':digest(snap),'events':ev,'priceDifferences':[str(Decimal(e['price'])-Decimal(z['scenarioPrice'])) for e,z in zip(ev,(buy,sell))],'feeDifferences':[str(Decimal(e['fee'])-Decimal(z['feeMinor'])/100) for e,z in zip(ev,(buy,sell))]}
    return {'packet':out,'packetSha256':digest(out)}
