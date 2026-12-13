import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import assert from 'node:assert/strict';
const expected = {
  'app/MOEX_StockForecast_040.html': 'f19e328b899d3c0d73e3ab81c6aff18ccc65a1c2256d01f7c1e0c5ba08927bda',
  'docs/reference/MOEX_MASTER_PLAN_4_0_REV2.md': '7c8f7af64e9f4394a3ef1fec3319c4be952a33e92b1ed8a6a297b528c46482a6',
  'docs/reference/REQUIREMENTS_MATRIX.json': '36224ae4964a5863c817f85fd03a404415383b80862cb170c6ce30ae4c6eb0c1'
};
for (const [path,sha] of Object.entries(expected)) {
  const bytes=readFileSync(new URL('../'+path,import.meta.url));
  assert.equal(createHash('sha256').update(bytes).digest('hex'),sha,'Byte integrity: '+path);
  const secret=/(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|sk-[A-Za-z0-9_-]{30,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|(?:password|api[_-]?key|token|secret)\s*[:=]\s*["'][A-Za-z0-9_+/=-]{16,}["'])/i;
  assert.ok(!secret.test(bytes.toString('utf8')),'Possible secret in '+path);
}
console.log(JSON.stringify({status:'PASS',verified:Object.keys(expected).length,scope:'immutable intake bytes and bounded secret heuristic'}));
