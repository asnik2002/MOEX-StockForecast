"""Read-only HTTPS/DNS diagnosis from Python, not browser. No secrets required."""
import socket,ssl,json
from urllib.parse import urlsplit
from downloader.providers import Transport,ProviderError,BASE,block
def main():
    for name,path,params in [('moex','index.json',{'iss.meta':'off','iss.only':'engines,markets'}),('alor','Securities',{'exchange':'MOEX','limit':1,'offset':0,'format':'Simple'})]:
        result={'provider':name,'host':urlsplit(BASE[name]).hostname}
        try:result['dns']='OK' if socket.getaddrinfo(result['host'],443,type=socket.SOCK_STREAM) else 'empty'
        except OSError:result['dns']='unavailable'
        try:
            d=Transport(name).call(path,params)
            if name=='moex':result['markets']=len(block(d,'markets'))
            elif not isinstance(d,list) and not isinstance(d.get('securities'),list):raise ProviderError('invalid catalog')
            result['https']='PASS; JSON received via verified TLS'
        except ProviderError as e:result['https']=str(e)
        except (TypeError,ValueError,AttributeError):result['https']='response contract mismatch'
        print(json.dumps(result,ensure_ascii=False))
    print('Python success + browser failure may indicate browser policy/CORS; no TLS or administrator policy bypass.')
if __name__=='__main__':main()
