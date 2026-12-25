"""Synthetic HTTP and SQL latency benchmark; no network and no real database."""
import sys,time,threading,queue,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_parallel480 import Repo,page
from downloader.parallel import Pacer,commit_pages
from contextlib import contextmanager
N=48
HTTP=.08
SQL=.045
FLOOR=.025
BATCH=4
class SlowRepo(Repo):
    @contextmanager
    def connect(self):
        with super().connect() as c:
            yield c
            time.sleep(SQL)
def trial(workers):
    r=SlowRepo(range(N))
    pacer=Pacer(FLOOR,workers)
    tasks=queue.Queue()
    for i in range(N):tasks.put(i)
    pending=queue.Queue(8)
    t0=time.monotonic()
    def fetch():
        while True:
            try:i=tasks.get_nowait()
            except queue.Empty:return
            pacer.enter();time.sleep(HTTP);pacer.leave()
            if workers==1:commit_pages(r,[page(i)])
            else:pending.put(page(i))
    threads=[threading.Thread(target=fetch) for _ in range(workers)]
    for t in threads:t.start()
    if workers>1:
        completed=0
        while completed<N:
            batch=[pending.get()]
            while len(batch)<BATCH:
                try:batch.append(pending.get(timeout=.03))
                except queue.Empty:break
            completed+=commit_pages(r,batch)
    for t in threads:t.join()
    assert sorted(r.events)==list(range(N))
    return dict(workers=workers,seconds=round(time.monotonic()-t0,3),commits=r.commits,pages=N)
if __name__=='__main__':
    classic=trial(1);parallel=trial(2)
    print(json.dumps(dict(model='synthetic; not PostgreSQL or provider throughput',pages=N,http_seconds=HTTP,sql_commit_seconds=SQL,min_request_start_spacing=FLOOR,classic=classic,parallel=parallel,ratio=round(classic['seconds']/parallel['seconds'],2)),indent=2))
