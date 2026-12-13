const assert=require('node:assert/strict'),D=require('../src/data-policy');
const base={dataSourceProfile:'custom',primaryDataSource:'moex'},enabled=['moex','file','alor','bogus','constructor'],legacy=['bogus','moex','moex','constructor','file','alor','finam'];
let passed=0;function test(name,fn){fn();passed++;}
for(const [name,s,server,expected] of [ ['server',base,true,['moex']],['offline',{...base,dataSourceProfile:'offline'},false,['file']],['manual',{...base,dataSourceMode:'manual'},false,['moex','file','alor']],['no fallback',{...base,dataSourceFallback:false},false,['moex','file','alor']],['file primary',{...base,primaryDataSource:'file'},false,['file']],['profile',{...base,dataSourceProfile:'balanced'},false,['moex','file','alor']]])test(name,()=>assert.deepEqual(D.order(s,enabled,server,legacy),expected));
test('disabled offline',()=>assert.deepEqual(D.order({...base,dataSourceProfile:'offline'},['moex'],false,legacy),[]));
test('disabled server',()=>assert.deepEqual(D.order(base,['file'],true,legacy),[]));
test('invalid queue',()=>assert.deepEqual(D.order({...base,dataSourceMode:'manual'},enabled,false,null),[]));
test('invalid enabled',()=>assert.deepEqual(D.order(base,null,false,legacy),[]));
console.log(JSON.stringify({passed,failed:0}));
