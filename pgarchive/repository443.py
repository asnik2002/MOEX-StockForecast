from recovery_plan443 import plan
from repository442 import CalendarArchiveRepository

class ArchiveReviewPlanRepository(CalendarArchiveRepository):
    def health(self):
        return {**super().health(),'archiveD1ReviewPlan':True}

    def archive_calendar_comparison(self,x):
        result=super().archive_calendar_comparison(x)
        return {**result,'reviewPlan':plan(result,{'A':x['keyA'],'B':x['keyB']})}
