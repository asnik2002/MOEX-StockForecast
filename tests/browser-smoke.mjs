// New intake smoke, not a replacement for original product/QA acceptance.
import { chromium } from 'playwright';
import { pathToFileURL, fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
const browser=await chromium.launch({headless:true});
try {
  const context=await browser.newContext({serviceWorkers:'block'});
  await context.route(/^https?:\/\//,route=>route.abort());
  const page=await context.newPage();
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  const url=pathToFileURL(fileURLToPath(new URL('../app/MOEX_StockForecast_040.html',import.meta.url))).href;
  await page.goto(url,{waitUntil:'load',timeout:45000});
  for(const id of ['nav','view','refreshBtn','helpBtn','themeBtn','quickLang']) await page.locator('#'+id).waitFor({state:'attached',timeout:10000});
  await page.waitForFunction(()=>document.querySelector('#nav')?.childElementCount>0,{},{timeout:15000});
  assert.equal(await page.locator('#view').count(),1);
  await page.locator('#themeBtn').click();
  assert.equal(await page.locator('#view').count(),1);
  assert.deepEqual(errors,[],'Uncaught browser errors');
  console.log(JSON.stringify({status:'PASS',scope:'offline file URL startup, navigation population, theme interaction; external HTTP blocked'}));
} finally {await browser.close();}
