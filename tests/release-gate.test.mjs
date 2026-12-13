import test from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
test('source intake cannot authorize a release',()=>{
  const r=spawnSync(process.execPath,[fileURLToPath(new URL('../tools/release-gate.mjs',import.meta.url))],{encoding:'utf8'});
  assert.equal(r.status,2);
  const s=JSON.parse(r.stdout);
  assert.equal(s.status,'BLOCKED');
  assert.equal(s.release,false);
  assert.ok(s.blockers.includes('originalArchiveAvailable'));
  assert.ok(s.blockers.includes('manualApproval'));
});
