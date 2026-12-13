import { readFileSync } from 'node:fs';
const path = new URL('../docs/RELEASE_STATUS.json',import.meta.url);
const required=['originalArchiveAvailable','archiveManifestReconciled','originalSourcesComplete','originalNodeTestsRerun','originalLegacyTestsRerun','fullBrowserAcceptance','liveProviderAcceptance','nativeWindowsStorageAcceptance','licenseReviewComplete','manualApproval'];
try {
  const s=JSON.parse(readFileSync(path,'utf8'));
  const blockers=required.filter(k=>s.checks?.[k]!==true);
  // Intake-only gate intentionally cannot approve a release from self-asserted JSON.
  console.log(JSON.stringify({status:'BLOCKED',release:false,candidate:s.candidate,blockers,reason:'Source-intake branch: independent evidence gate and manual authorization still required'}));
  process.exitCode=2;
} catch {
  console.error('BLOCKED: release status missing or invalid');
  process.exitCode=2;
}
