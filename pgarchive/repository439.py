from broker_batch439 import prepare_batch
from repository438 import BrokerBondDraftRepository

class BrokerBondBatchRepository(BrokerBondDraftRepository):
    def health(self):
        return {**super().health(),'brokerBondBatchPreview':True}

    def broker_bond_batch(self,x):
        return prepare_batch(x,prepare_one=self._prepare_reviewed_broker_bond,check=self.ledger_preview)
