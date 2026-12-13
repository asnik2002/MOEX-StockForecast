from pathlib import Path
from playwright.sync_api import sync_playwright
import json,hashlib
from datetime import datetime
from zoneinfo import ZoneInfo
root=Path(__file__).resolve().parents[1]
modules=['src/financial-engine.js','src/multicurrency-engine.js','src/iss-provider.js','src/position-entitlement-engine.js','src/issuer-document-engine.js','src/entitlement-ui.js']
script='\n'.join((root/p).read_text(encoding='utf-8') for p in modules)
doc_bytes=b'%PDF-1.7\nmock';digest=hashlib.sha256(doc_bytes).digest();polyfill='<script>Object.defineProperty(window,\"crypto\",{configurable:true,value:{subtle:{digest:async()=>new Uint8Array('+json.dumps(list(digest))+').buffer}}})</script>'
html='''<!doctype html><meta charset="utf-8"><div id="view"></div>'''+polyfill+'''<script>function lang(){return 'ru'};function pageIsCurrent(){return true}</script><script>'''+script+'''</script><script>SF4EntitlementUI.render(document.getElementById('view'),1)</script>'''
errors=[];logs=[]
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,executable_path='/usr/bin/chromium')
    page=browser.new_page()
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('console',lambda m:logs.append(m.text) if m.type=='error' else None)
    page.set_content(html,wait_until='domcontentloaded',timeout=60000)
    page.locator('#ent39-run').click()
    entitlement=json.loads(page.locator('#ent39-entitlement-result').inner_text())
    assert entitlement['entitledQuantity']==18, entitlement
    page.locator('#ent39-classify').click()
    classified=json.loads(page.locator('#ent39-discrepancy-result').inner_text())
    assert classified['applied'] is False and classified['summary']['proposals']==3
    page.locator('#ent39-xirr-run').click()
    xirr=json.loads(page.locator('#ent39-xirr-result').inner_text())
    assert xirr['status']=='unique-root' and xirr['search']['dayCount']=='ACT/365F'
    page.locator('#ent39-cal-json').fill(json.dumps([{'id':'cal-1','from':'2026-01-01','through':'2026-01-01','observedAt':'2026-01-02T00:00:00Z','calendarDays':[{'date':'2026-01-01','isTradingDay':False,'reason':'H'}]}]))
    page.locator('#ent39-cal-from').fill('2026-01-01');page.locator('#ent39-cal-through').fill('2026-01-01');page.locator('#ent39-cal-cutoff').fill('2026-01-03T00:00')
    page.locator('#ent39-cal-audit').click();calendar=json.loads(page.locator('#ent39-cal-result').inner_text());assert calendar['coverageRatio']==1
    page.locator('#ent39-doc-url').fill('https://www.moex.com/disclosure/sample.pdf')
    page.locator('#ent39-doc-file').set_input_files({'name':'sample.pdf','mimeType':'application/pdf','buffer':b'%PDF-1.7\nmock'})
    page.locator('#ent39-doc-hash').click();page.wait_for_timeout(100);doc=json.loads(page.locator('#ent39-doc-result').inner_text());assert len(doc['sha256'])==64 and doc['sourceAuthenticated'] is False
    today=datetime.now(ZoneInfo('Europe/Moscow')).strftime('%d.%m.%Y')
    xml=f'<ValCurs Date="{today}"><Valute><CharCode>USD</CharCode><Nominal>1</Nominal><Value>90,0000</Value><VunitRate>90,0000</VunitRate></Valute></ValCurs>'
    page.locator('#ent39-fx-currencies').fill('USD')
    page.locator('#ent39-fx-files').set_input_files({'name':'cbr.xml','mimeType':'application/xml','buffer':xml.encode()})
    page.locator('#ent39-fx-import').click();page.wait_for_timeout(100);fx=json.loads(page.locator('#ent39-fx-result').inner_text());assert len(fx['rows'])==1 and fx['pointInTimeHistoricalSafe'] is False
    nav=page.locator('#view section.card').count()
    report={'status':'PASS' if not errors else 'FAIL','auditPanels':nav,'entitledQuantity':entitlement['entitledQuantity'],'remediationProposals':classified['summary']['proposals'],'xirrStatus':xirr['status'],'calendarCoverage':calendar['coverageRatio'],'issuerDocumentHash':doc['sha256'][:12],'cbrBatchRows':len(fx['rows']),'pageErrors':errors,'consoleErrors':logs,'scope':'Isolated Chromium component harness for the new 039 audit page; not full-app native storage or external-network acceptance.'}
    print(json.dumps(report,ensure_ascii=False,indent=2))
    browser.close()
    if errors: raise SystemExit(1)
