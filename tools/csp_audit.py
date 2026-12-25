"""Offline reproducible hashes for parent and the embedded, base64 srcdoc.
No network. --rebuild only updates the CSP hash lists; no unsafe directives added.
"""
from pathlib import Path
import re,hashlib,base64,argparse
ROOT=Path(__file__).resolve().parents[1]
HTML=ROOT/'dist/MOEX_StockForecast_040_4_78.html'
BASE_ORIGINS=('https://iss.moex.com','https://api.alor.ru','https://api.finam.ru','https://invest-public-api.tbank.ru','https://www.cbr.ru','https://cbr.ru','https://www.moex.com','https://query1.finance.yahoo.com','https://www.interfax.ru','https://rssexport.rbc.ru','https://api.gdeltproject.org','https://newsdata.io','https://api.marketaux.com','https://finnhub.io','https://news.google.com')
def digest(text):return "'sha256-"+base64.b64encode(hashlib.sha256(text.encode()).digest()).decode()+"'"
def frame_match(text):
    m=max(re.finditer(r"['\"]([A-Za-z0-9+/=]{50000,})['\"]",text),key=lambda x:len(x[1]))
    assert 'atob(encoded)' in text and '<html' in base64.b64decode(m[1]).decode()
    return m
def frame_text(text):return base64.b64decode(frame_match(text)[1]).decode()
def hashes(text,tag):
    out=[]
    for m in re.finditer(r'<'+tag+r'\b([^>]*)>([\s\S]*?)</'+tag+r'>',text,re.I):
        if tag=='script' and ('type="application/json"' in m[1] or re.search(r'\bsrc=',m[1])):continue
        out.append(digest(m[2]))
    return out
def expected(text):return {tag+'-src':set(hashes(text,tag)+hashes(frame_text(text),tag)) for tag in ('script','style')}
def policy(text):
    m=re.search(r'<meta\s+http-equiv="Content-Security-Policy"\s+content="([^"]*)"',text,re.I)
    assert m,'CSP missing';return dict((v.strip().split()[0],v.strip().split()[1:]) for v in m[1].split(';') if v.strip())
def rebuild(text):
    for directive,values in expected(text).items():
        text=re.sub(r'(?<=; )'+directive+r' [^;"]+',''+directive+" 'self' "+' '.join(sorted(values)),text,count=1)
    return text
def check(text):
    p=policy(text)
    for k,v in expected(text).items():
        got=set(p[k]);assert got==v|{"'self'"},(k,'missing',v-got,'unused',got-v-{"'self'"})
    assert set(p['connect-src'])=={"'self'",'http://127.0.0.1:8786',*BASE_ORIGINS},p['connect-src']
    assert p['style-src-attr']==["'none'"]
    assert p['worker-src']==["'self'",'blob:']
    assert 'https:' not in p['connect-src'] and "'unsafe-inline'" not in p['style-src']
    return {k:len(v) for k,v in expected(text).items()}
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--rebuild',action='store_true');a=ap.parse_args()
    s=HTML.read_text(encoding='utf8')
    if a.rebuild:s=rebuild(s);HTML.write_text(s,encoding='utf8',newline='\n')
    print('PASS exact CSP parent + srcdoc:',check(s))
