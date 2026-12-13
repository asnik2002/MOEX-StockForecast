const test=require('node:test');
const assert=require('node:assert/strict');
const M=require('../src/multicurrency-engine.js');
const today=new Date().toISOString().slice(0,10),[y,m,d]=today.split('-');
const ddmmyyyy=d+'.'+m+'.'+y;
const xml=`<?xml version="1.0" encoding="windows-1251"?><ValCurs Date="${ddmmyyyy}" name="Foreign Currency Market"><Valute ID="R01235"><NumCode>840</NumCode><CharCode>USD</CharCode><Nominal>1</Nominal><Name>US Dollar</Name><Value>90,1234</Value><VunitRate>90,1234</VunitRate></Valute><Valute ID="R01239"><NumCode>978</NumCode><CharCode>EUR</CharCode><Nominal>1</Nominal><Name>Euro</Name><Value>98,5000</Value><VunitRate>98,5000</VunitRate></Valute><Valute ID="R01375"><NumCode>156</NumCode><CharCode>CNY</CharCode><Nominal>10</Nominal><Name>Yuan</Name><Value>125,0000</Value></Valute></ValCurs>`;
test('DATA-08/FX-037 parses official CBR daily XML and normalizes nominal quotes to one currency unit',()=>{
 const retrievedAt=new Date().toISOString(),r=M.parseCbrDailyXml(xml,['USD','EUR','CNY'],retrievedAt);
 assert.equal(r.baseCurrency,'RUB');assert.equal(r.rateDate,today);assert.equal(r.rows.length,3);
 assert.equal(r.rows.find(x=>x.currency==='USD').basePerUnit,90.1234);
 assert.equal(r.rows.find(x=>x.currency==='CNY').basePerUnit,12.5);
 assert.equal(r.rows[0].knownAt,retrievedAt);assert.equal(r.rows[0].pointInTimeHistoricalSafe,false);assert.equal(r.originVerified,false);
 const moscowNextDay=xml.replace(ddmmyyyy,'13.12.2026');assert.doesNotThrow(()=>M.parseCbrDailyXml(moscowNextDay,['USD'],'2026-12-12T22:30:00Z'));
});
test('DATA-08/FX-037 parser rejects DTD/entity expansion, duplicate currencies and missing requested rates',()=>{
 assert.throws(()=>M.parseCbrDailyXml('<!DOCTYPE x [<!ENTITY e "x">]><ValCurs Date="'+ddmmyyyy+'"></ValCurs>',['USD']),/Invalid or oversized/);
 assert.throws(()=>M.parseCbrDailyXml(xml.replace('</ValCurs>','<Valute><CharCode>USD</CharCode><Nominal>1</Nominal><VunitRate>90</VunitRate></Valute></ValCurs>'),['USD']),/Duplicate CBR/);
 assert.throws(()=>M.parseCbrDailyXml(xml,['GBP']),/missing requested/);
 assert.throws(()=>M.parseCbrDailyXml(xml,['RUB']),/Invalid or duplicate/);
 assert.throws(()=>M.parseCbrDailyXml(xml.replace('<VunitRate>90,1234</VunitRate>','<VunitRate>99,9999</VunitRate>'),['USD']),/inconsistent CBR/);
});
test('DATA-08/FX-037 fetch adapter uses fixed HTTPS host and records retrieval time conservatively',async()=>{
 const old=global.fetch;let requested='';global.fetch=async(url,init)=>{requested=String(url);assert.equal(init.method,'GET');return{ok:true,status:200,url:'https://www.cbr.ru/scripts/XML_daily.asp?date_req='+encodeURIComponent(d+'/'+m+'/'+y),headers:{get:()=>null},text:async()=>xml}};
 try{const r=await M.fetchCbrDailyFx(today,['USD','EUR'],{maxAgeDays:0});assert.match(requested,/^https:\/\/www\.cbr\.ru\/scripts\/XML_daily\.asp\?/);assert.equal(r.originVerified,true);assert.equal(r.rows.length,2);assert.ok(Date.parse(r.knownAt));assert.equal(r.rows[0].knownAt,r.retrievedAt);}
 finally{global.fetch=old;}
});
test('DATA-08/FX-037 fetch adapter rejects off-host redirects, stale rates and oversized payloads',async()=>{
 const off=async()=>({ok:true,status:200,url:'https://evil.example/data',headers:{get:()=>null},text:async()=>xml});
 await assert.rejects(()=>M.fetchCbrDailyFx(today,['USD'],{},off),/redirected outside/);
 const stale=xml.replace(ddmmyyyy,'01.01.2020'),staleFetch=async()=>({ok:true,status:200,url:'https://www.cbr.ru/scripts/XML_daily.asp',headers:{get:()=>null},text:async()=>stale});
 await assert.rejects(()=>M.fetchCbrDailyFx(today,['USD'],{maxAgeDays:1},staleFetch),/stale or future/);
 const large=async()=>({ok:true,status:200,url:'https://www.cbr.ru/scripts/XML_daily.asp',headers:{get:()=>null},text:async()=>xml+' '.repeat(3000)});
 await assert.rejects(()=>M.fetchCbrDailyFx(today,['USD'],{maxResponseBytes:1024},large),/exceeds size limit/);
});
