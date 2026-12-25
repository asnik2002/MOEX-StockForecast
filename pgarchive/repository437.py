from repository436 import CouponAccrualRepository
from trade_preview437 import preview

class BondTradePreviewRepository(CouponAccrualRepository):
    def health(self):
        return {**super().health(),'bondTradePreview':True}

    def bond_trade_preview(self,x):
        # The recorded origin and evidence are immutable at runtime. Both lookups use the same
        # captured timestamp/publication and require exact local documents, without writes.
        return preview(x,nominal_fn=self.nominal_preview,coupon_fn=self.coupon_accrual_preview,sql=True)
