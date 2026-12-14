import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const root=new URL('../',import.meta.url);
const doc=JSON.parse(readFileSync(new URL('docs/ORIGINAL_040_RECOVERY.json',root),'utf8'));
const hash=(b)=>createHash('sha256').update(b).digest('hex');
const archived=readFileSync(new URL('original/040/SOURCE_MANIFEST_040.sha256',root));
assert.equal(archived.length,41118);
assert.equal(hash(archived),'c4d7b989c973530f00a62bd7b671aafc07c5db212cb0a48d0eec75fba2ade2f8');
const manifest=new Map();
for(const line of archived.toString('utf8').trimEnd().split('\n')){
 const match=/^([a-f0-9]{64})  ([A-Za-z0-9_./-]+)$/.exec(line);
 assert.ok(match,line);assert.ok(!match[2].split('/').some(x=>!x||x==='.'||x==='..'));assert.ok(!manifest.has(match[2]));manifest.set(match[2],match[1]);
}
assert.equal(manifest.size,421);
const seen=new Set();let covered=0;
for(const f of doc.originalTransfer){
 assert.match(f.archivePath,/^[A-Za-z0-9_.\/-]+$/);assert.ok(!f.archivePath.split('/').some(x=>!x||x==='.'||x==='..'));
 assert.equal(f.repositoryPath,'original/040/'+f.archivePath);assert.ok(!seen.has(f.archivePath));seen.add(f.archivePath);
 const bytes=readFileSync(new URL(f.repositoryPath,root));
 if(f.bytes!==undefined)assert.equal(bytes.length,f.bytes,f.repositoryPath);
 assert.equal(hash(bytes),f.sha256,f.repositoryPath);
 assert.equal(createHash('sha1').update('blob '+bytes.length+'\0').update(bytes).digest('hex'),f.gitBlobSha1,f.repositoryPath);
 if(manifest.has(f.archivePath)){assert.equal(f.sha256,manifest.get(f.archivePath),'Archive manifest '+f.archivePath);covered++;}
 else assert.ok(doc.manifest.notCovered.includes(f.archivePath),'Unexpected nonmanifest file '+f.archivePath);
}
const modules=doc.originalTransfer.filter(x=>/^src\/[^/]+\.js$/.test(x.archivePath));
assert.equal(modules.length,36);
assert.ok(seen.has('src/stage35_4_base.html')&&seen.has('tools/build.py')&&seen.has('SOURCE_MANIFEST_040.sha256'));
const tracked=readFileSync(new URL('app/MOEX_StockForecast_040.html',root));
assert.equal(hash(tracked),manifest.get('MOEX_StockForecast.html'));covered++;
const coverage=doc.originalArchiveCoverage;
assert.equal(seen.size,411);
assert.equal(covered,406);
assert.equal(coverage.verifiedPaths,seen.size+1);
assert.equal(coverage.archiveFiles,coverage.verifiedPaths+coverage.excluded.length);
assert.deepEqual([...manifest.keys()].filter(path=>!seen.has(path)&&path!=='MOEX_StockForecast.html').sort(),[...coverage.excluded].sort());
console.log(JSON.stringify({status:'PASS',originalFiles:seen.size,javascriptModules:modules.length,manifestEntries:manifest.size,verifiedPresentManifestEntries:covered,remainingManifestEntries:manifest.size-covered,archiveComplete:false}));
