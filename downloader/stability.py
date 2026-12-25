"""HF1 crash diagnostics, lease fencing and rate measurements. No schema changes."""
from contextlib import contextmanager
from collections import deque
from pathlib import Path
import logging,logging.handlers,re,time,traceback,threading

class LeaseLost(RuntimeError):pass
class LeaseBusy(RuntimeError):pass

def sqlstate(e):
    s=getattr(e,'sqlstate',None)
    return s if isinstance(s,str) and re.fullmatch('[A-Z0-9]{5}',s) else None

def transient(e):
    s=sqlstate(e)
    # Connection, serialization, deadlock, query/lock timeout, server restarting.
    if s:return s.startswith('08') or s in ('40001','40P01','57014','55P03','57P01','57P02','57P03','53300')
    return type(e).__name__ in ('OperationalError','InterfaceError','ConnectionError','TimeoutError','ConnectionResetError','ConnectionTimeout','PoolTimeout')

def describe(e):
    tb=traceback.extract_tb(e.__traceback__)
    return {'error_type':type(e).__name__,'sqlstate':sqlstate(e),'stack':[f'{Path(f.filename).name}:{f.lineno}:{f.name}' for f in tb], 'location':f'{Path(tb[-1].filename).name}:{tb[-1].lineno}' if tb else None}

def logger():
    log=logging.getLogger('moex477hf2')
    if not log.handlers:
        log.setLevel(logging.INFO);log.propagate=False
        try:
            folder=Path(__file__).resolve().parents[1]/'logs';folder.mkdir(exist_ok=True)
            h=logging.handlers.RotatingFileHandler(folder/'engine_hf2.log',maxBytes=2*1024*1024,backupCount=4,encoding='utf-8')
            h.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(message)s'));log.addHandler(h)
        except OSError:
            pass
        h=logging.StreamHandler();h.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(message)s'));log.addHandler(h)
    return log

class FencedRepository:
    """Each queue transaction verifies the exact advisory-lock owner.
    A new generation drains old transactions under an exclusive barrier before recovery."""
    def __init__(self,base,identity):self.base=base;self.identity=identity
    def __getattr__(self,key):return getattr(self.base,key)
    @contextmanager
    def connect(self):
        with self.base.connect() as c:
            c.execute('SELECT pg_advisory_xact_lock_shared(476,4771)')
            ok=c.execute("""SELECT EXISTS(SELECT 1 FROM pg_locks l JOIN pg_stat_activity a ON a.pid=l.pid
                WHERE l.locktype='advisory' AND l.database=(SELECT oid FROM pg_database WHERE datname=current_database())
                AND l.classid=476 AND l.objid=476 AND l.objsubid=2 AND l.mode='ExclusiveLock' AND l.granted
                AND l.pid=%s AND a.backend_start=%s)""",self.identity).fetchone()[0]
            if not ok:raise LeaseLost('Background engine lease no longer owned')
            yield c

class Samples:
    """Observed request and net task rates; no ETA while catalog may grow."""
    def __init__(self):self.run=None;self.q=deque();self.lock=threading.Lock()
    def update(self,r,now=None):
        now=time.monotonic() if now is None else now
        req=sum(x['requests'] for x in r.get('stats',[]));pending=sum(x['tasks'] for x in r.get('stats',[]) if x['state'] in ('pending','running'))
        expanding=any(x['kind']!='history' and x['state'] in ('pending','running') for x in r.get('stats',[]))
        with self.lock:
            if self.run!=r.get('id') or (self.q and req<self.q[-1][1]):self.run=r.get('id');self.q.clear()
            if not self.q or now-self.q[-1][0]>=8:self.q.append((now,req,pending))
            while len(self.q)>1 and self.q[1][0]<now-3660:self.q.popleft()
            out={}
            for minutes in (1,5,60):
                prev=next((x for x in reversed(self.q) if x[0]<=now-minutes*60),None)
                if prev is None:out[str(minutes)]=None
                else:out[str(minutes)]=round(max(0,req-prev[1])*60/(now-prev[0]),2)
            eta=None
            prev=next((x for x in reversed(self.q) if x[0]<=now-300),None)
            if not expanding and prev and prev[2]>pending and r.get('state')=='running':eta=round(pending*(now-prev[0])/(prev[2]-pending))
            return {'requests_per_min':out,'eta_seconds_estimate':eta,'catalog_expanding':expanding}

class DiskGuard:
    """Optional local PostgreSQL volume check; no guessed data directory."""
    def __init__(self,path=None,min_gb=10):
        self.path=Path(path) if path else None;self.minimum=int(min_gb*1024**3)
        self.lock=threading.Lock();self.at=-1e12;self.last={'state':'not_configured'}
    def status(self):
        import shutil
        if self.path is None:return {'state':'not_configured'}
        with self.lock:
            now=time.monotonic()
            if now-self.at>=15:
                try:
                    if not self.path.is_dir():raise OSError('directory not accessible')
                    total,used,free=shutil.disk_usage(self.path)
                    self.last={'state':'ok' if free>=self.minimum else 'low','free_bytes':free,'min_bytes':self.minimum}
                except OSError:self.last={'state':'unavailable','min_bytes':self.minimum}
                self.at=now
            return dict(self.last)
