"""Read-only smoke test against the running LOCAL 476 service."""
import sys,pathlib,getpass,urllib.request,urllib.error,json
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from tools.common import *
URL='http://127.0.0.1:8786'
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def call(path,body,token='',origin=URL):
    req=urllib.request.Request(URL+'/archive/v1/'+path,data=json.dumps(body).encode(),headers={'Origin':origin,'Content-Type':'application/json','Authorization':'Bearer '+token})
    try:
        with opener.open(req,timeout=30) as r:return r.status,json.load(r)
    except urllib.error.HTTPError as e:return e.code,None
def main():
    with opener.open(URL+'/',timeout=10) as r:need(r.read()==HTML.read_bytes(),'Wrong HTML served')
    token=getpass.getpass('Operator token (hidden): ')
    code,h=call('health',{},token);need(code==200,'Health not HTTP 200');health_ok(h)
    need(call('health',{},'bad')[0]==401,'Bad token accepted')
    need(call('health',{},token,'http://invalid.test')[0]==403,'Wrong Origin accepted')
    code,cat=call('catalog',{},token);need(code==200,'Catalog read failed')
    code,marker=call('marker',{},token);need(code==200,'Marker read failed')
    code,q=call('downloader/status',{},token);need(code==200 and 'configured' in q and 'state' in q,'Downloader status failed')
    need(call('downloader/status',{},'bad')[0]==401,'Queue authorization failed')
    need(call('unknown-test',{},token)[0]==400,'Unknown API did not reject')
    print('PASS: HTML hash, SQL health, authorization, origin, catalog, publication, unknown route (no writes)')
if __name__=='__main__':run(main)
