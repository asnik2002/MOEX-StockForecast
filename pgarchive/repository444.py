"""Bounded, add-only MOEX D1 recovery. The server never contacts the provider."""
from model import batch,keymeta,need,day
from datetime import date,timezone
from repository443 import ArchiveReviewPlanRepository

POINT_FIELDS={'date','open','high','low','close','volume','value','trades','board'}

class ArchiveGapFillRepository(ArchiveReviewPlanRepository):
    def health(self):
        return {**super().health(),'archiveD1GapFill':True}

    def _gap_target(self,x,source='moex'):
        need(isinstance(x,dict) and set(x)=={'comparison','target'},'comparison and exact target required')
        q=x['comparison'];t=x['target']
        need(isinstance(q,dict) and q.get('originId') is None and 'originId' in q,'current archive comparison required')
        need(isinstance(t,dict) and set(t)=={'key','from','to'},'invalid gap target')
        m=keymeta(t['key'])
        need(source in ('moex','file') and m['provider']==source and m['interval']=='D1'
             and (source=='file' or m['group']=='shares'),'selected series has the wrong provider or timeframe')
        a,b=day(t['from']),day(t['to'])
        need(0<=(date.fromisoformat(b)-date.fromisoformat(a)).days<30,'fill is limited to 1–30 consecutive dates')
        need(t['key'] in (q.get('keyA'),q.get('keyB')) and isinstance(q.get('from'),str) and isinstance(q.get('to'),str)
             and q['from']<=a<=b<=q['to'],'target outside comparison window')
        report=self.archive_calendar_comparison({**q,'from':a,'to':b})
        p=report['reviewPlan'];side='A' if t['key']==q['keyA'] else 'B'
        w=next((w for w in p['windows'] if w['side']==side and w['from']==a and w['to']==b),None)
        need(w,'selected gap changed; compare again')
        # There is no trustworthy currency or adjustment label in this raw import.
        # Do not send a user to the provider for a managed or differently scoped variant.
        with self.connect() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            prior=c.execute('SELECT dimensions FROM moex416.batch WHERE series_key=%s AND dimensions IS NOT NULL LIMIT 1',(t['key'],)).fetchone()
            shape={'board':m['board'],'currency':'','unit':'unknown','adjustment':'unknown','venue':'unknown'}
            if source=='moex':
                need(not prior or prior[0]==shape,'series has reviewed or different metadata; use its reviewed import path')
            else:
                need(prior and prior[0] is not None and prior[0].get('board')==m['board'],'file series must already have saved metadata and board')
                shape=prior[0]
            need(not c.execute('SELECT 1 FROM moex425.sync_receipt WHERE series_key=%s LIMIT 1',(t['key'],)).fetchone(),
                 'managed series requires its reviewed import path')
            need(not c.execute('SELECT 1 FROM moex416.revision WHERE series_key=%s AND market_day BETWEEN %s AND %s LIMIT 1',(t['key'],a,b)).fetchone(),
                 'a stored revision already exists; compare again')
        return {'meta':m,'key':t['key'],'from':a,'to':b,'dates':[d['date'] for d in w['dates']],**({'dimensions':shape} if source=='file' else {})}

    def gap_preview(self,x):
        return {**self._gap_target(x),'kind':'moex-d1-gap-preview','written':False}

    def gap_append(self,x):
        need(isinstance(x,dict) and set(x)=={'request','rows'},'exact gap append fields required')
        rows=x['rows'];need(isinstance(rows,list) and 1<=len(rows)<=30,'1–30 returned candles required')
        with self.connect() as c:
            # Serializes with calendar/series/managed-sync writers. Nested read-only preflight
            # sees the last committed state while this transaction owns the publication lock.
            self.lock(c);target=self._gap_target(x['request'])
            m=target['meta'];k=target['key'];lo,hi=target['from'],target['to']
            need(not c.execute('SELECT 1 FROM moex416.revision WHERE series_key=%s AND market_day BETWEEN %s AND %s LIMIT 1',(k,lo,hi)).fetchone(),
                 'a stored revision already exists; compare again')
            seen=set()
            now=c.execute('SELECT clock_timestamp()').fetchone()[0].astimezone(timezone.utc)
            accepted=[]
            for v in rows:
                need(isinstance(v,dict) and set(v)==POINT_FIELDS,'exact MOEX candle fields required')
                d=v['date'];need(isinstance(d,str) and d in target['dates'] and d not in seen and v['board']==m['board'],
                                 'duplicate, out-of-scope or different-board candle')
                seen.add(d);accepted.append({**v,'retrievedAt':now.isoformat(timespec='milliseconds')})
            accepted.sort(key=lambda q:q['date'])
            # Scope/amount/identity and unchanged dimension constraints are also enforced by the common writer.
            # Currency, adjustment, venue and quote unit are not inferred from a raw ISS candle.
            q=batch({'meta':m,'window':{'from':lo,'to':hi},'rows':accepted,'at':int(now.timestamp()*1000),
                     'complete':False,'quality':{'sourceRows':len(rows),'validRows':len(accepted)}})
            receipt=self.write([q],connection=c)[0]
            need(receipt['status']=='inserted','gap no longer insertable')
        return {'kind':'moex-d1-gap-insert','written':True,'writtenDates':sorted(seen),
                'notReturned':[d for d in target['dates'] if d not in seen],'receipt':receipt}
