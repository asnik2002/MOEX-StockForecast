const a=require('node:assert/strict'),D=require('../src/data-policy');
const date='2026-11-20',expected={provider:'moex',ticker:'SBER',board:'TQBR',marketGroup:'shares'},p={...expected,status:'observed',tradeDate:date,requestFrom:date,requestTo:date,retrievedAt:'2026-11-21T00:00:00Z'},row={date,board:'TQBR',sf4Provenance:p};
a.equal(D.validateRepairProvenance(row,date,expected),row);
for(const [k,v] of Object.entries({provider:'alor',ticker:'GAZP',board:'TQTF',marketGroup:'bonds',status:'legacy-cache',tradeDate:'wrong',requestFrom:'wrong',requestTo:'wrong',retrievedAt:'wrong'}))a.throws(()=>D.validateRepairProvenance({...row,sf4Provenance:{...p,[k]:v}},date,expected));
a.throws(()=>D.validateRepairProvenance({...row,board:'TQTF'},date,expected));a.throws(()=>D.validateRepairProvenance(row,date,{}));console.log('12 provenance assertions passed');
