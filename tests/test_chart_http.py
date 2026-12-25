import unittest,json,struct,math
from types import SimpleNamespace
from chartpro.service import chart_action
from chartpro.codec import BinaryChartResponse
class HttpCodec(unittest.TestCase):
    def test_envelope(self):
        rows=[dict(t=1,o=2,h=4,l=1,c=3,v=None),dict(t=2,o=3,h=5,l=2,c=4,v=0)]
        repo=SimpleNamespace(bulk_lookup=lambda *a:[{'series':'x'}],bulk_read=lambda *a:rows)
        x=dict(provider='moex',symbol='SBER',series='x',format='ohlcv-http-v1',**{'from':0,'to':2})
        packet=chart_action(repo,'read',x)
        self.assertIsInstance(packet,BinaryChartResponse)
        self.assertEqual(packet.body[:4],b'SF82')
        n=struct.unpack_from('<I',packet.body,4)[0]
        self.assertEqual(json.loads(packet.body[8:8+n]),{'series':'x','count':2})
        v=struct.unpack('<12d',packet.body[8+n:])
        self.assertEqual(v[:10],(1,2,2,3,4,5,1,2,3,4))
        self.assertTrue(math.isnan(v[10]))
        self.assertEqual(v[11],0)

    def test_authenticated_http(self):
        from start import IntegrationHandler
        from server457 import ThreadingHTTPServer,ORIGIN
        from http.client import HTTPConnection
        from threading import Thread
        rows=[dict(t=1,o=2,h=4,l=1,c=3,v=None)]
        server=ThreadingHTTPServer(('127.0.0.1',0),IntegrationHandler)
        server.repo=SimpleNamespace(bulk_lookup=lambda *a:[{'series':'x'}],bulk_read=lambda *a:rows)
        server.token='fixture-operator';server.audit_token='fixture-audit'
        thread=Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            payload=json.dumps(dict(provider='moex',symbol='SBER',series='x',format='ohlcv-http-v1',**{'from':0,'to':2}))
            def call(token,origin=ORIGIN):
                c=HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                try:
                    c.request('POST','/archive/v1/charts/read',payload,{'Host':'127.0.0.1:8786','Origin':origin,'Content-Type':'application/json','Authorization':'Bearer '+token})
                    r=c.getresponse();return r.status,r.getheader('Content-Type'),r.read()
                finally:c.close()
            self.assertEqual(call('fixture-audit')[0],403)
            self.assertEqual(call('bad')[0],401)
            self.assertEqual(call('fixture-operator','https://invalid.example')[0],403)
            status,ctype,body=call('fixture-operator')
            self.assertEqual((status,ctype),(200,'application/vnd.moex.ohlcv-v1'))
            self.assertTrue(body.startswith(b'SF82'))
        finally:
            server.shutdown();server.server_close();thread.join(5)
