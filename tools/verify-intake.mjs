import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import assert from 'node:assert/strict';
const expected = {
  'app/MOEX_StockForecast_040.html': 'f19e328b899d3c0d73e3ab81c6aff18ccc65a1c2256d01f7c1e0c5ba08927bda',
  'docs/reference/MOEX_MASTER_PLAN_4_0_REV2.md': '7c8f7af64e9f4394a3ef1fec3319c4be952a33e92b1ed8a6a297b528c46482a6',
  'docs/reference/REQUIREMENTS_MATRIX.json': '36224ae4964a5863c817f85fd03a404415383b80862cb170c6ce30ae4c6eb0c1',
  'docs/reference/legacy/AGENTS.md': '3d546534e5f2b130ec8d717f02bfc76f736ca31b8f7fa5780bdff1f586c0adba',
  'docs/reference/legacy/REQUIREMENTS.md': '15ceb6e762c61c692b261c0ec9a6f2852734a28fe33db79568f5733629c62662',
  'docs/reference/legacy/ROADMAP.md': '7a76253b65f89040ba35a4109a52773318ac7f872b83b237ae7149607ab926eb',
  'docs/reference/MOEX_040_SHA256.txt': '4461df5b931da3dd4b62622a3695891a25015786fe7e051c81182c491b2d4ef0',
  'docs/MOEX_040_ARCHIVE_VERIFY.json': '1825a502b82c4d1db552b19e2ae0a5c9a193041dfcce8e7d9d3ab102bac394c8',
  'docs/reference/MOEX_StockForecast_037_ARCHIVE_SHA256.txt': '8b04c43ad4369818985cfb7246c0fb01300db72bdd2fa3a84b0b03f08c925cde',
  'docs/reference/RELEASE_GATE_038.json': '360f70088125a6656235dcc1b815771f751038094bacb40ddfe20a80226bb2d5',
  'docs/reference/QA_036.json': 'f2af205d5f5502b8dc10880c8f40317e6c62ac026bfe407c0b3bd83aa316a935',
  'docs/reference/QA_040.json': '374dfbf8c7711777c1a11237305b68e09b722d86ca99a1be52ff0bafe62ccbc3',
  'docs/reference/PERFORMANCE_038.json': '5bf4baf41572a49aada08e37567caf6da6126e9ea0c50da1351f23c7d8d26be9',
  'docs/reference/evidence-ensemble-default.json': '05813618f3a0f7e8ae0023f0634419cf619e5d366e72f29d66825f210b55f639'
};
for (const [path,sha] of Object.entries(expected)) {
  const bytes=readFileSync(new URL('../'+path,import.meta.url));
  assert.equal(createHash('sha256').update(bytes).digest('hex'),sha,'Byte integrity: '+path);
  const secret=/(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|sk-[A-Za-z0-9_-]{30,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|(?:password|api[_-]?key|token|secret)\s*[:=]\s*["'][A-Za-z0-9_+/=-]{16,}["'])/i;
  assert.ok(!secret.test(bytes.toString('utf8')),'Possible secret in '+path);
}
console.log(JSON.stringify({status:'PASS',verified:Object.keys(expected).length,scope:'immutable intake bytes and bounded secret heuristic'}));
