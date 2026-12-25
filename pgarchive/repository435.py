from datetime import timezone
import hashlib,json
from model import need,canonical,digest
from repository434 import AccruedInterestRepository
from nominal435 import prepare,reviewed_document,shape,KEYS,TERM,publication

class BondNominalRepository(AccruedInterestRepository):
    def health(self):
        return {**super().health(),'bondNominalPreview':True}

    def nominal_preview(self,x):
        shape(x,KEYS|{'originId'},'exact SQL quote fields required')
        need(publication(x['originId']) and x['originId']>0,'captured origin required')
        ts=x['terms'];need(isinstance(ts,list) and 1<=len(ts)<=200,'1–200 nominal revisions required')
        docs={}
        for t in ts:
            d=reviewed_document(t)
            eid=t['evidenceId'];need(eid not in docs,'duplicate evidence ID')
            docs[eid]=d
        with self.connect() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            row=c.execute('SELECT publication,captured_at FROM moex419.origin WHERE id=%s',(x['originId'],)).fetchone()
            need(row,'captured origin missing')
            p,observed_cut=row;cut=observed_cut.astimezone(timezone.utc)
            raw=c.execute("""SELECT id,provider,raw,sha256,context_text,publication,observed_at
                FROM moex419.evidence WHERE id=ANY(%s::text[]) AND publication<=%s AND observed_at<=%s""",
                (list(docs),p,observed_cut)).fetchall()
            terms=[]
            for eid,provider,blob,h,context,n,seen in raw:
                b=bytes(blob);need(provider=='review-document' and hashlib.sha256(b).hexdigest()==h and digest([provider,h,json.loads(context)])==eid,'nominal evidence integrity failure')
                need(b==canonical(docs[eid]).encode('utf8'),'nominal does not match reviewed document')
                entry=next(t for t in ts if t['evidenceId']==eid)
                terms.append({**entry,'knownAt':seen.astimezone(timezone.utc).isoformat(timespec='milliseconds'),'publication':n})
            need(terms,'no reviewed nominal document visible at this origin')
            return prepare({**{k:x[k] for k in KEYS-{'terms'}},'terms':terms,'origin':{'cutoff':cut.isoformat(timespec='milliseconds'),'publication':p}},binding='exact-local-reviewed-document')
