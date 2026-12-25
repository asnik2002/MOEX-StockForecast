/* Real browser smoke; local fixture HTTP only, never attached to user's database. */
const fs=require('node:fs'),path=require('node:path'),http=require('node:http'),assert=require('node:assert/strict'),{pathToFileURL}=require('node:url');
const {chromium}=require('playwright');
const file=path.join(__dirname,'../dist/MOEX_StockForecast_040_4_78.html');
(async()=>{
 const server=http.createServer((req,res)=>{if(req.url==='/'){res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'});res.end(fs.readFileSync(file));}else{res.writeHead(404);res.end('fixture only')}});
 await new Promise(r=>server.listen(0,'127.0.0.1',r));
 let browser;
 try{
  browser=await chromium.launch({headless:true,...(process.env.CHROMIUM_PATH?{executablePath:process.env.CHROMIUM_PATH}:{} )});
  for(const mode of ['http','file']){
   const context=await browser.newContext({viewport:{width:1366,height:900}});
   const page=await context.newPage();const errors=[],requests=[],violations=[];
   await page.addInitScript(()=>{window.__testCsp=[];document.addEventListener('securitypolicyviolation',e=>window.__testCsp.push({directive:e.effectiveDirective,blocked:e.blockedURI}));});
   page.on('pageerror',e=>errors.push(e.message.slice(0,180)));
   await context.route('https://**/*',route=>{requests.push(route.request().url().split('?')[0]);return route.abort()});
   await page.goto(mode==='http'?'http://127.0.0.1:'+server.address().port+'/':pathToFileURL(file).href,{waitUntil:'domcontentloaded'});
   await page.waitForFunction(()=>!!window.SF4ISS&&!!document.querySelector('#view')&&typeof window.modal==='function',null,{timeout:20000});
   await page.waitForTimeout(700);
   console.log(mode,'title',await page.title(),'initial errors',errors,'initial CSP',await page.evaluate(()=>window.__testCsp));
   assert.ok(await page.evaluate(()=>typeof SF4ISS.parseMoexStockCalendar==='function'));
   const before=requests.length;const blocked=await page.evaluate(async()=>{try{await fetch('https://example.com/audit-denied');return false}catch{return true}});
   assert.equal(blocked,true);assert.ok(!requests.slice(before).some(x=>x.includes('example.com')));
   await page.waitForTimeout(100);
   assert.ok(await page.evaluate(()=>window.__testCsp.some(x=>x.directive==='connect-src'&&x.blocked.includes('example.com'))));
   // Built-in URL allowlisted (network stub aborts; request observed).
   await page.evaluate(async()=>{try{await fetch('https://iss.moex.com/iss/index.json')}catch{}});
   assert.ok(requests.some(x=>x.includes('iss.moex.com')));
   const preInjection=await page.evaluate(()=>window.__testCsp);assert.deepEqual(preInjection.filter(x=>x.directive==='style-src-attr'),[],'unexpected UI style attribute violation before negative probe');
   // Confirm arbitrary injected inline CSS is blocked, CSSOM property still works.
   const css=await page.evaluate(()=>{const e=document.createElement('div');e.setAttribute('style','width:317px');document.body.append(e);const blocked=getComputedStyle(e).width!=='317px';e.style.width='319px';const ok=getComputedStyle(e).width==='319px';e.remove();return {blocked,ok}});
   assert.deepEqual(css,{blocked:true,ok:true});
   // Modal actual implementation with initiator, loop and Escape.
   await page.evaluate(()=>{const b=document.createElement('button');b.id='auditInitiator';b.textContent='Audit';document.body.append(b);b.focus();modal('Audit','<button id="auditLast">Last</button>',()=>{});});
   await page.waitForTimeout(100);
   await page.locator('#auditLast').focus();await page.keyboard.press('Tab');assert.equal(await page.evaluate(()=>document.activeElement.id),'modalClose');
   await page.keyboard.press('Escape');await page.waitForTimeout(100);assert.equal(await page.evaluate(()=>document.activeElement.id),'auditInitiator');
   await page.locator('#auditInitiator').evaluate(e=>e.remove());
   assert.notEqual(await page.locator('#modal').getAttribute('aria-describedby'),'modalBody');
   // Portfolio primary navigation, then chart iframe initialization.
   const port=page.locator('#nav button[data-page="portfolio"]');await port.click();await page.waitForTimeout(350);
   assert.equal(await port.getAttribute('aria-current'),'page');
   console.log(mode,'portfolio aria-current PASS');
   const graph=page.locator('#nav button[data-page="graphs"]');
   if(await graph.count()&&await graph.isVisible()){await graph.click();await page.waitForTimeout(500);}
   let iframe=page.locator('#stockChartsFrame');
   if(!await iframe.count()){await page.evaluate(()=>{const f=typeof graphsPage==='function'?graphsPage:null;if(f)f(document.querySelector('#view'))});await page.waitForTimeout(500);}
   console.log(mode,'iframe count',await iframe.count());assert.equal(await iframe.count(),1,'embedded chart must render in standalone fixture');
   if(await iframe.count()){const frame=page.frames().find(f=>f.url()==='about:srcdoc');await frame.waitForFunction(()=>document.querySelector('canvas')||document.querySelector('button'));const styles=await frame.evaluate(()=>({scripts:document.scripts.length,styles:document.querySelectorAll('style').length,body:getComputedStyle(document.body).backgroundColor,violations:window.__testCsp||[]}));console.log(mode,'chart iframe',styles);assert.ok(styles.scripts>=2);assert.ok(styles.styles>=3);}
   await page.waitForFunction(()=>SF69CSP.parentCheckedAt!==null&&SF69CSP.frameCheckedAt!==null,null,{timeout:20000});
   const integrity=await page.evaluate(()=>({...SF69CSP,checkFrame:undefined}));
   console.log(mode,'integrity',integrity);assert.equal(integrity.unusedHashes,0);assert.equal(integrity.unusedStyleHashes,0);assert.equal(integrity.mismatches,0);assert.equal(integrity.frameMismatches,0);assert.equal(integrity.styleMismatches,0);assert.equal(integrity.frameStyleMismatches,0);
   const actual=await page.evaluate(()=>window.__testCsp);console.log(mode,'CSP events',actual,'runtime errors',errors);
   const unexpected=actual.filter(x=>!x.blocked.includes('example.com')&&!(x.directive==='style-src-attr'&&x.blocked==='inline'));
   assert.deepEqual(unexpected,[]);assert.deepEqual(errors,[]);
   // Negative dynamic script (must never execute) / style insertion, observer catches both.
   const initial=await page.evaluate(()=>SF69CSP.dynamicMismatches);
   await page.evaluate(()=>{const x=document.createElement('script');x.textContent='window.__auditUnexpectedExecuted=true';document.body.append(x);x.remove();const y=document.createElement('style');y.textContent='body{outline:7px solid red}';document.body.append(y);y.remove()});
   await page.waitForFunction(n=>SF69CSP.dynamicMismatches>=n+2,initial,{timeout:10000});
   assert.equal(await page.evaluate(()=>!!window.__auditUnexpectedExecuted),false);
   await context.close();
  }
 }finally{if(browser)await browser.close();server.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
