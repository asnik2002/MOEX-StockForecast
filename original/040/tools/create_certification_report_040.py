from pathlib import Path
import json
root=Path(__file__).resolve().parents[1]
ref=json.loads((root/'reports'/'REFERENCE_STAGE65_4_REPORT.json').read_text())
fixtures=json.loads((root/'tests'/'reference-stage65-4.json').read_text())
ids=[x['id'] for x in fixtures['fixtures'][0]['cases']]
new_ids=ids[-30:]
report={
 'stage':'STAGE65.7','version':'040','status':'PASS_SYNTHETIC_REFERENCE_ONLY',
 'datasets':len(fixtures['fixtures']),'indicatorIds':len(set(ids)),'catalogIndicatorCount':300,
 'seriesCases':ref['reference']['seriesCases'],'cellsCompared':ref['reference']['cellsCompared'],
 'passed':ref['passed'],'failed':ref['failed'],'numpy':ref['reference']['numpy'],'scipy':ref['reference']['scipy'],
 'coverage':f"{len(set(ids))} of 300 catalogue indicators have independent NumPy/SciPy full-series references ({len(set(ids))/3:.1f}%).",
 'newIndicatorIds':new_ids,
 'limitations':['References use synthetic OHLCV data and do not establish predictive value on live markets.','Only the listed 150 of 300 catalogue indicators have independent references.','Numerical parity is tested for three deterministic seeds and declared parameter sets; all parameter combinations are not covered.','NaN and zero-denominator behavior is checked for the tested fixtures only.']
}
(root/'reports'/'STAGE65_7_MATH_CERTIFICATION_040.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
