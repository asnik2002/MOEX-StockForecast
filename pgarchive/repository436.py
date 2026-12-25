from datetime import timezone
import hashlib,json
from coupon436 import prepare,review_period,KEYS,PERIOD
from nominal435 import shape,publication
from model import need,canonical,digest
from repository435 import BondNominalRepository

class CouponAccrualRepository(BondNominalRepository):
    def health(self):
        return {**super().health(),'bondCouponAccrualPreview':True}

    def coupon_accrual_preview(self,x):
        shape(x,KEYS|{'originId'},'exact SQL coupon-preview fields required')
        oid=x['originId'];need(publication(oid) and oid>0,'captured origin required')
        raw=x['periods'];need(isinstance(raw,list) and 1<=len(raw)<=200,'1–200 coupon revisions required')
        docs={}
        for raw_period in raw:
            data=review_period(raw_period);eid=raw_period['evidenceId']
            need(eid not in docs,'duplicate evidence ID');docs[eid]=(data,raw_period)
        with self.connect() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            row=c.execute('SELECT publication,captured_at FROM moex419.origin WHERE id=%s',(oid,)).fetchone();need(row,'captured origin missing')
            p,cut=row
            records=c.execute("""SELECT id,provider,raw,sha256,context_text,publication,observed_at FROM moex419.evidence
                    WHERE id=ANY(%s::text[]) AND publication<=%s AND observed_at<=%s""",(list(docs),p,cut)).fetchall()
            visible=[]
            for eid,provider,blob,h,ctx,n,seen in records:
                b=bytes(blob);expected,item=docs[eid]
                need(provider=='review-document' and hashlib.sha256(b).hexdigest()==h and digest([provider,h,json.loads(ctx)])==eid,'coupon evidence integrity failure')
                need(b==canonical(expected).encode('utf8'),'coupon schedule does not match reviewed document')
                visible.append({**item,'knownAt':seen.astimezone(timezone.utc).isoformat(timespec='milliseconds'),'publication':n})
            need(visible,'no reviewed coupon document visible at this origin')
            o={'cutoff':cut.astimezone(timezone.utc).isoformat(timespec='milliseconds'),'publication':p}
            return prepare({**{k:x[k] for k in KEYS-{'periods'}},'origin':o,'periods':visible},binding='exact-local-reviewed-document')
