from pathlib import Path
from playwright.sync_api import sync_playwright
import json,zipfile,io
root=Path(__file__).resolve().parents[1]
modules=['src/financial-engine.js','src/multicurrency-engine.js','src/iss-provider.js','src/position-entitlement-engine.js','src/sha256-fallback.js','src/issuer-document-engine.js','src/entitlement-ledger-engine.js','src/revision-chain-engine.js','src/cbr-archive-engine.js','src/entitlement-ui.js']
script='\n'.join((root/p).read_text(encoding='utf-8') for p in modules)
xml='<?xml version="1.0" encoding="windows-1251"?><ValCurs Date="12.12.2026"><Valute><CharCode>USD</CharCode><Nominal>1</Nominal><Value>79,0000</Value><VunitRate>79,0000</VunitRate></Valute></ValCurs>'
buf=io.BytesIO()
with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_DEFLATED) as z:z.writestr('daily.xml',xml.encode('cp1251'))
zip_bytes=buf.getvalue()
pdf='%PDF-1.7\n1 0 obj\n<< /Type /Sig /Filter /Adobe.PPKLite /SubFilter /adbe.pkcs7.detached /Name (Browser Fixture) /ByteRange [0000000000 0000000000 0000000000 0000000000] /Contents <AABBCCDDEEFF> >>\nendobj\n%%EOF'
start=pdf.index('<AABBCCDDEEFF>');end=start+len('<AABBCCDDEEFF>');nums=[0,start,end,len(pdf)-end]
pdf=pdf.replace('/ByteRange [0000000000 0000000000 0000000000 0000000000]','/ByteRange ['+' '.join(str(x).zfill(10) for x in nums)+']')
html='''<!doctype html><meta charset="utf-8"><div id="view"></div><script>function lang(){return 'ru'};function pageIsCurrent(){return true}</script><script>'''+script+'''</script><script>SF4EntitlementUI.render(document.getElementById('view'),1)</script>'''
errors=[];logs=[]
with sync_playwright() as p:
 browser=p.chromium.launch(headless=True,executable_path='/usr/bin/chromium')
 page=browser.new_page()
 page.on('pageerror',lambda e:errors.append(str(e)))
 page.on('console',lambda m:logs.append(m.text) if m.type=='error' else None)
 page.set_content(html,wait_until='domcontentloaded',timeout=60000)
 page.locator('#ent39-lot-run').click();lot=json.loads(page.locator('#ent39-lot-result').inner_text());assert lot['entitledQuantity']==18
 page.locator('#ent39-broker-run').click();broker=json.loads(page.locator('#ent39-broker-result').inner_text());assert broker['status']=='matched' and broker['brokerAuthenticated'] is False
 page.locator('#ent39-pdf-file').set_input_files({'name':'signature.pdf','mimeType':'application/pdf','buffer':pdf.encode()});page.locator('#ent39-pdf-inspect').click();page.wait_for_function("document.querySelector('#ent39-pdf-result').textContent.length>0");pdf_result=json.loads(page.locator('#ent39-pdf-result').inner_text());assert pdf_result['signatures'][0]['structuralStatus']=='byte-range-structure-valid' and pdf_result['pkiValidation']=='not-performed'
 page.locator('#ent39-revision-run').click();revision=json.loads(page.locator('#ent39-revision-result').inner_text());assert revision['chains'][0]['latestRevisionId']=='A2'
 page.locator('#ent39-calendar-revision-run').click();calendar=json.loads(page.locator('#ent39-calendar-revision-result').inner_text());assert calendar['selectedRevision']==2 and calendar['session']['isTradingDay'] is False
 page.locator('#ent39-fx-zip').set_input_files({'name':'cbr.zip','mimeType':'application/zip','buffer':zip_bytes});page.locator('#ent39-fx-zip-currencies').fill('USD');page.locator('#ent39-fx-zip-run').click();page.wait_for_function("document.querySelector('#ent39-fx-zip-result').textContent.length>0");fx=json.loads(page.locator('#ent39-fx-zip-result').inner_text());assert fx['archive']['entryCount']==1 and len(fx['batch']['rows'])==1
 page.locator('#ent39-run').click();entitlement=json.loads(page.locator('#ent39-entitlement-result').inner_text());assert entitlement['entitledQuantity']==18
 report={'status':'PASS' if not errors and not logs else 'FAIL','panels':page.locator('#view section.card').count(),'lotEntitledQuantity':lot['entitledQuantity'],'brokerStatus':broker['status'],'pdfSignatureStructure':pdf_result['signatures'][0]['structuralStatus'],'pkiValidation':pdf_result['pkiValidation'],'corporateActionRevision':revision['chains'][0]['latestRevisionId'],'calendarRevision':calendar['selectedRevision'],'cbrZipEntries':fx['archive']['entryCount'],'cbrRows':len(fx['batch']['rows']),'legacyEntitlement':entitlement['entitledQuantity'],'pageErrors':errors,'consoleErrors':logs,'scope':'Isolated Chromium component harness for 040 entitlement/audit UI. Does not verify full application navigation, native IndexedDB/Web Locks, Windows 11 behavior or live external APIs.'}
 (root/'reports'/'BROWSER_ACCEPTANCE_040.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 print(json.dumps(report,ensure_ascii=False,indent=2))
 browser.close()
 if errors or logs:raise SystemExit(1)
