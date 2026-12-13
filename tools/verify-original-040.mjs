import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const doc=JSON.parse(readFileSync(new URL('../docs/ORIGINAL_040_RECOVERY.json',import.meta.url),'utf8'));
const seen=new Set();
for(const f of doc.originalTransfer){
 assert.match(f.archivePath,/^[A-Za-z0-9_.\/-]+$/);assert.ok(!f.archivePath.split('/').includes('..'));assert.equal(f.repositoryPath,'original/040/'+f.archivePath);assert.ok(!seen.has(f.archivePath));seen.add(f.archivePath);
 const bytes=readFileSync(new URL('../'+f.repositoryPath,import.meta.url));
 if(f.bytes!==undefined)assert.equal(bytes.length,f.bytes,f.repositoryPath);
 assert.equal(createHash('sha256').update(bytes).digest('hex'),f.sha256,f.repositoryPath);
 assert.equal(createHash('sha1').update('blob '+bytes.length+'\0').update(bytes).digest('hex'),f.gitBlobSha1,f.repositoryPath);
}
const modules=doc.originalTransfer.filter(x=>/^src\/[^/]+\.js$/.test(x.archivePath));
assert.equal(modules.length,36);
console.log(JSON.stringify({status:'PASS',originalFiles:seen.size,javascriptModules:modules.length,archiveComplete:false}));
