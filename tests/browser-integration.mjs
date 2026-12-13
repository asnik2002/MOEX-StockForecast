// New deterministic browser integration tests of existing runtime, not restored original QA.
import { chromium } from 'playwright';
import { pathToFileURL, fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
const browser=await chromium.launch({headless:true});
const done=[];
try {
  const context=await browser.newContext({serviceWorkers:'block'});
  await context.route(/^https?:\/\//,route=>route.abort());
  const page=await context.newPage();
  page.setDefaultTimeout(15000);
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  const url=pathToFileURL(fileURLToPath(new URL('../app/MOEX_StockForecast_040.html',import.meta.url))).href;
  await page.goto(url,{waitUntil:'load',timeout:45000});
  await page.waitForFunction(()=>!!window.MOEX_RC12_19 && !!document.body.dataset.theme && !!document.querySelector('#nav button[data-page]'));
  const nav=await page.locator('#nav button[data-page]').evaluateAll(els=>els.map(e=>e.dataset.page));
  assert.equal(nav.length,new Set(nav).size);
  for(const id of ['dashboard','market','forecast','indicatorlab','entitlementLab','graphs','worldgraphs','settings','datapolicy']) assert.ok(nav.includes(id),id);
  done.push('navigation-contract');
  await page.locator('#quickTheme').selectOption('ocean');
  await page.waitForFunction(()=>document.body.dataset.theme==='ocean');
  await page.locator('#quickLang').selectOption('en');
  await page.waitForFunction(()=>document.documentElement.lang==='en');
  assert.equal(await page.locator('#nav button[data-page="dashboard"]').getAttribute('aria-label'),'Dashboard');
  done.push('theme-language');
  await page.locator('#helpBtn').click();
  await page.waitForFunction(()=>document.querySelector('#crumb')?.textContent==='Help');
  await page.waitForFunction(()=>document.querySelector('#view')?.textContent.trim().length>100);
  done.push('help-navigation');
  await page.reload({waitUntil:'load',timeout:45000});
  await page.waitForFunction(()=>document.body.dataset.theme==='ocean' && document.documentElement.lang==='en');
  assert.equal(await page.locator('#quickTheme').inputValue(),'ocean');
  assert.equal(await page.locator('#quickLang').inputValue(),'en');
  done.push('settings-reload');
  const fixture=await page.evaluate(()=>{
    const api=window.MOEX_RC12_19;
    const rows=Array.from({length:12},(_,i)=>({date:'2025-01-'+String(i+1).padStart(2,'0'),close:100+i*2}));
    const other=rows.map(r=>({...r,close:r.close*2}));
    const result=api.compareMetrics([{ticker:'AAA',rows},{ticker:'BBB',rows:other}],0);
    let rejected=false;try{api.compareMetrics([{ticker:'AAA',rows},{ticker:'AAA',rows}],0)}catch{rejected=true}
    const sample=api.lttbIndices(Array.from({length:100},(_,i)=>Math.sin(i)),12);
    return {count:result.commonObservations,ret:result.rows[0].totalReturnPct,correlation:result.correlation.AAA.BBB,rejected,sample,
      urls:['https://example.invalid/','http://example.invalid/','javascript:alert(1)','data:text/html,x'].map(v=>api.safeExternalUrl(v))};
  });
  assert.equal(fixture.count,12);
  assert.ok(Math.abs(fixture.ret-22)<1e-8);
  assert.equal(fixture.correlation,1);
  assert.equal(fixture.rejected,true);
  assert.equal(fixture.sample.length,12);
  assert.equal(fixture.sample[0],0);assert.equal(fixture.sample.at(-1),99);
  assert.deepEqual(fixture.urls,['https://example.invalid/',null,null,null]);
  done.push('comparison-fixture','duplicate-ticker-rejection','chart-sampling','safe-link-validation');
  assert.deepEqual(errors,[],'Uncaught browser errors');
  console.log(JSON.stringify({status:'PASS',checks:done,scope:'isolated offline Chromium; synthetic data; not native concurrency or live acceptance'}));
} finally {await browser.close();}
