"""Diagnostic D1 review plan, deliberately not an execution/import format."""
from datetime import date
from model import need

MAX_DAYS_PER_WINDOW=30
GAPS={'potentialGapBoth':('A','B'),'potentialGapA':('A',),'potentialGapB':('B',)}
EXCLUDED=('calendarUnknown','calendarConflict','sessionUnclosed','future','nonTrading','dataOnNonTrading')

def plan(report,source_keys):
    need(report.get('kind')=='archiveCalendarComparison442','calendar comparison required')
    historical=report['origin']['id'] is not None
    rows=report['rows']
    sources={s:{'key':source_keys[s],**report['series'][s.lower()]} for s in ('A','B')}
    groups={s:[] for s in sources}
    for row in rows:
        status=row.get('coverageStatus')
        for side in GAPS.get(status,()):
            cal=row['calendar'];d=row['date']
            need(cal and cal['status']=='trading','completed session evidence required')
            need(row[side.lower()] is None,'a stored candle cannot be in recovery plan')
            peer='B' if side=='A' else 'A'
            peer_row=row[peer.lower()]
            basis='peer-candle-present' if peer_row is not None else 'both-sides-empty'
            reason={'date':d,'calendarRevision':cal['id'],'calendarPublication':cal['publication'],
                    'calendarEvidenceId':cal['evidenceId'],'peerCandlePublication':peer_row.get('publication') if peer_row else None}
            windows=groups[side];prev=windows[-1] if windows else None
            # Never bridge a date not listed as a candidate (including closed days or quality conflicts).
            if (prev and prev['basis']==basis and len(prev['dates'])<MAX_DAYS_PER_WINDOW
                    and date.fromisoformat(d).toordinal()==date.fromisoformat(prev['to']).toordinal()+1):
                prev['to']=d;prev['dates'].append(reason)
            else:
                windows.append({'side':side,'provider':sources[side]['provider'],'basis':basis,
                    'checkMethod':'manual-file' if sources[side]['provider']=='file' else 'manual-provider-check',
                    'from':d,'to':d,'dates':[reason]})
    for s,ws in groups.items():
        sources[s].update(candidateDates=sum(len(w['dates']) for w in ws),windows=len(ws))
    excluded={why:report['coverage']['counts'][why] for why in EXCLUDED}
    return {'kind':'archive-d1-review-plan','version':1,'mode':'historical-reference' if historical else 'manual-review',
        'actionsExecuted':False,'automaticDownload':False,'safeToImportAsJob':False,
        'origin':report['origin'],'window':report['window'],'zone':report['coverage']['zone'],
        'sources':sources,'windows':groups['A']+groups['B'],
        'summary':{'windows':len(groups['A'])+len(groups['B']),
            'providerDates':sum(s['candidateDates'] for s in sources.values()),
            'uniqueDates':sum(report['coverage']['counts'][k] for k in GAPS),'excludedCalendarDates':excluded},
        'guidance':'Recheck current archive and instrument eligibility before manual loading. A completed board session does not prove that the selected instrument traded.'}
