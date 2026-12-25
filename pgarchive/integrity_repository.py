from extended_repository import ExtendedRepository
from extended_model import record,now,uint,series_parts
from model import canonical,need
from batch418 import chunks,decide
from reference418 import reference,KINDS,isin_check
import hashlib
class IntegrityRepository(ExtendedRepository):
    def health(self):
        super().health()
        with self.connect() as c:
            need(c.execute('SELECT version FROM moex418.schema_version').fetchall()==[(3,)],'apply upgrade_418.sql first')
            r=c.execute("""SELECT has_schema_privilege(current_user,'moex418','CREATE'),
            has_table_privilege(current_user,'moex418.reference','UPDATE,DELETE,TRUNCATE'),
            has_table_privilege(current_user,'moex418.schema_version','UPDATE,DELETE,TRUNCATE')""").fetchone()
            need(not any(r),'runtime role too privileged')
        return {'version':3,'storage':'PostgreSQL','logicalPIT':True,'streamingCLI':True}
    def put_many(self,c,events,preview=False,conflict=False):
        statuses=[]
        for part in chunks(events):
            keys=[(e['ns'],e['key']) for e in part]
            need(len(set(keys))==len(keys),'duplicate batch event key')
            old=c.execute("""SELECT q.ns,q.k,e.payload_text,e.digest
              FROM jsonb_to_recordset(%s::jsonb) q(ns text,k text)
              JOIN LATERAL (SELECT payload_text,digest FROM moex417.event
                 WHERE namespace=q.ns AND logical_key=q.k ORDER BY publication DESC LIMIT 1) e ON true""",
              (canonical([{'ns':n,'k':k} for n,k in keys]),)).fetchall()
            lookup={(n,k):self.decode((raw,h)) for n,k,raw,h in old}
            rows=[]
            for e in part:
                status=decide(e,lookup.get((e['ns'],e['key'])),conflict)
                statuses.append('ready' if preview and status=='inserted' else status)
                if status=='inserted' and not preview:rows.append({k:e[k] for k in ('ns','key','series','t','raw','sha256','updated')})
            if rows:
                inserted=c.execute("""INSERT INTO moex417.event(namespace,logical_key,series,market_ms,payload_text,digest,updated_ms)
                SELECT ns,key,series,t,raw,sha256,updated FROM jsonb_to_recordset(%s::jsonb)
                AS q(ns text,key text,series text,t bigint,raw text,sha256 text,updated bigint)
                RETURNING namespace,logical_key,payload_text,digest""",(canonical(rows),)).fetchall()
                need({(n,k,raw,h) for n,k,raw,h in inserted}=={(r['ns'],r['key'],r['raw'],r['sha256']) for r in rows},'batch reconciliation failed')
        return statuses
    def market_batch(self,records):
        need(isinstance(records,list) and 1<=len(records)<=10002,'invalid snapshot batch')
        es=[record(x.get('kind'),x) for x in records];need(all(e['ns']=='snapshot' for e in es) and len({e['key'] for e in es})==len(es),'invalid snapshot observation batch')
        with self.connect() as c:
            self.lock(c);return {'results':self.put_many(c,es)}
    def trade_rows(self,c,chunk,preview=False):
        m=chunk['meta'];q=(m['provider'],m['market'],m['ticker'],chunk['session'])
        for part in chunks(chunk['rows']):
            rows=[]
            for r in part:
                raw=canonical(r);rows.append(dict(id=r['id'],board=r['board'],time=r['time'],price=r['price'],quantity=r['quantity'],raw=raw,h=hashlib.sha256(raw.encode()).hexdigest()))
            prior=c.execute("""SELECT trade_id::text,payload_text,digest FROM moex417.trade
                WHERE provider=%s AND market=%s AND ticker=%s AND session=%s AND trade_id IN
                (SELECT value::numeric FROM jsonb_array_elements_text(%s::jsonb))""",(*q,canonical([r['id'] for r in rows]))).fetchall()
            old={i:(raw,h) for i,raw,h in prior};new=[]
            for r in rows:
                if r['id'] in old:need(old[r['id']]==(r['raw'],r['h']),'conflicting trade identity')
                else:new.append(r)
            if new and not preview:
                out=c.execute("""INSERT INTO moex417.trade(provider,market,ticker,session,trade_id,board,trade_time,price,quantity,payload_text,digest)
                 SELECT %s,%s,%s,%s,id::numeric,board,time,price,quantity,raw,h
                 FROM jsonb_to_recordset(%s::jsonb) q(id text,board text,time text,price numeric,quantity bigint,raw text,h text)
                 RETURNING trade_id::text,payload_text,digest""",(*q,canonical(new))).fetchall()
                need(set(out)=={(r['id'],r['raw'],r['h']) for r in new},'trade batch reconciliation failed')
    def register_reference(self,kind,x):
        e=reference(kind,x)
        with self.connect() as c:
            self.lock(c)
            if kind!='security':
                need(c.execute('''SELECT 1 FROM moex418.reference WHERE kind='security' AND isin=%s LIMIT 1''',(e['isin'],)).fetchone(),'register security ISIN first')
            if kind=='series_link':
                p=e['payload'];s=p['seriesKey']
                found=c.execute('SELECT 1 FROM moex416.series WHERE key=%s',(s,)).fetchone() if p['seriesType']=='D1' else self.latest(c,'bulk/meta',s)
                need(found,'series not found')
                # For one source, overlapping different ISIN links are ambiguous and must be corrected explicitly.
                others=c.execute('''SELECT payload_text,digest FROM
                  (SELECT DISTINCT ON(logical_key) logical_key,payload_text,digest FROM moex418.reference
                   WHERE kind='series_link' AND logical_key<>%s ORDER BY logical_key,publication DESC) x
                  WHERE (payload_text::jsonb)->>'seriesKey'=%s AND (payload_text::jsonb)->>'seriesType'=%s
                    AND (payload_text::jsonb)->>'source'=%s''',(e['key'],s,p['seriesType'],p['source'])).fetchall()
                for raw,h in others:
                    other=self.decode((raw,h))
                    overlap=p['validFrom']<=(other.get('validTo') or '9999-12-31') and other['validFrom']<=(p.get('validTo') or '9999-12-31')
                    need(not overlap or other['isin']==e['isin'],'overlapping contradictory source ISIN link')
                # Cross-source disagreements retained, never auto-selected.
            old=c.execute('SELECT payload_text,digest FROM moex418.reference WHERE kind=%s AND logical_key=%s ORDER BY publication DESC LIMIT 1',(kind,e['key'])).fetchone()
            if old and self.decode(old)==e['payload']:return {'status':'duplicate','key':e['key']}
            pub=c.execute('INSERT INTO moex418.reference(kind,logical_key,isin,payload_text,digest) VALUES(%s,%s,%s,%s,%s) RETURNING publication',(kind,e['key'],e['isin'],e['raw'],e['sha256'])).fetchone()[0]
            return {'status':'inserted','key':e['key'],'publication':pub}
    def references(self,kind,isin=None,p=None,after='',limit=100):
        need(kind in KINDS and (isin is None or isin_check(isin)) and isinstance(after,str) and len(after)<=64 and type(limit) is int and 1<=limit<=500,'invalid reference query')
        with self.connect() as c:
            p=self.check_marker(c,p)
            # Filter ISIN after picking latest revision, not before: a corrected link cannot resurrect an old ISIN.
            rows=c.execute("""SELECT logical_key,payload_text,digest,publication FROM
                (SELECT DISTINCT ON(logical_key) logical_key,payload_text,digest,publication,isin
                 FROM moex418.reference WHERE kind=%s AND publication<=%s AND logical_key>%s
                 ORDER BY logical_key,publication DESC) x WHERE (%s::text IS NULL OR isin=%s)
                 ORDER BY logical_key LIMIT %s""",(kind,p,after,isin,isin,limit)).fetchall()
            return {'publication':p,'items':[{'key':k,'value':self.decode((raw,h)),'publication':v} for k,raw,h,v in rows],'next':rows[-1][0] if len(rows)==limit else None}
    def reference_revisions(self,kind,k,after=0,limit=100):
        import re
        need(kind in KINDS and isinstance(k,str) and re.fullmatch('[a-f0-9]{64}',k) and uint(after) and type(limit) is int and 1<=limit<=500,'invalid reference revision query')
        with self.connect() as c:
            rs=c.execute('SELECT publication,payload_text,digest FROM moex418.reference WHERE kind=%s AND logical_key=%s AND publication>%s ORDER BY publication LIMIT %s',(kind,k,after,limit)).fetchall()
            return [{'publication':p,'sha256':h,'value':self.decode((raw,h))} for p,raw,h in rs]
    def bulk_groups(self,c,groups,conflict=False):
        added=[]
        for g in groups:
            m=g['meta'];s='|'.join(str(m[k]) for k in ('id','market','engine','board','ticker','symbol','tf','native','sig'));series_parts(s)
            rows=g['rows'];need(isinstance(rows,list) and len(rows)<=20000 and [r['t'] for r in rows]==sorted(set(r['t'] for r in rows)),'unordered/duplicate bulk rows')
            old=self.latest(c,'bulk/meta',s);n=0
            n=sum(status=='inserted' for status in self.put_many(c,(record('bulk/bars',{**r,'series':s}) for r in rows),conflict=conflict))
            w=g.get('covered');ranges=list((old or {}).get('covered',[]))
            if w is not None:
                need(isinstance(w,list) and len(w)==2 and all(uint(v) for v in w) and w[0]<=w[1],'invalid covered range')
                ranges.append(w)
            merged=[]
            for a,b in sorted(ranges):
                if merged and a<=merged[-1][1]+1:merged[-1][1]=max(b,merged[-1][1])
                else:merged.append([a,b])
            starts=[v for v in [(old or {}).get('from'),rows[0]['t'] if rows else None] if v is not None]
            ends=[v for v in [(old or {}).get('to'),rows[-1]['t'] if rows else None] if v is not None]
            if rows or old or w:
                e=record('bulk/meta',{**m,'series':s,'from':min(starts) if starts else None,'to':max(ends) if ends else None,'seen':(old or {}).get('seen',0)+n,'covered':merged[-256:],'updatedAt':now(),'completedAt':now() if g.get('completed') else (old or {}).get('completedAt')})
                self.put(c,e);self.add_instrument(c,dict(provider=m['id'],instrument=m['symbol'],venue='unknown',board=m['board'],currency='unknown',unit='unknown',adjustment='unknown',timeframe=m['tf'],variant=m['sig']))
            added.append(n)
        return added
