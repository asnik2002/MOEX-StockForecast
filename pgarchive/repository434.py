from repository431 import AmortizationRepository
from bonds434 import batch434,replay434
class AccruedInterestRepository(AmortizationRepository):
    # The version-13 journal is an append-only JSON record of reviewed events.
    ledger_batch_validator=staticmethod(batch434)
    ledger_replay=staticmethod(replay434)
    def health(self):
        return {**super().health(),'bondAccruedInterest':True}
