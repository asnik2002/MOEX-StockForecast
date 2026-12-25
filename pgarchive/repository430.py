from model import need
from repository426 import VerifiedRepository
from bonds430 import batch430, replay430

class BondRepository(VerifiedRepository):
    ledger_batch_validator=staticmethod(batch430)
    ledger_replay=staticmethod(replay430)

    def health(self):
        old=super().health()
        with self.connect() as c:
            need(c.execute('SELECT version FROM moex430.schema_version').fetchall()==[(12,)],'apply upgrade_430.sql and grants_430.sql')
            r=c.execute("""SELECT has_schema_privilege(current_user,'moex430','CREATE'),
               has_table_privilege(current_user,'moex430.schema_version','INSERT,UPDATE,DELETE,TRUNCATE'),
               has_function_privilege(current_user,'moex430.valid_bond_event(jsonb)','EXECUTE')""").fetchone()
            need(r and not any(r[:2]) and r[2],'runtime role or function permissions invalid')
            need(c.execute("""SELECT 1 FROM pg_constraint
              WHERE conrelid='moex422.event'::regclass AND conname='event430_bond_shape' AND convalidated""").fetchone(),'schema 12 event constraint missing')
        return {**old,'version':12,'bondLedger':True}

    def portfolio_snapshot(self,x):
        q=super().portfolio_snapshot(x)
        return {**q,'ledgerSchema':12}
