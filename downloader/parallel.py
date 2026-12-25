"""040.4.80: bounded HTTP producers, one transactional writer, fenced recovery.

No new tables or destructive queue operations. Shared request-start pacing is
conservative: never multiply the configured provider minimum rate by workers.
"""
import math
import queue
import threading
import time
from dataclasses import dataclass
from .engine import Engine
from .providers import Adapter, Transport, ProviderError
from .stability import LeaseLost, LeaseBusy, transient


class Deferred(ProviderError):
    """No HTTP request sent; do not consume task retry budget."""


class Pacer:
    def __init__(self, floor, maximum, stop=None):
        self.floor=floor
        self.delay=floor
        self.maximum=maximum
        self.limit=maximum
        self.active=0
        self.next=0.
        self.cool_until=0.
        self.good=0
        self.starts=0
        self.throttles=0
        self.cv=threading.Condition()
        self.stop=stop or threading.Event()

    def enter(self):
        with self.cv:
            while True:
                now=time.monotonic()
                if self.stop.is_set():raise Deferred('engine stopping',429,1)
                if self.cool_until>now:
                    raise Deferred('shared provider cooldown',429,math.ceil(self.cool_until-now))
                if self.active<self.limit and now>=self.next:
                    self.active+=1
                    self.starts+=1
                    self.next=now+self.delay
                    return
                self.cv.wait(.25 if self.active>=self.limit else min(.25,max(.01,self.next-now)))

    def leave(self,error=None):
        with self.cv:
            self.active-=1
            now=time.monotonic()
            if isinstance(error,ProviderError) and error.status in (429,503):
                self.throttles+=1
                self.good=0
                self.limit=1
                self.delay=min(60,max(self.floor,2,self.delay*2))
                self.cool_until=max(self.cool_until,now+max(error.retry,60 if error.status==429 else 15))
                self.next=max(self.next,self.cool_until)
            elif isinstance(error,ProviderError) and error.status in (0,408,500,502,504):
                self.good=0
                self.limit=max(1,self.limit-1)
                self.delay=min(60,max(self.floor,self.delay*1.5))
                self.next=max(self.next,now+self.delay)
            elif error is None:
                self.good+=1
                if self.good>=20:
                    self.limit=min(self.maximum,self.limit+1)
                    self.delay=max(self.floor,self.delay*.8)
                    self.good=0
            self.cv.notify_all()

    def status(self):
        with self.cv:
            return dict(max_http=self.maximum,effective_http=self.limit,active=self.active,
                        spacing_seconds=round(self.delay,3),cooldown_seconds=max(0,math.ceil(self.cool_until-time.monotonic())),
                        http_starts=self.starts,throttles=self.throttles)


class PacedTransport(Transport):
    def __init__(self, original, pacer, personal_floor=0):
        super().__init__(original.provider,original.token,original.timeout)
        self.pacer=pacer
        self.personal_floor=personal_floor
        self.personal_next=0.

    def call(self,*args,**kwargs):
        while self.personal_next>time.monotonic():
            if self.pacer.stop.wait(min(.25,self.personal_next-time.monotonic())):raise Deferred('engine stopping',429,1)
        self.pacer.enter()
        err=None
        try:
            self.next=0.
            self.cool_until=0.
            return super().call(*args,**kwargs)
        except BaseException as e:
            err=e
            raise
        finally:
            self.personal_next=time.monotonic()+self.personal_floor
            self.pacer.leave(err)


@dataclass
class Page:
    task:dict
    commit:object
    weight:int
    fetch_seconds:float


def commit_pages(repo,pages):
    """All accepted pages + cursor updates in ONE fenced transaction.
    Stamp check also resolves commit ambiguity after a dropped connection.
    """
    applied=0
    seen=set()
    with repo.connect() as c:
        for page in pages:
            t=page.task
            identity=(t['id'],t['stamp'])
            if identity in seen:continue
            seen.add(identity)
            row=c.execute("SELECT state,updated_at FROM moex476.task WHERE id=%s FOR UPDATE",(t['id'],)).fetchone()
            if row!=('running',t['stamp']):continue
            page.commit(c)
            applied+=1
    return applied


def defer(q,c,t,e,requests):
    # A partially completed multi-request task is retried from its original
    # durable cursor. Its actual HTTP calls are still counted.
    c.execute("""UPDATE moex476.task SET state='pending',requests=requests+%s,
      available_at=now()+(%s*interval '1 second'),updated_at=now()
      WHERE id=%s AND state='running' AND updated_at=%s""",(requests,max(1,e.retry),t['id'],t['stamp']))


