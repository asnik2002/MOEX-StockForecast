"""Synthetic in-memory archive: payload-row counts and Python wall time only.
Does not measure PostgreSQL, network, browser FPS or TTFM.
"""
import json,sys,time
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root),str(root/'tests')]
from test_chart_tiles_admission import Fixture
from chartpro.tiles import TileCache,DAY
from chartpro.service import chart_action

def main():
    repo=Fixture(days=10);repo.chart_tile_cache=TileCache(repo)
    x=dict(provider='moex',symbol='SBER',series='s',minutes=60,**{'from':0,'to':9*DAY-1})
    results=[]
    def sample(name,request=x):
        t=time.perf_counter();r=chart_action(repo,'aggregate',request)
        results.append(dict(case=name,pythonWallMs=round((time.perf_counter()-t)*1000,3),sourceCount=r['sourceCount'],**r['tiles']))
    sample('cold');sample('warm')
    repo.edit(DAY+60000);sample('one-day revision')
    sample('extend by one day',{**x,'to':10*DAY-1})
    print(json.dumps(dict(scope='synthetic in-memory fixture; no PostgreSQL/network/browser measurement',results=results),indent=2))
if __name__=='__main__':main()
