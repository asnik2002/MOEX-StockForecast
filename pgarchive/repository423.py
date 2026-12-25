from repository422 import PortfolioRepository
from replay423 import context,replay,compensation
from validation422 import batch,decimal,currency
from validation421 import code,stamp
from reference418 import isin_check
from review420 import sha
from model import need,canonical,digest
from datetime import timezone
def mark(x):
    need(isinstance(x,dict) and x.get('kind') in ('price','fx'),'mark kind')
    k=x['kind'];fields={'kind','currency','at','evidenceId'}|({'isin','price'} if k=='price' else {'base','rate'})
    need(set(x)==fields and currency(x['currency']) and sha(x['evidenceId']),'exact mark fields')
    if k=='price':need(isin_check(x['isin']),'invalid ISIN');decimal(x['price'],True);key=x['isin']
    else:need(currency(x['base']) and x['base']!=x['currency'],'invalid rate pair');decimal(x['rate'],True);key=x['currency']+'|'+x['base']
    return key,{**x,'at':stamp(x['at']).isoformat(timespec='milliseconds')}
class AdvancedRepository(PortfolioRepository):
    ledger_batch_validator=staticmethod(batch)
    ledger_replay=staticmethod(replay)
    def health(self):
        super().health()
        with self.connect() as c:
            need(c.execute('SELECT version FROM moex423.schema_version').fetchall()==[(8,)],'apply upgrade_423.sql')
            r=c.execute("SELECT has_schema_privilege(current_user,'moex423','CREATE'), EXISTS(SELECT 1 FROM unnest(ARRAY['account_context','replay_receipt','compensation','mark','schema_version']) t WHERE has_table_privilege(current_user,'moex423.'||t,'UPDATE,DELETE,TRUNCATE'))").fetchone();need(not any(r),'runtime role too privileged')
        return {'version':8,'storage':'PostgreSQL','logicalPIT':True,'economicReplay':True}
    def _doc(self,c,e):
        need(c.execute("SELECT 1 FROM moex419.evidence WHERE id=%s AND provider='review-document'",(e,)).fetchone(),'review document missing')
    def account_register(self,x):
        v=context(x);h=digest(v)
        with self.connect() as c:
            self.lock(c);self._doc(c,v['evidenceId'])
            c.execute('INSERT INTO moex423.account_context(account,evidence_id,payload_text,digest) VALUES(%s,%s,%s,%s) ON CONFLICT(account) DO NOTHING',(v['account'],v['evidenceId'],canonical(v),h))
            raw,old,p=c.execute('SELECT payload_text,digest,publication FROM moex423.account_context WHERE account=%s',(v['account'],)).fetchone()
            need(self.decode((raw,old))==v,'account context immutable; new account or explicit future migration required')
        return {'account':v['account'],'contextHash':h,'publication':p}
    def _context(self,c,a,p,t):
        r=c.execute('SELECT payload_text,digest FROM moex423.account_context WHERE account=%s AND publication<=%s AND observed_at<=%s',(a,p,t)).fetchone();need(r,'reviewed account context missing');return self.decode(r)
    def _cal(self,c,v,p,t):
        return self._calendar_records(c,'calendar',v['market']+'|'+v['board']+'|'+v['zone'],p,t)
    def _commit(self,x,preview=False,link=None):
        a,h,ev,i=self.ledger_batch_validator(x)
        with self.connect() as c:
            self.lock(c)
            retry=c.execute('SELECT publication,event_count FROM moex422.batch WHERE id=%s',(i,)).fetchone()
            if retry:
                r=c.execute('SELECT payload_text,digest FROM moex423.replay_receipt WHERE batch_id=%s',(i,)).fetchone();need(r,'legacy structural batch has no replay receipt; read/replay snapshot instead')
                q=self.decode(r);need(q.get('compensation')==link,'batch already exists with different compensation intent')
                return {'id':i,'publication':retry[0],'idempotent':True,'receipt':q}
            last=c.execute('SELECT id FROM moex422.batch WHERE account=%s ORDER BY publication DESC LIMIT 1',(a,)).fetchone();need((last[0] if last else None)==h,'stale ledger head; refresh before retry')
            p,t=c.execute('SELECT coalesce(max(id),0),clock_timestamp() FROM moex417.publication').fetchone()
            ctx=self._context(c,a,p,t);cal=self._cal(c,ctx,p,t)
            rows=c.execute('SELECT payload_text,digest FROM moex422.event WHERE account=%s ORDER BY happened_at,((payload_text::jsonb)->>\'sequence\')::int LIMIT 20001',(a,)).fetchall()
            need(len(rows)+len(ev)<=20000,'ledger replay limit');old=[self.decode(r) for r in rows]
            for e in ev:
                self._doc(c,e['evidenceId']);need(stamp(e['at'])<=t,'future actual event refused')
            if link is not None:
                need(len(ev)==1 and ev[0]['id']==link['inverseId'],'one inverse event required')
                orig=next((e for e in old if e['id']==link['originalId']),None);need(orig,'original event missing')
                need(not c.execute('SELECT 1 FROM moex423.compensation WHERE account=%s AND (original_id=%s OR inverse_id=%s)',(a,orig['id'],orig['id'])).fetchone(),'already compensated or inverse cannot be compensated')
                compensation(orig,ev[0])
            state=self.ledger_replay(ctx,old+ev,cal)
            q={'account':a,'batchId':i,'expectedHead':h,'calendarRevisions':[{'id':r['id'],'publication':r['publication']} for r in cal],'basisPublication':p,'state':state,'compensation':link,'scope':'operator-reviewed evidence; economic replay at commit, not broker authentication'}
            raw=canonical(q);need(len(raw.encode())<=16777216,'receipt limit')
            if preview:return {'id':i,'preview':True,'receipt':q}
            pub=c.execute('INSERT INTO moex422.batch(id,account,previous,event_count) VALUES(%s,%s,%s,%s) RETURNING publication',(i,a,h,len(ev))).fetchone()[0]
            for e in ev:c.execute('INSERT INTO moex422.event(account,event_id,batch_id,happened_at,evidence_id,payload_text,digest) VALUES(%s,%s,%s,%s,%s,%s,%s)',(a,e['id'],i,e['at'],e['evidenceId'],canonical(e),digest(e)))
            if link:c.execute('INSERT INTO moex423.compensation(account,original_id,inverse_id) VALUES(%s,%s,%s)',(a,link['originalId'],link['inverseId']))
            c.execute('INSERT INTO moex423.replay_receipt(batch_id,account,payload_text,digest) VALUES(%s,%s,%s,%s)',(i,a,raw,digest(q)))
        return {'id':i,'publication':pub,'idempotent':False,'receipt':q}
    def ledger_append(self,x):return self._commit(x)
    def ledger_preview(self,x):return self._commit(x,True)
    def ledger_compensate(self,x):
        need(set(x)=={'batch','originalId','inverseId'} and code(x['originalId']) and code(x['inverseId']) and x['originalId']!=x['inverseId'],'invalid correction links')
        return self._commit(x['batch'],link={'originalId':x['originalId'],'inverseId':x['inverseId']})
    def mark_append(self,x):
        v=x['items'];need(isinstance(v,list) and 1<=len(v)<=1000,'mark batch bounds')
        vals=[mark(r) for r in v];need(len({(r['kind'],k,r['at']) for k,r in vals})==len(vals),'duplicate mark identity in batch')
        out=[]
        with self.connect() as c:
            self.lock(c)
            for k,r in vals:
                self._doc(c,r['evidenceId']);need(c.execute('SELECT %s::timestamptz<=clock_timestamp()',(r['at'],)).fetchone()[0],'future mark')
                i=digest(r)
                c.execute('INSERT INTO moex423.mark(id,kind,logical_key,at,evidence_id,payload_text,digest) VALUES(%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(id) DO NOTHING',(i,r['kind'],k,r['at'],r['evidenceId'],canonical(r),i))
                n,raw,h=c.execute('SELECT publication,payload_text,digest FROM moex423.mark WHERE id=%s',(i,)).fetchone();need(self.decode((raw,h))==r,'mark integrity');out.append({'id':i,'publication':n})
        return {'items':out}
    def portfolio_snapshot(self,x):
        accounts=x['accounts'];oid=x['originId'];base=x['baseCurrency'];need(isinstance(accounts,list) and 1<=len(accounts)<=30 and all(code(a) for a in accounts) and len(set(accounts))==len(accounts) and type(oid) is int and oid>0 and currency(base),'invalid snapshot request')
        with self.connect() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            o=c.execute('SELECT publication,captured_at FROM moex419.origin WHERE id=%s',(oid,)).fetchone();need(o,'origin not found');p,t=o;t=t.astimezone(timezone.utc).replace(microsecond=t.microsecond//1000*1000);out=[];isins=set();size=0
            for a in accounts:
                v=self._context(c,a,p,t);cal=self._cal(c,v,p,t);isins.update(i['isin'] for i in v['instruments'])
                rows=c.execute("""SELECT e.payload_text,e.digest,b.publication,b.observed_at FROM moex422.event e JOIN moex422.batch b ON b.id=e.batch_id WHERE e.account=%s AND b.publication<=%s AND b.observed_at<=%s AND e.happened_at<=%s ORDER BY e.happened_at,((e.payload_text::jsonb)->>'sequence')::int LIMIT 20001""",(a,p,t,t)).fetchall();need(len(rows)<=20000,'ledger limit')
                ev=[{**self.decode((raw,h)),'publication':n,'knownAt':at.astimezone(timezone.utc).isoformat(timespec='milliseconds')} for raw,h,n,at in rows]
                ledger={**{k:v[k] for k in ('market','board','zone')},'instruments':[{**i,'market':v['market'],'board':v['board']} for i in v['instruments']],'calendar':cal,'events':ev}
                out.append({'id':a,'ledger':ledger});size+=len(canonical(ledger).encode());need(size<=24*1024*1024,'snapshot size')
            rr=c.execute("""SELECT payload_text,digest,publication,observed_at FROM moex423.mark WHERE publication<=%s AND observed_at<=%s AND at<=%s AND ((kind='price' AND logical_key=ANY(%s::text[])) OR (kind='fx' AND (payload_text::jsonb)->>'base'=%s)) ORDER BY publication,at LIMIT 100001""",(p,t,t,sorted(isins),base)).fetchall();need(len(rr)<=100000,'mark limit')
            prices=[];fx=[]
            for raw,h,n,at in rr:
                v=self.decode((raw,h));kind=v.pop('kind');r={**v,'publication':n,'knownAt':at.astimezone(timezone.utc).isoformat(timespec='milliseconds')};(prices if kind=='price' else fx).append(r)
            result={'origin':{'cutoff':t.isoformat(timespec='milliseconds'),'publication':p},'accounts':out,'baseCurrency':base,'marks':prices,'fx':fx};need(len(canonical(result).encode())<=24*1024*1024,'snapshot size')
        return result
