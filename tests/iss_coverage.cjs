/* V8 coverage of original extracted ISS source, not the test harness. */
const fs=require('node:fs'),os=require('node:os'),path=require('node:path'),cp=require('node:child_process');
const html=fs.readFileSync(path.join(__dirname,'../dist/MOEX_StockForecast_040_4_78.html'),'utf8');
const src=html.match(/<script id="sf4-iss-source">([\s\S]*?)<\/script>/)[1];
const dir=fs.mkdtempSync(path.join(os.tmpdir(),'iss-cov-'));
const names=['day','dayCount','blockRows','parseMoexDividendHistory','parseMoexStockCalendar','resolveInstrumentSettlement','safeRequestPath','clean','normalizeISSUpdated','requireCalendarVersion','fetchMoexSettlementCodes','fetchMoexStockCalendar','fetchMoexDividendHistory','validateEnvelope','readOfficialISS','officialJson'];
try{
 const run=cp.spawnSync(process.execPath,['--test',path.join(__dirname,'test_iss_audit.cjs')],{env:{...process.env,NODE_V8_COVERAGE:dir},encoding:'utf8'});
 process.stdout.write(run.stdout);process.stderr.write(run.stderr);if(run.status!==0)throw Error('Tests failed');
 const script=fs.readdirSync(dir).flatMap(f=>JSON.parse(fs.readFileSync(path.join(dir,f),'utf8')).result).find(x=>x.url.endsWith('/sf4-iss-extracted.cjs'));
 if(!script)throw Error('No actual parser V8 coverage');
 const rows=[];let covered=0,total=0,blockHit=0,blockTotal=0;
 for(const name of names){
  const f=script.functions.find(x=>x.functionName===name);if(!f)throw Error('Missing coverage for '+name);
  const root=f.ranges[0],ranges=script.functions.flatMap(x=>x.ranges).filter(r=>r.startOffset>=root.startOffset&&r.endOffset<=root.endOffset).sort((a,b)=>(a.endOffset-a.startOffset)-(b.endOffset-b.startOffset));
  let hit=0,n=0;for(let i=root.startOffset;i<root.endOffset;i++){if(/\s/.test(src[i]))continue;n++;const r=ranges.find(r=>r.startOffset<=i&&i<r.endOffset);if(r?.count>0)hit++}
  const blocks=f.ranges.slice(1);const bh=blocks.filter(r=>r.count>0).length;covered+=hit;total+=n;blockHit+=bh;blockTotal+=blocks.length;rows.push({function:name,covered:hit,total:n,sourcePercent:+(100*hit/n).toFixed(2),executedSubranges:bh,subranges:blocks.length});
 }
 console.table(rows);const p=100*covered/total;console.log('Selected 16 functions: non-whitespace original source character coverage',p.toFixed(2)+'%; V8 subrange coverage', (100*blockHit/blockTotal).toFixed(2)+'%');console.log('Not whole-module or line/branch coverage; excluded unrelated ISS APIs.');
 if(p<80)throw Error('Selected parser source coverage below 80%');
}finally{fs.rmSync(dir,{recursive:true,force:true})}
