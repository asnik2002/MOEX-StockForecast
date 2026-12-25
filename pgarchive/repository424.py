from repository423 import AdvancedRepository
from replay423 import context,replay,dec
from source424 import packet
from validation421 import code
from validation422 import currency
from review420 import sha
from model import need,canonical,digest
from datetime import timezone
def additive(old,new):
    old,new=context(old),context(new)
    need(all(old[k]==new[k] for k in ('account','market','board','zone')),'account scope immutable')
    aa={i['isin']:i for i in old['instruments']};bb={i['isin']:i for i in new['instruments']}
    need(set(aa)<set(bb) and all(bb[k]==v for k,v in aa.items()),'only strictly additive instruments; no historical currency/lot changes')
    return new
def tax(x):
    need(set(x)=={'account','entitlementId','currency','gross','amount','evidenceId','expectedPrevious'} and code(x['account']) and code(x['entitlementId']) and currency(x['currency']) and sha(x['evidenceId']) and (x['expectedPrevious'] is None or sha(x['expectedPrevious'])),'tax fields')
    need(dec(x['amount'])<=dec(x['gross']) and dec(x['gross'])>0,'tax exceeds gross')
    return x
def tax_matches(x,e):
    need(e and e.get('type','DIVIDEND_ENTITLEMENT')=='DIVIDEND_ENTITLEMENT' and e['currency']==x['currency'] and dec(e['gross'])==dec(x['gross']),'unpaid entitlement/currency/gross mismatch')
