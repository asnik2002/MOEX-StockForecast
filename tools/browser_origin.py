"""Opt-in exact HTTPS browser origin. No proxy, no secrets, no wildcard.
Generate a separate standalone copy; the signed/hashed package remains unchanged.
"""
import argparse,re
from urllib.parse import urlsplit
from pathlib import Path
try:
    from .csp_audit import HTML,policy
except ImportError:
    from csp_audit import HTML,policy
def validate_origin(value):
    if not isinstance(value,str) or not re.fullmatch(r'https://[A-Za-z0-9.-]+(?::[0-9]{1,5})?',value):
        raise ValueError('Expected exact HTTPS origin, no URL path, userinfo, query, wildcard or fragment')
    u=urlsplit(value)
    if not u.hostname or any(not re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?',label) for label in u.hostname.split('.')):
        raise ValueError('Invalid DNS hostname')
    if u.hostname.lower() in ('corsproxy.io','example.invalid') or u.port is not None and not 1<=u.port<=65535:raise ValueError('Disallowed origin or port')
    return 'https://'+u.hostname.lower()+(':'+str(u.port) if u.port not in (None,443) else '')
def extend_policy(text,origins):
    vals=sorted({validate_origin(x) for x in origins})
    existing=policy(text)['connect-src']
    suffix=' '.join(x for x in vals if x not in existing)
    if not suffix:return text
    return re.sub(r'(?<=; )connect-src [^;"]+',lambda m:m[0]+' '+suffix,text,count=1)
def confirm(origins):
    vals=sorted({validate_origin(x) for x in origins})
    if vals:
        print('Custom read-only browser origins:',', '.join(vals))
        if input('Type ALLOW to trust these exact HTTPS origins: ')!='ALLOW':raise RuntimeError('Cancelled')
    return vals
def main():
    p=argparse.ArgumentParser();p.add_argument('--origin',action='append',required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.output.resolve()==HTML.resolve() or a.output.exists():raise RuntimeError('Choose a new standalone HTML file; never overwrite the original')
    vals=confirm(a.origin)
    with a.output.open('x',encoding='utf8',newline='\n') as f:f.write(extend_policy(HTML.read_text(encoding='utf8'),vals))
    print('Created separate local HTML:',a.output)
if __name__=='__main__':main()
