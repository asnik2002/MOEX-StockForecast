from model import need,canonical
from repository430 import BondRepository
from bonds431 import batch431,replay431

class AmortizationRepository(BondRepository):
    ledger_batch_validator=staticmethod(batch431)
    ledger_replay=staticmethod(replay431)

    def health(self):
        old=super().health()
        with self.connect() as c:
            need(c.execute('SELECT version FROM moex431.schema_version').fetchall()==[(13,)],'apply upgrade_431.sql and grants_431.sql')
            r=c.execute("""SELECT has_schema_privilege(current_user,'moex431','CREATE'),
              has_table_privilege(current_user,'moex431.schema_version','INSERT,UPDATE,DELETE,TRUNCATE'),
              has_function_privilege(current_user,'moex431.valid_amortization(jsonb)','EXECUTE')""").fetchone()
            need(r and not any(r[:2]) and r[2],'runtime role or function permissions invalid')
            need(c.execute("""SELECT 1 FROM pg_constraint WHERE conrelid='moex422.event'::regclass
              AND conname='event431_amortization_shape' AND convalidated""").fetchone(),'schema 13 event constraint missing')
        return {**old,'version':13,'bondAmortization':True}

    def portfolio_snapshot(self,x):
        q={**super().portfolio_snapshot(x),'ledgerSchema':13}
        need(len(canonical(q).encode())<=24*1024*1024,'snapshot limit')
        return q
