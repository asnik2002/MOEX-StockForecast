from datetime import timezone
from model import need,canonical,digest,keymeta
from repository455 import SelectionRepository
from policy456 import envelope,validate_chain,effective
from execution456 import convert_reference
from calendar_compare442 import timestamp

class PolicyRepository(SelectionRepository):
    def health(self):
        old=super().health()
        with self.connect() as c:
            available=c.execute("SELECT to_regclass('moex456.policy_revision') IS NOT NULL").fetchone()[0]
            if not available:return {**old,'policyRegistry456':False,'policySchema':15}
            need(c.execute('SELECT version FROM moex456.schema_version').fetchall()==[(16,)],'invalid policy schema')
            r=c.execute("""SELECT has_schema_privilege(current_user,'moex456','CREATE'),
            has_table_privilege(current_user,'moex456.policy_revision','UPDATE,DELETE,TRUNCATE'),
            has_column_privilege(current_user,'moex456.policy_revision','publication','INSERT'),
            has_column_privilege(current_user,'moex456.policy_revision','recorded_at','INSERT'),
            has_table_privilege(current_user,'moex456.schema_version','INSERT,UPDATE,DELETE,TRUNCATE')""").fetchone()
            need(not any(r),'unsafe policy grants')
        return {**old,'version':16,'policyRegistry456':True,'policySchema':16}
    def _policy_rows(self,c,k,p=None,t=None):
        rr=c.execute("""SELECT payload_text,digest,revision,previous_sha,publication,recorded_at
        FROM moex456.policy_revision WHERE series_key=%s AND (%s::bigint IS NULL OR publication<=%s)
        AND (%s::timestamptz IS NULL OR recorded_at<=%s) ORDER BY revision LIMIT 10001""",(k,p,p,t,t)).fetchall()
        need(len(rr)<=10000,'policy history limit')
        rows=[]
        for raw,h,n,prev,pub,at in rr:
            e=self.decode((raw,h));need(e['seriesKey']==k and e['revision']==n and e['previousSha256']==prev,'policy index mismatch')
            rows.append({'document':e,'sha256':h,'publication':pub,'knownAt':at.astimezone(timezone.utc).isoformat()})
        validate_chain(rows);return rows
    def policy_history(self,x):
        need(set(x)=={'seriesKey','originId'},'exact policy history request');k=x['seriesKey'];keymeta(k)
        with self.connect() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            p,t=self._cutoff(c,x);rows=self._policy_rows(c,k,p,t)
        return {'seriesKey':k,'originId':x['originId'],'head':rows[-1] if rows else None,'history':rows}
    def policy_append(self,x):
        need(set(x)=={'seriesKey','expectedHead','policy'},'exact policy append request');k=x['seriesKey'];keymeta(k)
        with self.connect() as c:
            self.lock(c);rows=self._policy_rows(c,k);prev=rows[-1]['sha256'] if rows else None
            need(x['expectedHead']==prev,'stale policy head; reload and review')
            need(len(rows)<10000,'policy history limit')
            e=envelope(k,len(rows)+1,prev,x['policy']);h=digest(e)
            p,t=c.execute('INSERT INTO moex456.policy_revision(series_key,revision,previous_sha,payload_text,digest) VALUES(%s,%s,%s,%s,%s) RETURNING publication,recorded_at',(k,e['revision'],prev,canonical(e),h)).fetchone()
            return {'document':e,'sha256':h,'publication':p,'knownAt':t.astimezone(timezone.utc).isoformat()}
    def policy_pit(self,x):
        need(set(x)=={'request'},'request required');q=x['request'];b=q['base']
        r=self.policy_history({'seriesKey':b['key'],'originId':b['originId']})['head'];need(r,'no policy at decision origin')
        effective(r,q,b['to'])
        return {'policy':r,'input':self.import_pit_input(q)}
    def policy_execution(self,x):
        need(set(x)=={'execution','accountCapitalMinor'},'execution and account capital required');a=x['execution'];b=a['prior']['base']
        r=self.policy_history({'seriesKey':b['key'],'originId':b['originId']})['head'];need(r,'no policy at decision origin')
        p=effective(r,a['prior'],a['later']['base']['to'],'RUB');need(a['terms']['lotSize']==p['lotSize'],'lot differs from policy')
        # Native execution remains the 455 reference; FX is a fixed scenario, not actual settlement.
        out=self.import_execution_reference(a)
        return convert_reference(out,r,x['accountCapitalMinor'])
