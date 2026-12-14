import {readFileSync,readdirSync,lstatSync,existsSync} from 'node:fs';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {join,relative} from 'node:path';
const root=new URL('../',import.meta.url),read=p=>readFileSync(new URL(p,root)),sha=b=>createHash('sha256').update(b).digest('hex');
const matrix=JSON.parse(read('docs/ORIGINAL_040_MATRIX.json')),doc=JSON.parse(read('docs/ORIGINAL_040_RECOVERY.json'));
const raw=read('original/040/SOURCE_MANIFEST_040.sha256');
assert.equal(raw.length,41118);assert.equal(sha(raw),'c4d7b989c973530f00a62bd7b671aafc07c5db212cb0a48d0eec75fba2ade2f8');
const manifest=new Map();
for(const line of raw.toString('utf8').trimEnd().split('\n')){const m=/^([a-f0-9]{64})  ([A-Za-z0-9_./-]+)$/.exec(line);assert.ok(m,line);assert.ok(!manifest.has(m[2]));manifest.set(m[2],m[1]);}
assert.equal(manifest.size,421);
const valid=p=>typeof p==='string'&&/^[A-Za-z0-9_./-]+$/.test(p)&&!p.split('/').some(x=>!x||x==='.'||x==='..');
const entries=matrix.entries,seen=new Set(),present=new Set(),missing=[],nonManifest=[];
assert.equal(matrix.archiveSha256,doc.archive.sha256);assert.equal(entries.length,427);
const tuples=entries.map(x=>[x.archivePath,x.bytes,x.gitBlobSha1,x.sha256].join('\t')).join('\n');
assert.equal(sha(tuples),'801c1e07222ef4edb304b9d74c44b2106dd56cee87e32ff3ce7faa43e599298d');
assert.equal(sha(tuples),matrix.archiveTupleSha256);
let covered=0;
for(const x of entries){
 assert.ok(valid(x.archivePath));assert.ok(!seen.has(x.archivePath));seen.add(x.archivePath);
 assert.ok(Number.isSafeInteger(x.bytes)&&x.bytes>=0);assert.match(x.gitBlobSha1,/^[a-f0-9]{40}$/);assert.match(x.sha256,/^[a-f0-9]{64}$/);
 if(manifest.has(x.archivePath))assert.equal(x.sha256,manifest.get(x.archivePath),x.archivePath);else nonManifest.push(x.archivePath);
 if(x.status==='EXCLUDED'){assert.equal(x.repositoryPath,null);assert.ok(x.reason);assert.ok(!existsSync(new URL('original/040/'+x.archivePath,root)));missing.push(x.archivePath);continue;}
 assert.equal(x.status,'TRACKED');assert.equal(x.repositoryPath,x.archivePath==='MOEX_StockForecast.html'?'app/MOEX_StockForecast_040.html':'original/040/'+x.archivePath);
 assert.ok(!present.has(x.repositoryPath));present.add(x.repositoryPath);const loc=new URL(x.repositoryPath,root);assert.ok(lstatSync(loc).isFile(),x.repositoryPath);
 const b=read(x.repositoryPath);assert.equal(b.length,x.bytes,x.repositoryPath);assert.equal(sha(b),x.sha256,x.repositoryPath);assert.equal(createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex'),x.gitBlobSha1,x.repositoryPath);
 if(manifest.has(x.archivePath))covered++;
}
assert.equal(present.size,412);assert.equal(covered,406);assert.equal(missing.length,15);
assert.deepEqual(missing.sort(),[...doc.originalArchiveCoverage.excluded].sort());assert.deepEqual(nonManifest.sort(),[...doc.manifest.notCovered].sort());
assert.deepEqual([...manifest.keys()].filter(x=>!seen.has(x)),[]);
const base=fileURLToPath(new URL('original/040/',root));const found=[];
function walk(p){for(const e of readdirSync(p,{withFileTypes:true})){const q=join(p,e.name);if(e.isDirectory())walk(q);else{assert.ok(e.isFile(),q);found.push('original/040/'+relative(base,q).split('\\').join('/'));}}}walk(base);
assert.deepEqual(found.sort(),[...present].filter(x=>x.startsWith('original/040/')).sort());
const matrixBy=new Map(entries.map(x=>[x.archivePath,x]));
assert.equal(doc.originalTransfer.length,411);
for(const x of doc.originalTransfer){const y=matrixBy.get(x.archivePath);assert.ok(y);for(const k of ['repositoryPath','bytes','sha256','gitBlobSha1'])assert.equal(x[k],y[k],x.archivePath+' '+k);}
assert.equal(entries.filter(x=>x.status==='TRACKED'&&/^tests\/[^/]+\.cjs$/.test(x.archivePath)).length,118);
console.log(JSON.stringify({status:'PASS',archiveEntries:427,verifiedTracked:412,verifiedPresentManifestEntries:406,excluded:15,archiveComplete:false}));
