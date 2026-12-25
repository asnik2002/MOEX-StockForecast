const fs=require('fs'),vm=require('vm'),assert=require('node:assert/strict');
const c=vm.createContext({TextDecoder}),s=fs.readFileSync('chartpro/ui.js','utf8');vm.runInContext(s.slice(0,s.indexOf('function sf479ChartPanel')),c);
const meta=Buffer.from(JSON.stringify({series:'x',count:2})),header=Buffer.alloc(8);header.write('SF82');header.writeUInt32LE(meta.length,4);const raw=Buffer.alloc(96);[1,2,2,3,4,5,1,2,3,4,NaN,0].forEach((v,i)=>raw.writeDoubleLE(v,i*8));const packet=Buffer.concat([header,meta,raw]);
const decode=b=>c.sf482DecodeHTTP(b.buffer.slice(b.byteOffset,b.byteOffset+b.length));
assert.equal(JSON.stringify(decode(packet)),JSON.stringify({series:'x',rows:[{t:1,o:2,h:4,l:1,c:3,v:null},{t:2,o:3,h:5,l:2,c:4,v:0}]}));
assert.throws(()=>decode(packet.subarray(0,-1)));const bad=Buffer.from(packet);bad.writeUInt32LE(8193,4);assert.throws(()=>decode(bad));bad.write('BAD!',0);assert.throws(()=>decode(bad));
console.log('PASS raw HTTP codec parity and malformed envelopes');
