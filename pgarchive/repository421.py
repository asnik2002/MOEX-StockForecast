from repository420 import ModelRepository
from reference418 import isin_check
from model import need,canonical,digest,keymeta,row
from validation421 import session,order,code
from review420 import resolve
from datetime import timezone,timedelta
class ExecutionRepository(ModelRepository):
    calendar_validator=staticmethod(session)
    def health(self):
        super().health()
        with self.connect() as c:
            need(c.execute('SELECT version FROM moex421.schema_version').fetchall()==[(6,)],'apply upgrade_421.sql')
            r=c.execute("""SELECT has_schema_privilege(current_user,'moex421','CREATE'), EXISTS(SELECT 1 FROM unnest(ARRAY['record','schema_version']) t WHERE has_table_privilege(current_user,'moex421.'||t,'UPDATE,DELETE,TRUNCATE'))""").fetchone()
            need(not any(r),'runtime role too privileged')
        return {'version':6,'storage':'PostgreSQL','logicalPIT':True,'executionCalendar':True}
    def execution_register(self,x):
        kind=x['kind'];need(kind in ('calendar','order'),'invalid record kind')
        items=x['items'];need(isinstance(items,list) and 1<=len(items)<=1000,'1–1000 record batch')
        vals=[(self.calendar_validator if kind=='calendar' else order)(r) for r in items];out=[];keys=set()
        with self.connect() as c:
            self.lock(c)
            for v in vals:
                scope=v['market']+'|'+v['board']+'|'+v['zone'] if kind=='calendar' else v['isin']
                k=v['date'];need((scope,k) not in keys,'duplicate scope/date in batch');keys.add((scope,k))
                ev=c.execute('SELECT provider FROM moex419.evidence WHERE id=%s',(v['evidenceId'],)).fetchone();need(ev and ev[0]=='review-document','review-document required')
                if kind=='order':
                    for m in v['members']:
                        r=c.execute('SELECT payload_text,digest FROM moex419.action WHERE logical_key=%s AND publication=%s AND isin=%s',(m['key'],m['publication'],v['isin'])).fetchone()
                        need(r,'referenced action revision missing');a=self.decode(r)['action'];need(a['effectiveDate']==k and a['status']=='confirmed','order member mismatch')
                i=digest([kind,scope,k,v]);raw=canonical(v)
                # Identical payload at same key is idempotent; reactivation requires new evidence.
                c.execute('INSERT INTO moex421.record(id,kind,scope,logical_key,evidence_id,payload_text,digest) VALUES(%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(id) DO NOTHING',(i,kind,scope,k,v['evidenceId'],raw,digest(v)))
                p,r,h=c.execute('SELECT publication,payload_text,digest FROM moex421.record WHERE id=%s',(i,)).fetchone();need(self.decode((r,h))==v,'record integrity');out.append({'id':i,'publication':p})
        return {'items':out,'trust':'operator-reviewed evidence, not authenticated'}
    def _calendar_records(self,c,kind,scope,p,t):
        q=c.execute("""SELECT id,publication,observed_at,payload_text,digest FROM
         (SELECT DISTINCT ON(logical_key) id,publication,observed_at,payload_text,digest,logical_key FROM moex421.record
         WHERE kind=%s AND scope=%s AND publication<=%s AND observed_at<=%s ORDER BY logical_key,publication DESC) s ORDER BY logical_key LIMIT 30001""",(kind,scope,p,t)).fetchall()
        need(len(q)<=30000,'calendar/order record limit')
        # Truncate observed timestamps down only for client transfer; origin rounded down below;
        # SQL already checked exact visibility. Do not create backdated origins.
        return [{**self.decode((raw,h)),'id':i,'publication':n,'knownAt':at.astimezone(timezone.utc).isoformat(timespec='milliseconds')} for i,n,at,raw,h in q]
    def execution_snapshots(self,x):
        k=x['seriesKey'];meta=keymeta(k);isin=x['isin'];ids=x['originIds'];m=x['market'];b=x['board'];z=x['zone']
        need(isin_check(isin) and x['mode'] in ('raw','split','total-return') and code(m) and code(b) and z in ('Europe/Moscow','UTC') and meta['group']==m and meta['board']==b,'identity mismatch')
        need(isinstance(ids,list) and 1<=len(ids)<=15 and all(type(i) is int and i>0 for i in ids) and ids==sorted(set(ids)),'invalid origins')
        out=[];size=0
        with self.connect() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            for i in ids:
                o=c.execute('SELECT publication,captured_at FROM moex419.origin WHERE id=%s',(i,)).fetchone();need(o,'origin not found');p,t=o;t=t.astimezone(timezone.utc)
                # Conservative millisecond cutoff compatible with JS; discard observations in truncated tail.
                t=t.replace(microsecond=t.microsecond//1000*1000)
                cal=self._calendar_records(c,'calendar',m+'|'+b+'|'+z,p,t);orders=self._calendar_records(c,'order',isin,p,t)
                links=c.execute("""SELECT payload_text,digest FROM (SELECT DISTINCT ON(logical_key) logical_key,payload_text,digest FROM moex418.reference WHERE kind='series_link' AND publication<=%s ORDER BY logical_key,publication DESC) q WHERE (payload_text::jsonb)->>'seriesKey'=%s""",(p,k)).fetchall()
                links=[self.decode(q) for q in links];need(links,'PIT instrument link missing')
                dd=(t+timedelta(hours=3 if z=='Europe/Moscow' else 0)).date()
                rr=c.execute("""SELECT DISTINCT ON(r.market_day) r.payload,r.row_hash,b.known_at,b.publication,b.migration,b.confirmed FROM moex416.revision r JOIN moex416.batch b ON b.id=r.batch_id
                WHERE r.series_key=%s AND b.publication<=%s AND b.known_at<=%s AND r.market_day<=%s AND r.retrieved_at<=%s ORDER BY r.market_day,b.publication DESC,r.batch_id DESC LIMIT 20001""",(k,p,t,dd,t)).fetchall()
                need(0<len(rr)<=20000,'raw row limit')
                rows=[]
                for r,h,at,n,mig,confirmed in rr:
                    need(digest(row(r,meta))==h,'row checksum');need({l['isin'] for l in links if l['validFrom']<=r['date']<=(l.get('validTo') or '9999-12-31')}=={isin},'ambiguous ISIN')
                    # confirmed batch is not a guarantee of final candle; client additionally requires after session close.
                    rows.append({**r,'isin':isin,'seriesKey':k,'knownAt':at.astimezone(timezone.utc).isoformat(timespec='milliseconds'),'publication':n,'migration':mig,'final':confirmed})
                aa=c.execute("""SELECT DISTINCT ON(logical_key) payload_text,digest,publication,observed_at FROM moex419.action WHERE isin=%s AND publication<=%s AND observed_at<=%s ORDER BY logical_key,publication DESC LIMIT 5001""",(isin,p,t)).fetchall();need(len(aa)<=5000,'action count limit')
                actions=[{**self.decode((raw,h)),'publication':n,'knownAt':at.astimezone(timezone.utc).isoformat(timespec='milliseconds')} for raw,h,n,at in aa]
                actions,_=resolve(actions,self._reviews(c,'reconciliation',isin,p),t.isoformat(),p)
                result={'x':dict(isin=isin,seriesKey=k,mode=x['mode'],market=m,board=b,zone=z,calendar=cal,rows=rows,actions=actions,orderReviews=orders,trust='SQL origin; operator calendar evidence; final inferred from confirmed batch and close check'),'o':dict(cutoff=t.isoformat(timespec='milliseconds'),publication=p)}
                size+=len(canonical(result).encode());need(size<=24*1024*1024,'response limit');out.append(result)
        return {'items':out}
