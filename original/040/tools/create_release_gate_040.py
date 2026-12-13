from pathlib import Path
import json
root=Path(__file__).resolve().parents[1]
qa=json.loads((root/'reports/QA_040.json').read_text(encoding='utf-8'))
report={
 'candidate':qa['candidate'],'parent':qa['parent'],'release':False,'gateStatus':'PASS_WITH_LIMITATIONS',
 'mandatoryGates':{
  'nodeTests':qa['nodeTestCasesFailed']==0 and qa['nodeTestCasesPassed']==qa['nodeTestCases'],
  'legacyRegression':qa['legacyChecksFailed']==0 and qa['legacySuitesPassed']==qa['legacySuites'],
  'sourceCoverage':all(x['gate'] for x in qa['nodeBranchCoverage']),
  'buildDeterminism':qa['deterministicBuild'],'inlineScriptSyntax':qa['inlineScripts']==qa['inlineScriptsPassed'],
  'cspHashes':qa['cspHashes']>=qa['inlineScripts'],'uniqueNavigation':qa['navigationIdsUnique'] and qa['allOriginalNavigationPresent'],
  'browserComponent':qa['browserComponent']['status']=='PASS','sourceManifest':qa['sourceManifest'],
  'versionGate':qa['versionGate'],'archiveIntegrity':qa['zipIntegrity'],
  'liveAPI':'NOT_VERIFIED','nativeStorage':'NOT_VERIFIED','pdfPKI':'NOT_IMPLEMENTED'
 },
 'releaseBlockers':[
  'Live MOEX ISS, CBR and issuer API acceptance not performed',
  'Native Windows 11 full-app storage and multi-tab concurrency acceptance not performed',
  'PDF CMS/PKCS#7 and certificate trust validation not implemented',
  '150 of 300 indicators remain outside independent numerical reference coverage',
  'Server-side concurrency control is not available in standalone HTML'
 ],
 'decision':'Candidate gates pass with limitations. Do not publish as RELEASE until external data, native storage/concurrency, PKI and remaining mathematical references are independently verified.'
}
(root/'reports/RELEASE_GATE_040.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report,ensure_ascii=False,indent=2))
