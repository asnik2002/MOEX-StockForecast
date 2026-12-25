import hashlib,json
from model import canonical,digest,need
from nominal435 import publication,shape
from broker_bond438 import FIELDS,prepare,verified_document
from repository437 import BondTradePreviewRepository

class BrokerBondDraftRepository(BondTradePreviewRepository):
    def health(self):
        return {**super().health(),'brokerBondDraftPreview':True}

    def _prepare_reviewed_broker_bond(self,x):
        shape(x,FIELDS,'exact broker bond draft fields required')
        d=x['brokerDocument'];q=x['preview'];o=q['originId']
        expected=verified_document(x['account'],d);e=d['evidenceId']
        need(publication(o) and o>0,'captured origin required')
        with self.connect() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            row=c.execute('SELECT publication,captured_at FROM moex419.origin WHERE id=%s',(o,)).fetchone();need(row,'captured origin missing')
            p,cut=row
            evidence=c.execute('''SELECT provider,raw,sha256,context_text FROM moex419.evidence
               WHERE id=%s AND publication<=%s AND observed_at<=%s''',(e,p,cut)).fetchone()
            need(evidence,'broker review document not visible at captured origin')
            provider,b,h,ctx=evidence;b=bytes(b)
            need(provider=='review-document' and hashlib.sha256(b).hexdigest()==h and digest([provider,h,json.loads(ctx)])==e,'broker evidence integrity failure')
            need(b==canonical(expected).encode('utf8'),'broker execution or settlement does not match reviewed document')
        calculated=self.bond_trade_preview(q)
        return prepare(x,review=calculated,cutoff=cut.isoformat(timespec='milliseconds'))

    def broker_bond_draft(self,x):
        out=self._prepare_reviewed_broker_bond(x)
        replay=self.ledger_preview(out['batch'])
        need(replay.get('preview') is True and not replay.get('idempotent'),'events already recorded; no new draft')
        return {**out,'status':'draft-passed-ledger-preview','binding':'exact-local-reviewed-document','ledgerPreview':replay}