class QualityRepository(AdvancedRepository):
    def health(self):
        super().health()
        with self.connect() as c:
            need(c.execute('SELECT version FROM moex424.schema_version').fetchall()==[(9,)],'apply upgrade_424.sql')
            r=c.execute("SELECT has_schema_privilege(current_user,'moex424','CREATE'), EXISTS(SELECT 1 FROM unnest(ARRAY['source_packet','context_revision','expected_tax','schema_version']) t WHERE has_table_privilege(current_user,'moex424.'||t,'UPDATE,DELETE,TRUNCATE'))").fetchone();need(not any(r),'runtime role too privileged')
        return {'version':9,'storage':'PostgreSQL','logicalPIT':True,'economicReplay':True,'sourcePackets':True}
    def _context(self,c,a,p,t):
        r=c.execute('SELECT payload_text,digest FROM moex424.context_revision WHERE account=%s AND publication<=%s AND observed_at<=%s ORDER BY publication DESC LIMIT 1',(a,p,t)).fetchone()
        return self.decode(r) if r else super()._context(c,a,p,t)
    def context_revise(self,x):
        need(set(x)=={'context','expectedPrevious'} and sha(x['expectedPrevious']),'context head required');v=context(x['context']);i=digest(v);a=v['account']
        with self.connect() as c:
            self.lock(c);self._doc(c,v['evidenceId'])
            r=c.execute('SELECT previous,publication,payload_text,digest FROM moex424.context_revision WHERE account=%s AND id=%s',(a,i)).fetchone()
            if r:
                need(r[0]==x['expectedPrevious'] and self.decode(r[2:])==v,'context retry mismatch');return {'contextHash':i,'publication':r[1],'idempotent':True}
            p,t=c.execute('SELECT coalesce(max(id),0),clock_timestamp() FROM moex417.publication').fetchone()
            prev=self._context(c,a,p,t);need(digest(prev)==x['expectedPrevious'],'stale context head');additive(prev,v)
            n=c.execute('INSERT INTO moex424.context_revision(account,id,previous,evidence_id,payload_text,digest) VALUES(%s,%s,%s,%s,%s,%s) RETURNING publication',(a,i,x['expectedPrevious'],v['evidenceId'],canonical(v),i)).fetchone()[0]
        return {'contextHash':i,'publication':n,'idempotent':False}
    def source_import(self,x):
        need(set(x)=={'packet','preview','expectedId'} and type(x['preview']) is bool,'explicit preview')
        raw,i,q=packet(x['packet'])
        if x['preview']:return {'id':i,'preview':True,'rows':q['rows'],'trust':'structural preview only'}
        need(x['expectedId']==i,'source preview hash mismatch')
        with self.connect() as c:
            self.lock(c);self._doc(c,q['reviewEvidenceId'])
            c.execute('INSERT INTO moex424.source_packet(id,provider,evidence_id,raw,raw_hash,payload_text,digest) VALUES(%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(id) DO NOTHING',(i,q['provider'],q['reviewEvidenceId'],raw,q['rawHash'],canonical(q),i))
            # Calendar normalization and publication in the existing execution registry
            # are atomic with raw source storage. Existing identical revisions are retries.
            if q['provider']=='reviewed-calendar':
                vals=[self.calendar_validator(v) for v in q['rows']]
                records=[]
                for v in vals:
                    scope=v['market']+'|'+v['board']+'|'+v['zone'];k=v['date'];rid=digest(['calendar',scope,k,v])
                    records.append((rid,'calendar',scope,k,v['evidenceId'],canonical(v),digest(v)))
                with c.cursor() as cur:
                    cur.executemany('INSERT INTO moex421.record(id,kind,scope,logical_key,evidence_id,payload_text,digest) VALUES(%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(id) DO NOTHING',records)
            p,r,h,b=c.execute('SELECT publication,payload_text,digest,raw FROM moex424.source_packet WHERE id=%s',(i,)).fetchone();need(self.decode((r,h))==q and bytes(b)==raw,'packet integrity')
        return {'id':i,'publication':p,'preview':False}
    def source_snapshot(self,x):
        ids=x['ids'];oid=x['originId'];need(set(x)=={'ids','originId'} and isinstance(ids,list) and 1<=len(ids)<=30 and all(sha(i) for i in ids) and len(set(ids))==len(ids) and type(oid) is int and oid>0,'source snapshot scope')
        with self.connect() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            o=c.execute('SELECT publication,captured_at FROM moex419.origin WHERE id=%s',(oid,)).fetchone();need(o,'origin missing');p,t=o;t=t.astimezone(timezone.utc).replace(microsecond=t.microsecond//1000*1000)
            rr=c.execute('SELECT id,payload_text,digest,publication,observed_at FROM moex424.source_packet WHERE id=ANY(%s::text[]) AND publication<=%s AND observed_at<=%s ORDER BY publication',(ids,p,t)).fetchall();need(len(rr)==len(ids),'packet unavailable at origin')
            out=[];size=0
            for i,raw,h,n,at in rr:
                q=self.decode((raw,h));size+=len(raw.encode());need(size<=24*1024*1024,'snapshot limit')
                out.append({**q,'id':i,'publication':n,'knownAt':at.astimezone(timezone.utc).isoformat(timespec='milliseconds')})
        return {'origin':{'publication':p,'cutoff':t.isoformat(timespec='milliseconds')},'packets':out}
    def tax_append(self,x):
        v=tax(x);i=digest(v);a=v['account'];e=v['entitlementId']
        with self.connect() as c:
            self.lock(c);self._doc(c,v['evidenceId'])
            r=c.execute('SELECT publication,payload_text,digest FROM moex424.expected_tax WHERE id=%s',(i,)).fetchone()
            if r:
                need(self.decode(r[1:])==v,'tax retry integrity');return {'id':i,'publication':r[0],'idempotent':True}
            prev=c.execute('SELECT id FROM moex424.expected_tax WHERE account=%s AND entitlement_id=%s ORDER BY publication DESC LIMIT 1',(a,e)).fetchone();need((prev[0] if prev else None)==v['expectedPrevious'],'stale tax head')
            p,t=c.execute('SELECT coalesce(max(id),0),clock_timestamp() FROM moex417.publication').fetchone()
            ctx=self._context(c,a,p,t);cal=self._cal(c,ctx,p,t)
            rows=c.execute('SELECT payload_text,digest FROM moex422.event WHERE account=%s ORDER BY happened_at LIMIT 20001',(a,)).fetchall();need(len(rows)<=20000,'ledger limit')
            state=self.ledger_replay(ctx,[self.decode(r) for r in rows],cal);tax_matches(v,next((z for z in state['entitlements'] if z['id']==e),None))
            n=c.execute('INSERT INTO moex424.expected_tax(id,account,entitlement_id,evidence_id,payload_text,digest) VALUES(%s,%s,%s,%s,%s,%s) RETURNING publication',(i,a,e,v['evidenceId'],canonical(v),i)).fetchone()[0]
        return {'id':i,'publication':n,'idempotent':False}
    def portfolio_snapshot(self,x):
        need(set(x)=={'accounts','originId','baseCurrency'} or set(x)=={'accounts','originId','baseCurrency','maxAgeHours'},'SQL snapshot fields (taxes from DB only)')
        q=super().portfolio_snapshot(x);p=q['origin']['publication'];t=q['origin']['cutoff']
        with self.connect() as c:
            rr=c.execute('SELECT DISTINCT ON(account,entitlement_id) payload_text,digest,publication,observed_at FROM moex424.expected_tax WHERE account=ANY(%s::text[]) AND publication<=%s AND observed_at<=%s::timestamptz ORDER BY account,entitlement_id,publication DESC LIMIT 20001',(x['accounts'],p,t)).fetchall();need(len(rr)<=20000,'tax limit')
            q['expectedTaxes']=[{**self.decode((raw,h)),'publication':n,'knownAt':at.astimezone(timezone.utc).isoformat(timespec='milliseconds')} for raw,h,n,at in rr]
        need(len(canonical(q).encode())<=24*1024*1024,'snapshot limit')
        return q