class ParallelEngine(Engine):
    def __init__(self,repo,adapters,disk=None,workers=2,batch_pages=4,slots=12):
        super().__init__(repo,adapters,disk)
        if not (1<=workers<=4 and 1<=batch_pages<=8 and 2<=slots<=24):raise ValueError('parallel limits')
        self.workers=workers
        self.batch_pages=batch_pages
        self.slots=slots
        self.pacers={}
        self.metrics_lock=threading.Lock()
        self.metrics=dict(batches=0,committed_pages=0,stale_pages=0,sql_retries=0,
                          prepared_pages=0,prepared_rows=0,fetch_seconds=0.,sql_seconds=0.,
                          last_batch_pages=0,last_batch_rows=0,backpressure=0,batch_splits=0,foreground_batches=0)
        for p,a in adapters.items():
            if p in ('moex','alor'):
                self.pacers[p]=Pacer(a.net.floor,workers,self.stop)
                a.net=PacedTransport(a.net,self.pacers[p])

    def bind_dividends(self,service):
        if 'moex' in self.pacers:
            a=service.adapters['moex']
            a.t=PacedTransport(a.t,self.pacers['moex'],personal_floor=2.)

    def metric(self,**values):
        with self.metrics_lock:
            for k,v in values.items():self.metrics[k]+=v

    def launch(self):
        self.generation.clear()
        self.threads=[]
        self.pipeline=queue.Queue(maxsize=self.slots)
        self.credit=threading.BoundedSemaphore(self.slots)
        w=threading.Thread(target=self.writer,name='download-writer',daemon=False)
        self.threads.append(w)
        for p,a in self.adapters.items():
            self.mark(p,'ready')
            for i in range(self.workers if p in self.pacers else 1):
                if p in self.pacers:
                    # Independent mutable transport counters and pagination hints.
                    clone=Adapter(p,a.secret,PacedTransport(a.net,self.pacers[p]))
                else:clone=a
                self.threads.append(threading.Thread(target=self.producer,args=(clone,self.q),name=f'download-{p}-{i+1}',daemon=False))
        for t in self.threads:t.start()

    def fatal(self,owner,stage,e):
        self.mark(owner,'blocked',stage,e)
        self.blocked=True
        self.generation.set()

    def producer(self,a,q):
        idle=1
        while not self.interrupted():
            if self.disk.status()['state'] in ('low','unavailable'):
                self.mark(a.id,'waiting_disk','disk check')
                self.wait(5)
                continue
            pacer=self.pacers.get(a.id)
            cool=max(0,(pacer.cool_until if pacer else getattr(a.net,'cool_until',0))-time.monotonic())
            if cool:
                self.mark(a.id,'rate_limited','HTTP cooldown')
                self.wait(min(cool,5))
                continue
            if not self.credit.acquire(timeout=.25):
                self.metric(backpressure=1)
                continue
            handed=False
            idle_wait=0
            try:
                if self.interrupted():return
                self.foreground_grace()
                if self.interrupted():return
                t=q.claim(a.id)
                if not t:
                    idle_wait=idle
                    idle=min(15,idle*2)
                    continue
                idle=1
                self.mark(a.id,'working',t['kind'])
                t0=time.monotonic()
                before=a.net.count
                # Non-concurrent adapters share mutable auth/session state with charts.
                try:
                    if pacer:commit,weight=q.prepare(t,a)
                    else:
                        with self.provider_gates[a.id]:
                            before=a.net.count
                            try:commit,weight=q.prepare(t,a)
                            finally:delta=a.net.count-before
                except Exception as e:
                    if isinstance(e,LeaseLost) or transient(e) or getattr(e,'sqlstate',None):raise
                    requests=a.net.count-before if pacer else delta
                    if isinstance(e,Deferred):
                        commit=lambda c,e=e,t=t,requests=requests:defer(q,c,t,e,requests)
                    else:
                        self.mark(a.id,'http_error' if isinstance(e,ProviderError) else 'task_error','prepare',e)
                        commit=lambda c,e=e,t=t,requests=requests:q.fail_in(c,t,e,requests)
                    weight=0
                elapsed=time.monotonic()-t0
                if self.interrupted():return
                self.pipeline.put_nowait(Page(t,commit,weight,elapsed))
                handed=True
                self.metric(prepared_pages=1,prepared_rows=weight,fetch_seconds=elapsed)
            except Exception as e:
                if transient(e) or isinstance(e,LeaseLost):
                    self.mark(a.id,'reconnecting','claim/prepare',e)
                    self.generation.set()
                else:self.fatal(a.id,'claim/prepare',e)
                return
            finally:
                if not handed:self.credit.release()
                if idle_wait:self.wait(idle_wait)

    def foreground_batch_limit(self):
        gate=getattr(self.repo,'chart_admission',None)
        if gate is not None:
            state=gate.status()
            if state['active'] or state['waiting']:
                self.metric(foreground_batches=1)
                return min(2,self.batch_pages)
        return self.batch_pages

    def writer(self):
        last_finish=0.
        while not self.interrupted():
            try:page=self.pipeline.get(timeout=.3)
            except queue.Empty:
                if time.monotonic()-last_finish>15:
                    try:self.q.finish_if_done()
                    except Exception as e:
                        if transient(e) or isinstance(e,LeaseLost):
                            self.mark('writer','reconnecting','finish',e)
                            self.generation.set()
                        else:self.fatal('writer','finish',e)
                        return
                    last_finish=time.monotonic()
                continue
            batch=[page]
            weight=page.weight
            deadline=time.monotonic()+.12
            # Bounds: page count, short coalescing delay and soft record budget.
            # One upstream validated response can itself exceed the soft budget.
            batch_limit=self.foreground_batch_limit()
            while len(batch)<batch_limit and weight<20000 and not self.interrupted():
                try:p=self.pipeline.get(timeout=max(0,deadline-time.monotonic()))
                except queue.Empty:break
                batch.append(p)
                weight+=p.weight
            if self.interrupted():return
            if not self.write_batch(batch):return

    def write_batch(self,batch):
        delay=1.
        for attempt in range(4):
            try:
                if self.interrupted():return False
                if self.disk.status()['state'] in ('low','unavailable'):
                    self.mark('writer','waiting_disk','disk check')
                    while not self.interrupted() and self.disk.status()['state'] in ('low','unavailable'):self.wait(5)
                    if self.interrupted():return False
                self.foreground_grace()
                if self.interrupted():return False
                t0=time.monotonic()
                applied=commit_pages(self.q.repo,batch)
                self.metric(batches=1,committed_pages=applied,stale_pages=len(batch)-applied,sql_seconds=time.monotonic()-t0)
                with self.metrics_lock:
                    self.metrics.update(last_batch_pages=len(batch),last_batch_rows=sum(p.weight for p in batch))
                self.mark('writer','working','commit')
                for _ in batch:self.credit.release()
                return True
            except Exception as e:
                if not (transient(e) or isinstance(e,LeaseLost)):
                    self.fatal('writer','commit',e)
                    return False
                self.metric(sql_retries=1)
                self.mark('writer','waiting_db','batch rollback/retry',e)
                if isinstance(e,LeaseLost) or attempt==3:
                    self.generation.set()
                    return False
                self.wait(delay)
                # Shorten transactions under contention/query timeout. Stamps
                # make splitting safe even after an ambiguous original commit.
                if len(batch)>1 and getattr(e,'sqlstate',None) in ('55P03','57014','40P01','40001'):
                    self.metric(batch_splits=1)
                    mid=len(batch)//2
                    return self.write_batch(batch[:mid]) and self.write_batch(batch[mid:])
                delay*=2
        return False

    def supervise(self):
        while not self.stop.is_set():
            if not self.generation.wait(.5):
                now=int(time.time())
                if self.watchdog_at and now-self.watchdog_at>60:self.log.warning('Watchdog: clock gap; SQL lease revalidated on next transaction')
                self.watchdog_at=now
                if not any(not t.is_alive() for t in self.threads):continue
                self.generation.set()
            for t in self.threads:t.join()
            if self.lease:self.lease.close();self.lease=None
            if self.blocked or self.stop.is_set():return
            self.watchdog_restarts+=1
            delay=2
            while not self.stop.is_set():
                try:
                    self.acquire(False)
                    self.launch()
                    self.mark('engine','recovered','lease')
                    break
                except Exception as e:
                    if isinstance(e,LeaseBusy) or not (transient(e) or isinstance(e,LeaseLost)):
                        self.fatal('engine','lease',e)
                        return
                    self.mark('engine','reconnecting','lease',e)
                    self.stop.wait(delay)
                    delay=min(120,delay*2)

    def status(self):
        result=super().status()
        with self.metrics_lock:m=dict(self.metrics)
        status={p:v.status() for p,v in self.pacers.items()}
        result['pipeline']={**m,'mode':'parallel','slots':self.slots,'batch_limit':self.batch_pages,
                            'buffered':self.pipeline.qsize() if hasattr(self,'pipeline') else 0,
                            'provider_pacing':status,'workers':{p:self.workers if p in self.pacers else 1 for p in self.adapters}}
        for p,v in status.items():
            result['cooldown_seconds'][p]=v['cooldown_seconds']
            result['rate_delay'][p]=v['spacing_seconds']
        return result
