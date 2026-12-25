"""Actual SQL lease fencing/recovery test, only disposable PG19 cluster."""
from downloader.engine import Engine,Queue
from downloader.stability import LeaseLost,LeaseBusy
from downloader.providers import D
def test_stability(repo):
    q=Queue(repo)
    rid=q.create({'providers':['moex','alor'],'lo':1704157200000,'hi':1704157200000+D-1,'exhaustive':True})
    e=Engine(repo,{})
    try:
        e.acquire(True);assert q.status()['state']=='paused'
        old=e.q
        old.control('resume',['moex','alor'])
        mo=old.claim('moex');al=old.claim('alor')
        assert mo and al
        e.recover_one(old,'moex')
        assert [x['provider'] for x in q.status()['active']]==['alor']
        mo2=old.claim('moex');assert mo2['id']==mo['id']
        # A second process may not seize a live lease.
        other=Engine(repo,{})
        try:other.acquire(False)
        except LeaseBusy:pass
        else:raise AssertionError('second lease accepted')
        finally:other.close()
        e.lease.close();e.lease=None
        try:old.claim('moex')
        except LeaseLost:pass
        else:raise AssertionError('stale generation wrote')
        e.acquire(False)
        assert q.status()['id']==rid and q.status()['state']=='running'
        assert not q.status()['active']
        assert e.q.claim('moex')['id']==mo['id']
        e.recover_one(e.q,'moex')
        e.q.control('pause',['moex','alor']);e.q.control('abandon',['moex','alor'])
        print('PASS SQL fenced lease, provider isolation, restart preserves run and cursors')
    finally:e.close()
