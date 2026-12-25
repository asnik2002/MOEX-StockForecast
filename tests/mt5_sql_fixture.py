"""SQL fixture only in the isolated ephemeral PostgreSQL test cluster."""
from mt5archive import store
from mt5archive.adapter import MT5,FRAMES
from test477 import Fake,T
def test_mt5(repo):
    store.check(repo)
    a=MT5(Fake(),'fixture','Fixture','fixture-one').connect()
    store.register(repo,a)
    rid=store.start(repo,a,T,T+10,True)
    w=store.Worker(repo,a,rid)
    t,active=w.claim();assert active and t
    store.pause(repo,a.source)
    assert store.recover(repo,a.source,True)==rid
    # Exercise SQL persistence and resume without time.sleep.
    for i in range(200):
        t,active=w.claim()
        if not active:break
        assert t
        w.step(t)
    else:raise AssertionError('fixture queue did not finish')
    z=store.status(repo)
    assert z[0]['state']=='done'
    rows=store.read(repo,dict(source=a.source,symbol='EURUSD',tf='TICK'))
    assert len(rows)==2 and {r['occurrence'] for r in rows}=={1,2}
    assert len(store.read(repo,dict(source=a.source,symbol='EURUSD',tf='D1')))==1
    b=MT5(Fake(),'fixture','Fixture','fixture-two').connect();store.register(repo,b)
    assert not store.read(repo,dict(source=b.source,symbol='EURUSD',tf='TICK'))
    # Rerun same interval; append-only keys avoid duplicates.
    rid2=store.start(repo,a,T,T+10,True);w2=store.Worker(repo,a,rid2)
    for i in range(200):
        t,active=w2.claim()
        if not active:break
        assert t;w2.step(t)
    else:raise AssertionError('fixture rerun did not finish')
    assert len(store.read(repo,dict(source=a.source,symbol='EURUSD',tf='TICK')))==2
    print('PASS SQL MT5 queue/resume/dedup/source isolation')
