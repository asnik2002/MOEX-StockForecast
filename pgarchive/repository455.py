from datetime import timezone
from decimal import Decimal
import json
from model import need,canonical,digest
from repository454 import PITRepository
from pit454 import criteria
from execution455 import estimate

class SelectionRepository(PITRepository):
    def health(self):return {**super().health(),'executionEvidence455':True}
    def import_execution_reference(self,x):
        need(set(x) in ({'prior','later','terms'},{'prior','later','terms','ledger'}),'exact execution request')
        a,b=x['prior'],x['later'];m=criteria(a);need(criteria(b)==m and m['provider']=='moex' and m['group']=='shares' and a['base']['calendarZone']==b['base']['calendarZone']=='Europe/Moscow','MOEX shares/Moscow only')
        p=json.loads(self.import_pit_input(a)['packetText']);q=json.loads(self.import_pit_input(b)['packetText']);day=b['base']['to']
        with self.connect() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            pub,t=self._cutoff(c,b['base']);need(pub==q['origin']['publication'],'origin changed')
            rr=c.execute("""SELECT t.trade_id::text,t.trade_time,t.price::text,t.quantity,t.payload_text,t.digest,t.publication,p.recorded_at FROM moex417.trade t JOIN moex417.publication p ON p.id=t.publication WHERE t.provider='moex' AND t.market='stock/shares' AND t.ticker=%s AND t.board=%s AND t.session=%s AND t.publication<=%s AND p.recorded_at<=%s ORDER BY t.trade_id LIMIT 10001""",(m['ticker'],m['board'],day,pub,t)).fetchall()
            need(len(rr)<=10000,'tape too large')
            tape=[]
            for i,tm,px,n,raw,h,v,at in rr:
                tr=self.decode((raw,h));need(tr['id']==i and tr['time']==tm and tr['board']==m['board'] and Decimal(str(tr['price']))==Decimal(px) and tr['quantity']==n,'trade index mismatch')
                tape.append({'trade':tr,'sha256':h,'publication':v,'knownAt':at.astimezone(timezone.utc).isoformat()})
        ledger=None
        if 'ledger' in x:
            z=x['ledger'];need(set(z)=={'account','eventIds'} and isinstance(z['eventIds'],list) and len(z['eventIds'])==2,'explicit ledger IDs')
            ledger=(self.ledger_snapshot({'account':z['account'],'originId':b['base']['originId']}),z['eventIds'])
        out=estimate(p,q,tape,x['terms'],ledger)
        # Export all exact inputs to enable independent replay.
        return {**out,'inputs':{'prior':p,'later':q,'tape':tape,'ledger':ledger}}
