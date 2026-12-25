"""Provider evidence and explicit reviewed corporate actions. No price inference."""
import base64,binascii,hashlib,json,re
from decimal import Decimal
from model import need,canonical,digest,day
from reference418 import isin_check,reference
MAX=8*1024*1024
PROVIDERS={'moex-securities','moex-dividends','openfigi-v3','review-document'}
def figi_check(x):
    if not isinstance(x,str) or not re.fullmatch(r'[B-DF-HJ-NP-TV-Z]{2}G[B-DF-HJ-NP-TV-Z0-9]{8}[0-9]',x) or x[:2] in {'BS','BM','GG','GB','GH','KY','VG'}:return False
    nums=[int(c) if c.isdigit() else ord(c)-55 for c in x[:11]]
    return (10-sum(sum(divmod(n*(1+i%2),10)) for i,n in enumerate(nums))%10)%10==int(x[-1])
def unique(pairs):
    d={}
    for k,v in pairs:
        need(k not in d,'duplicate JSON key');d[k]=v
    return d
def parse(raw):
    return json.loads(raw.decode('utf-8-sig'),object_pairs_hook=unique,parse_constant=lambda s:(_ for _ in ()).throw(ValueError('invalid number')))
def table(doc,name):
    t=doc[name];cols=t['columns'];rows=t['data']
    need(isinstance(cols,list) and all(isinstance(c,str) for c in cols) and len(set(cols))==len(cols) and isinstance(rows,list) and len(rows)<=50000,'invalid ISS table')
    for row in rows:
        need(isinstance(row,list) and len(row)==len(cols),'invalid ISS row')
        yield dict(zip(map(str.lower,cols),row))
def evidence(provider,b64,context):
    need(provider in PROVIDERS and isinstance(context,dict) and isinstance(b64,str) and len(b64)<=MAX*4//3+8,'invalid evidence')
    try:raw=base64.b64decode(b64,validate=True)
    except binascii.Error:raise ValueError('invalid base64')
    need(0<len(raw)<=MAX,'evidence size limit')
    h=hashlib.sha256(raw).hexdigest();items=[];rejected=[]
    if provider=='review-document':
        need(context=={},'review document context must be empty')
        return dict(provider=provider,sha256=h,context=context,items=[],rejected=[],raw=raw)
    doc=parse(raw)
    if provider.startswith('moex-'):
        need(context=={},'unexpected ISS context')
        for i,r in enumerate(table(doc,'securities' if provider=='moex-securities' else 'dividends')):
            try:
                isin=r.get('isin');secid=r.get('secid')
                need(isin_check(isin) and isinstance(secid,str) and re.fullmatch(r'[-A-Za-z0-9._:=]{1,64}',secid),'invalid or missing ISIN/SECID')
                if provider=='moex-securities':
                    items.append(dict(isin=isin,secid=secid,name=r.get('name') or r.get('shortname'),regnumber=r.get('regnumber'),type=r.get('type'),primaryBoard=r.get('primary_boardid'),row=i))
                else:
                    amount=Decimal(str(r['value']));need(amount.is_finite() and amount>0,'invalid dividend')
                    cur=r.get('currencyid');need(isinstance(cur,str) and re.fullmatch('[A-Z]{3}',cur),'unknown currency')
                    items.append(dict(isin=isin,secid=secid,recordDate=day(r['registryclosedate'][:10]),amount=format(amount,'f'),currency=cur,effectiveDate=None,row=i))
            except (ValueError,TypeError,KeyError,ArithmeticError) as e:rejected.append({'row':i,'reason':str(e)[:160]})
    else:
        jobs=context.get('jobs');need(set(context)=={'jobs'} and isinstance(jobs,list) and isinstance(doc,list) and len(jobs)==len(doc) and 1<=len(jobs)<=100,'request/response mismatch')
        for i,(job,result) in enumerate(zip(jobs,doc)):
            need(isinstance(job,dict) and set(job)=={'idType','idValue'} and job['idType']=='ID_ISIN' and isin_check(job['idValue']),'explicit ISIN mapping job required')
            need(isinstance(result,dict),'invalid FIGI job result')
            data=result.get('data')
            if not isinstance(data,list) or not data:rejected.append({'row':i,'reason':'no mapping / provider warning'});continue
            for j,r in enumerate(data):
                if not isinstance(r,dict) or not figi_check(r.get('figi')) or any(r.get(k) is not None and not figi_check(r[k]) for k in ('compositeFIGI','shareClassFIGI')):
                    rejected.append({'row':i,'index':j,'reason':'invalid FIGI checksum'});continue
                items.append(dict(isin=job['idValue'],**{k:r.get(k) for k in ('figi','compositeFIGI','shareClassFIGI','ticker','name','exchCode','securityType','marketSector')},row=i,index=j))
    need(len(items)<=50000,'too many mappings')
    return dict(provider=provider,sha256=h,context=context,items=items,rejected=rejected,raw=raw)
def preview(e):return {k:v for k,v in e.items() if k!='raw'}
def reviewed(x):
    need(isinstance(x,dict) and isinstance(x.get('evidenceId'),str) and re.fullmatch('[a-f0-9]{64}',x['evidenceId']),'evidence ID required')
    need(isinstance(x.get('reviewNote'),str) and 1<=len(x['reviewNote'].strip())<=1000,'explicit review note required')
    a=reference('corporate_action',x['action'])
    need(a['payload']['evidence']==x['evidenceId'],'action evidence must equal evidence ID')
    return dict(action=a['payload'],key=a['key'],evidenceId=x['evidenceId'],reviewNote=x['reviewNote'])
