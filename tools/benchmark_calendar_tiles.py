"""Synthetic archive test double; no PostgreSQL, browser or network timing."""
import sys,json,time
from pathlib import Path
from datetime import date,timedelta
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from test_chart_calendar_tiles import CalendarFixture,row,M,DAY
from chartpro.calendar_tiles import aggregate_calendar_tiles
from chartpro.tiles import TileCache
r=CalendarFixture();r.days=[];r.bars={}
for i in range(20):
    start=i*DAY
    intervals=[[start+60*M,start+240*M],[start+300*M,start+510*M]]
    r.days.append(dict(date=(date(2026,12,1)+timedelta(days=i)).isoformat(),intervals=intervals))
    for a,b in intervals:
        for t in range(a,b,M):r.bars[t]=[(1,row(t,100))]
cache=TileCache(r)
def run(label,period):
    t=time.perf_counter()
    result=aggregate_calendar_tiles(cache,'s',0,20*DAY-1,r.days,period,None,90000)
    return dict(label=label,wallMs=round((time.perf_counter()-t)*1000,3),observations=result[4],**result[-1]['tiles'])
output=[run('cold W1','W1'),run('warm W1','W1'),run('warm MN1','MN1')]
r.edit(19*DAY+120*M);output.append(run('one revised trading day','MN1'))
print(json.dumps(dict(scope='in-memory synthetic test double; not SQL/Chromium',results=output),indent=2))
