const test=require('node:test');const assert=require('node:assert/strict');const D=require('../src/issuer-document-engine.js');
test('DATA-08.11 accepts built-in official domains and explicit issuer allowlist only',()=>{assert.equal(D.parseAllowedUrl('https://www.moex.com/docs/a.pdf').host,'www.moex.com');assert.equal(D.parseAllowedUrl('https://disclosure.example.org/doc.pdf',['example.org']).host,'disclosure.example.org');assert.throws(()=>D.parseAllowedUrl('http://moex.com/a.pdf'),/HTTPS/);assert.throws(()=>D.parseAllowedUrl('https://moex.com.evil.test/a.pdf'),/allowlist/);assert.throws(()=>D.parseAllowedUrl('https://user:pass@moex.com/a.pdf'),/credentials/);assert.throws(()=>D.parseAllowedUrl('https://127.0.0.1/a.pdf'),/public HTTPS/);});
test('DATA-08.11 hashes local document bytes and verifies exact content digest',async()=>{const bytes=new TextEncoder().encode('%PDF-1.7\nfixture');const m=await D.digestIssuerDocumentBytes(bytes,{url:'https://www.moex.com/doc.pdf',issuer:'MOEX',documentId:'D1',contentType:'application/pdf',retrievedAt:'2026-12-12T10:00:00Z'});assert.match(m.sha256,/^[a-f0-9]{64}$/);assert.equal(m.sourceAuthenticated,false);assert.equal((await D.verifyIssuerDocumentSnapshot(m,bytes)).status,'hash-match');assert.equal((await D.verifyIssuerDocumentSnapshot(m,new TextEncoder().encode('different'))).status,'hash-mismatch')});
test('DATA-08.11 fetch blocks off-host redirects and unsupported content',async()=>{const off=async()=>({ok:true,url:'https://evil.example/file.pdf',headers:{get:()=> 'application/pdf'},arrayBuffer:async()=>new ArrayBuffer(4)});await assert.rejects(()=>D.ingestIssuerDocument('https://www.moex.com/file.pdf',{},off),/allowlist/);const html=async()=>({ok:true,url:'https://www.moex.com/file.bin',headers:{get:()=> 'application/octet-stream'},arrayBuffer:async()=>new ArrayBuffer(4)});await assert.rejects(()=>D.ingestIssuerDocument('https://www.moex.com/file.bin',{},html),/content type/)});
test('DATA-08.11 fetch accepts only bounded official-host responses and records provenance conservatively',async()=>{
 let initSeen=null;const bytes=new TextEncoder().encode('%PDF-1.7');const ok=async(url,init)=>{initSeen=init;return{ok:true,status:200,url:'https://www.moex.com/report.pdf',headers:{get:k=>k==='content-type'?'application/pdf':k==='content-length'?String(bytes.length):k==='etag'?'"rev-1"':null},arrayBuffer:async()=>bytes.buffer}};
 const r=await D.ingestIssuerDocument('https://www.moex.com/report.pdf',{timeoutMs:3000},ok);assert.equal(initSeen.redirect,'error');assert.equal(r.originVerified,true);assert.equal(r.sourceAuthenticated,false);assert.equal(r.contentStored,false);assert.equal(r.sourceRevision,'"rev-1"');assert.equal(r.byteLength,bytes.length);
 const noUrl=async()=>({ok:true,status:200,url:'',headers:{get:k=>k==='content-type'?'text/plain':null},arrayBuffer:async()=>new TextEncoder().encode('x').buffer});const u=await D.ingestIssuerDocument('https://www.moex.com/report.txt',{},noUrl);assert.equal(u.originVerified,false);
});
test('DATA-08.11 document ingestion enforces declared size, response type and transport status',async()=>{
 const tooLarge=async()=>({ok:true,status:200,url:'https://www.moex.com/a.pdf',headers:{get:k=>k==='content-type'?'application/pdf':k==='content-length'?'999999':null},arrayBuffer:async()=>new ArrayBuffer(4)});
 await assert.rejects(()=>D.ingestIssuerDocument('https://www.moex.com/a.pdf',{maxBytes:1024},tooLarge),/size limit/);
 const badStatus=async()=>({ok:false,status:404,url:'https://www.moex.com/a.pdf',headers:{get:()=>null},arrayBuffer:async()=>new ArrayBuffer(0)});
 await assert.rejects(()=>D.ingestIssuerDocument('https://www.moex.com/a.pdf',{},badStatus),/HTTP 404/);
});
test('DATA-08.11 rejects malformed evidence, oversized local files and invalid metadata',async()=>{
 await assert.rejects(()=>D.digestIssuerDocumentBytes(new Uint8Array(0),{url:'https://www.moex.com/a.pdf'}),/Invalid issuer document/);
 await assert.rejects(()=>D.digestIssuerDocumentBytes(new Uint8Array(10*1024*1024+1),{url:'https://www.moex.com/a.pdf'}),/Invalid issuer document/);
 await assert.rejects(()=>D.digestIssuerDocumentBytes(new Uint8Array([1]),{url:'https://www.moex.com/a.pdf',retrievedAt:'not-a-date'}),/Invalid retrieval timestamp/);
 const meta=await D.digestIssuerDocumentBytes(new Uint8Array([1]),{url:'https://www.moex.com/a.pdf'});
 assert.equal((await D.verifyIssuerDocumentSnapshot(meta)).status,'hash-present-not-reverified');
 await assert.rejects(()=>D.verifyIssuerDocumentSnapshot({...meta,sha256:'bad'}),/Invalid issuer document evidence/);
});
test('DATA-08.11 enforces caller cancellation and request timeout',async()=>{
 const ac=new AbortController();ac.abort();const never=async(_u,init)=>{if(init.signal.aborted)throw Error('aborted');return{}};
 await assert.rejects(()=>D.ingestIssuerDocument('https://www.moex.com/a.pdf',{signal:ac.signal},never),/cancelled/);
 const waiting=async(_u,init)=>new Promise((resolve,reject)=>init.signal.addEventListener('abort',()=>reject(Error('aborted')),{once:true}));
 await assert.rejects(()=>D.ingestIssuerDocument('https://www.moex.com/a.pdf',{timeoutMs:1000},waiting),/timed out/);
});
