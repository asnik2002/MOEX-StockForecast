"""Bounded foreground chart admission, cooperative background yield.
Never interrupts an active transaction or changes durable queue state.
"""
import threading,time
from contextlib import contextmanager

class ChartAdmission:
    def __init__(self,limit=4,heavy_limit=1,wait_seconds=0.75,yield_seconds=0.15,max_waiting=8):
        if type(limit) is not int or type(heavy_limit) is not int or not 1<=heavy_limit<=limit<=8:raise ValueError('Invalid admission limits')
        if not 0<wait_seconds<=5 or not 0<=yield_seconds<=0.5:raise ValueError('Invalid admission timing')
        if type(max_waiting) is not int or not 1<=max_waiting<=32:raise ValueError('Invalid waiting limit')
        self.limit=limit;self.heavy_limit=heavy_limit;self.wait_seconds=wait_seconds;self.yield_seconds=yield_seconds;self.max_waiting=max_waiting
        self.cv=threading.Condition();self.active=0;self.heavy=0;self.waiting=0;self.small_waiting=0
        self.accepted=0;self.rejected=0;self.yields=0;self.wait_ms=0.
    @contextmanager
    def request(self,heavy=False):
        start=time.monotonic();deadline=start+self.wait_seconds
        with self.cv:
            # Reserve a foreground slot for short requests whenever possible.
            if self.waiting>=self.max_waiting:
                self.rejected+=1;raise ValueError('Chart server busy; retry shortly')
            self.waiting+=1
            if not heavy:self.small_waiting+=1
            try:
                while self.active>=self.limit or (heavy and (self.heavy>=self.heavy_limit or self.small_waiting>0)):
                    remaining=deadline-time.monotonic()
                    if remaining<=0:
                        self.rejected+=1;raise ValueError('Chart server busy; retry shortly')
                    self.cv.wait(remaining)
                self.active+=1;self.heavy+=int(heavy);self.accepted+=1
                self.wait_ms+=(time.monotonic()-start)*1000
            finally:
                self.waiting-=1
                if not heavy:self.small_waiting-=1
                self.cv.notify_all()
        try:yield
        finally:
            with self.cv:
                self.active-=1;self.heavy-=int(heavy);self.cv.notify_all()
    def background_yield(self,stop=lambda:False):
        # At most one bounded grace period per claim/batch. Ongoing writes
        # are never cancelled and sustained UI traffic cannot starve writes.
        with self.cv:
            if not (self.active or self.waiting) or stop():return
            self.yields+=1;deadline=time.monotonic()+self.yield_seconds
            while (self.active or self.waiting) and not stop():
                remaining=deadline-time.monotonic()
                if remaining<=0:break
                self.cv.wait(min(remaining,.05))
    def status(self):
        with self.cv:return dict(active=self.active,heavy=self.heavy,waiting=self.waiting,accepted=self.accepted,rejected=self.rejected,
            backgroundYields=self.yields,waitMs=round(self.wait_ms,2),limit=self.limit,heavyLimit=self.heavy_limit,maxWaiting=self.max_waiting)
