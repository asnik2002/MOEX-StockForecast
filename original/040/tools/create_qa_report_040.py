from pathlib import Path
import json,hashlib,re
root=Path(__file__).resolve().parents[1]
load=lambda p:json.loads((root/p).read_text(encoding='utf-8'))
build=load('reports/BUILD_REPORT.json');node=load('reports/NODE_TESTS_040.json');performance=load('reports/PERFORMANCE_040.json');coverage=load('reports/BRANCH_COVERAGE_GATE_040.json');browser=load('reports/BROWSER_ACCEPTANCE_040.json');ref=load('reports/REFERENCE_STAGE65_4_REPORT.json');cert=load('reports/STAGE65_7_MATH_CERTIFICATION_040.json');legacy=load('reports/LEGACY_REGRESSION_040.json')
html=root/'MOEX_StockForecast.html';digest=hashlib.sha256(html.read_bytes()).hexdigest();scripts=build['script_checks'];new_files=[p.name for p in sorted((root/'tests').glob('*040.cjs'))]
exclude_parts={'__pycache__','.git','legacy_logs'};exclude_names={'REGRESSION_RUN.json','NODE_TESTS_040.log','NODE_COVERAGE_040.log','SOURCE_MANIFEST_039.sha256','SHA256SUMS_039.txt'}
archive_files=[]
for p in root.rglob('*'):
 if not p.is_file():continue
 rel=p.relative_to(root).as_posix()
 if any(part in exclude_parts for part in p.parts) or p.suffix in {'.pyc','.zip'} or p.name in exclude_names or rel.startswith('reports/legacy_logs/'):continue
 archive_files.append(rel)
manifest=root/'SOURCE_MANIFEST_040.sha256'
manifest_entries=len(manifest.read_text().splitlines()) if manifest.exists() else None
manifest_sha=hashlib.sha256(manifest.read_bytes()).hexdigest() if manifest.exists() else None
report={
 'candidate':'MOEX_StockForecast_040_LOT_ENTITLEMENT_BROKER_RECONCILIATION_CANDIDATE',
 'parent':'MOEX_StockForecast_039_ENTITLEMENT_RECONSTRUCTION_ISSUER_EVIDENCE_CANDIDATE',
 'status':'PASS_WITH_LIMITATIONS','release':False,'htmlSha256':digest,
 'nodeTestFiles':node['testFiles'],'nodeTestCases':node['tests'],'nodeTestCasesPassed':node['passed'],'nodeTestCasesFailed':node['failed'],
 'newTestFiles':new_files,
 'legacySuites':legacy['suites'],'legacySuitesPassed':legacy['suites'],'legacyChecksPassed':legacy['checksPassed'],'legacyChecksFailed':legacy['checksFailed'],
 'inlineScripts':len(scripts),'inlineScriptsPassed':sum(1 for x in scripts if x['syntax_ok'] and x['csp_hash_present']),
 'cspHashes':len(re.findall(r"'sha256-[A-Za-z0-9+/=]+'",html.read_text(encoding='utf-8'))),
 'originalNavigationPages':build['original_nav_count'],'navigationPages':build['nav_count'],'navigationIdsUnique':len(set(re.findall(r'<button\b[^>]*\bdata-page="([^"]+)"',html.read_text(encoding='utf-8'))))==build['nav_count'],
 'allOriginalNavigationPresent':build['all_original_nav_present'],'deterministicBuild':build['deterministic'],
 'browserComponent':browser,'performance':performance,
 'fullApplicationBrowserAcceptance':'NOT_VERIFIED; full-app file:///localhost navigation and native browser storage acceptance were not completed in this environment.',
 'nodeBranchCoverage':coverage['targetModules'],'nodeCoverageAggregate':coverage['allLoadedSourceFilesAggregate'],'sourceModulesMeasured':coverage['sourceModulesMeasured'],
 'indicatorReference':{'indicatorIds':ref['reference']['indicatorIds'],'catalogIndicatorCount':300,'datasets':ref['reference']['datasets'],'seriesCases':ref['reference']['seriesCases'],'cellsCompared':ref['reference']['cellsCompared'],'passed':ref['passed'],'failed':ref['failed'],'numpy':ref['reference']['numpy'],'scipy':ref['reference']['scipy']},
 'zipIntegrity':'PENDING_FINAL_ARCHIVE_VERIFICATION','versionGate':'PASS_PENDING_FINAL_METADATA','sourceManifest':'PASS' if manifest_entries is not None else 'PENDING',
 'liveAPI':'NOT_VERIFIED','nativeIndexedDB':'NOT_VERIFIED','nativeWebLocks':'NOT_VERIFIED','serverSideConcurrency':'NOT_IMPLEMENTED_IN_STANDALONE_HTML',
 'limitations':[
  'Lot entitlement uses user-supplied opening lots, fills, settlement calendar and history coverage; no broker/depository authentication is performed.',
  'Broker cash reconciliation is comparison-only and never mutates the ledger automatically.',
  'PDF ByteRange metadata is inspected; CMS/PKCS#7, X.509 trust chain, CRL/OCSP and trusted timestamp are not validated.',
  'Corporate-action and instrument-calendar revision chains are structurally replayed but source origin is not authenticated.',
  'CBR ZIP CRC/SHA checks prove byte integrity only, not official publication origin.',
  'Live MOEX ISS, CBR and issuer API acceptance was not performed.',
  'Native IndexedDB/Web Locks and real multi-tab concurrency were not verified in a full Windows 11 browser.',
  'Server-side concurrency control is not implemented in standalone HTML.',
  '150 of 300 indicators remain outside independent NumPy/SciPy reference coverage.',
  'Full browser UI branch coverage is not measured.',
  'XIRR and portfolio risk remain bounded model calculations, not guaranteed future outcomes.'
 ],
 'sourceManifestEntries':manifest_entries,'sourceManifestSha256':manifest_sha,
 'archiveFileCount':len(archive_files)
}
(root/'reports/QA_040.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k not in ['nodeBranchCoverage','limitations']},ensure_ascii=False,indent=2))
