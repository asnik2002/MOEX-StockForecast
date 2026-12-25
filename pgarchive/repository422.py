from repository421 import ExecutionRepository
from validation422 import batch,session422,notice
from validation421 import code
from model import need,canonical,digest
from datetime import timezone
class PortfolioRepository(ExecutionRepository):
    calendar_validator=staticmethod(session422)
    def health(self):
        super().health()
        with self.connect() as c:
            need(c.execute('SELECT version FROM moex422.schema_version').fetchall()==[(7,)],'apply upgrade_422.sql')
            r=c.execute("SELECT has_schema_privilege(current_user,'moex422','CREATE'), EXISTS(SELECT 1 FROM unnest(ARRAY['event','batch','notice','schema_version']) t WHERE has_table_privilege(current_user,'moex422.'||t,'UPDATE,DELETE,TRUNCATE'))").fetchone()
            need(not any(r),'runtime role too privileged')
        return {'version':7,'storage':'PostgreSQL','logicalPIT':True,'executionCalendar':True,'portfolioJournal':True}
    def ledger_append(self,x):
        a,h,events,i=batch(x)
        with self.connect() as c:
            self.lock(c)
            retry=c.execute('SELECT publication,event_count FROM moex422.batch WHERE id=%s',(i,)).fetchone()
            if retry:
                need(retry[1]==len(events),'batch count mismatch')
                return {'id':i,'publication':retry[0],'eventCount':retry[1],'idempotent':True}
            last=c.execute('SELECT id FROM moex422.batch WHERE account=%s ORDER BY publication DESC LIMIT 1',(a,)).fetchone()
            need((last[0] if last else None)==h,'stale ledger head; refresh before retry')
            for e in events:
                need(c.execute("SELECT 1 FROM moex419.evidence WHERE id=%s AND provider='review-document'",(e['evidenceId'],)).fetchone(),'review document missing')
                need(c.execute('SELECT %s::timestamptz<=clock_timestamp()',(e['at'],)).fetchone()[0],'future actual event refused')
                need(not c.execute('SELECT 1 FROM moex422.event WHERE account=%s AND event_id=%s',(a,e['id'])).fetchone(),'event ID already exists')
                need(not c.execute("SELECT 1 FROM moex422.event WHERE account=%s AND happened_at=%s AND (payload_text::jsonb)->>'sequence'=%s",(a,e['at'],str(e['sequence']))).fetchone(),'event order collision')
            p=c.execute('INSERT INTO moex422.batch(id,account,previous,event_count) VALUES(%s,%s,%s,%s) RETURNING publication',(i,a,h,len(events))).fetchone()[0]
            for e in events:c.execute('INSERT INTO moex422.event(account,event_id,batch_id,happened_at,evidence_id,payload_text,digest) VALUES(%s,%s,%s,%s,%s,%s,%s)',(a,e['id'],i,e['at'],e['evidenceId'],canonical(e),digest(e)))
        return {'id':i,'publication':p,'eventCount':len(events),'idempotent':False,'trust':'operator evidence; structural validation; economic replay required'}
    def ledger_snapshot(self,x):
        a=x['account'];oid=x['originId'];need(code(a) and type(oid) is int and oid>0,'account + captured origin required')
        with self.connect() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            o=c.execute('SELECT publication,captured_at FROM moex419.origin WHERE id=%s',(oid,)).fetchone();need(o,'origin missing');p,t=o;t=t.astimezone(timezone.utc).replace(microsecond=t.microsecond//1000*1000)
            head=c.execute('SELECT id FROM moex422.batch WHERE account=%s AND publication<=%s AND observed_at<=%s ORDER BY publication DESC LIMIT 1',(a,p,t)).fetchone()
            rows=c.execute("""SELECT e.payload_text,e.digest,b.publication,b.observed_at FROM moex422.event e JOIN moex422.batch b ON b.id=e.batch_id WHERE e.account=%s AND b.publication<=%s AND b.observed_at<=%s AND e.happened_at<=%s ORDER BY e.happened_at,((e.payload_text::jsonb)->>'sequence')::int LIMIT 20001""",(a,p,t,t)).fetchall()
            need(len(rows)<=20000,'snapshot too large')
            events=[{**self.decode((raw,h)),'publication':n,'knownAt':at.astimezone(timezone.utc).isoformat(timespec='milliseconds')} for raw,h,n,at in rows]
            need(len(canonical(events).encode())<=24*1024*1024,'snapshot size')
        return {'account':a,'origin':{'publication':p,'cutoff':t.isoformat(timespec='milliseconds')},'head':head[0] if head else None,'events':events}

    def notice_append(self,x):
        vals=x['items'];need(isinstance(vals,list) and 1<=len(vals)<=1000,'notice batch limit')
        vals=[notice(v) for v in vals];need(len({(v['market'],v['date']) for v in vals})==len(vals),'one revision per date per batch')
        out=[]
        with self.connect() as c:
            self.lock(c)
            for v in vals:
                need(c.execute("SELECT 1 FROM moex419.evidence WHERE id=%s AND provider='review-document'",(v['evidenceId'],)).fetchone(),'review document required')
                need(c.execute('SELECT %s::timestamptz<=clock_timestamp()',(v['publishedAt'],)).fetchone()[0],'future publication refused')
                i=digest(v)
                c.execute('INSERT INTO moex422.notice(id,market,civil_day,evidence_id,payload_text,digest) VALUES(%s,%s,%s,%s,%s,%s) ON CONFLICT(id) DO NOTHING',(i,v['market'],v['date'],v['evidenceId'],canonical(v),i))
                n,raw,h=c.execute('SELECT publication,payload_text,digest FROM moex422.notice WHERE id=%s',(i,)).fetchone();need(self.decode((raw,h))==v,'notice integrity');out.append({'id':i,'publication':n})
        return {'items':out,'coverage':'partial notices, not board calendar'}
    def notice_snapshot(self,x):
        oid=x['originId'];m=x['market'];need(type(oid) is int and oid>0 and code(m),'captured origin and market required')
        with self.connect() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            o=c.execute('SELECT publication,captured_at FROM moex419.origin WHERE id=%s',(oid,)).fetchone();need(o,'origin not found');p,t=o;t=t.astimezone(timezone.utc).replace(microsecond=t.microsecond//1000*1000)
            rows=c.execute("SELECT payload_text,digest,publication,observed_at FROM moex422.notice WHERE market=%s AND publication<=%s AND observed_at<=%s ORDER BY publication,civil_day LIMIT 30001",(m,p,t)).fetchall()
            need(len(rows)<=30000,'notice limit');out=[{**self.decode((raw,h)),'publication':n,'knownAt':at.astimezone(timezone.utc).isoformat(timespec='milliseconds')} for raw,h,n,at in rows];need(len(canonical(out).encode())<=24*1024*1024,'notice response size')
        return {'notices':out,'origin':{'publication':p,'cutoff':t.isoformat(timespec='milliseconds')},'coverage':'partial market notice archive'}
