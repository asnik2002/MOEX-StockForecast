"""Compact calendar diagnostics and read-only remediation queue. Pure functions."""
from collections import Counter
from model import digest,need
from history_compare441 import FIELDS,DIMS

GAPS={'potentialGapBoth':('A','B'),'potentialGapA':('A',),'potentialGapB':('B',)}
EXCLUDED={'calendarUnknown','calendarConflict','sessionUnclosed','future','nonTrading','dataOnNonTrading'}
def candle(v):
    if v is None:return None
    values={k:v.get(k) for k in (*FIELDS,*DIMS)}
    return {'valueSha256':digest(values),'revisionSha256':digest(v),'publication':v['publication'],
            'knownAt':v['knownAt'],'close':v['close']}
def compact(report,criteria):
    need(report['kind']=='archiveCalendarComparison442','calendar-backed comparison required')
    rows=[];queue=[];counts={s:Counter() for s in ('A','B')}
    for r in report['rows']:
        d=r['date'];state=r['coverageStatus'];a=candle(r['a']);b=candle(r['b']);cal=r['calendar']
        rows.append({'date':d,'calendarState':state,'calendar':cal,'a':a,'b':b,'comparisonStatus':r['status'],
                     'differences':r['differences'],'incompleteFields':r['incompleteFields']})
        for side,own,peer in [('A',a,b),('B',b,a)]:
            key=criteria['key'+side]
            if state in GAPS and side in GAPS[state]:
                label='potential-gap-peer' if peer else 'potential-gap-both'
                action='verify-instrument-eligibility-and-source' if peer else 'verify-calendar-and-instrument-trading'
            elif state=='dataOnNonTrading' and own:
                label='data-on-nontrading';action='investigate-calendar-and-source'
            elif state in ('calendarUnknown','calendarConflict'):
                label=state;action='review-calendar-only'
            elif state in ('sessionUnclosed','future'):
                label=state;action=None
            elif own and r['status'] in ('different','notComparable'):
                label='source-disagreement';action='compare-source-dimensions-and-revisions'
            elif own:
                label='present';action=None
            elif state=='nonTrading':
                label='nontrading';action=None
            else:
                label='excluded';action=None
            counts[side][label]+=1
            if action:
                binding={'date':d,'key':key,'side':side,'reason':label,'calendar':cal,
                         'own':own,'peer':peer,'action':action}
                queue.append({'id':digest(binding),**binding,'state':'review-only','mayWrite':False})
    eligible=[r for r in rows if r['calendarState'] in (*GAPS,'presentBoth')]
    readiness={}
    for side in ('A','B'):
        present=sum(r[side.lower()] is not None for r in eligible)
        readiness[side]={'completedBoardSessions':len(eligible),'present':present,'potentialMissing':len(eligible)-present,
                        'boardSessionCoveragePct':round(100*present/len(eligible),4) if eligible else None,
                        'calendarUnknownOrConflict':sum(r['calendarState'] in ('calendarUnknown','calendarConflict') for r in rows),
                        'nonComparableDates':sum(r['comparisonStatus']=='notComparable' for r in rows),
                        'datesWithIncompleteFields':sum(bool(r['incompleteFields']) for r in rows),
                        'modelAcceptance':'not-assessed'}
    # Snapshot-specific plan hash. No client-submitted task is ever executable.
    doc={'kind':'moex-d1-remediation451','criteria':criteria,'origin':report['origin'],
         'series':report['series'],'coverage':report['coverage'],'sourceCounts':{s:dict(c) for s,c in counts.items()},
         'dates':rows,'queue':queue,'modelDataDiagnostics':readiness,'readOnly':True,'actionsExecuted':False,
         'note':'Calendar-supported candidate gaps only. A board session does not prove the instrument traded.'}
    return {**doc,'planSha256':digest(doc)}
def compare_plans(old,new):
    need(old['criteria']['originId'] is not None and new['criteria']['originId'] is None,'captured baseline and current snapshot required')
    need({k:v for k,v in old['criteria'].items() if k!='originId'}=={k:v for k,v in new['criteria'].items() if k!='originId'},'comparison scope changed')
    need(new['origin']['publication']>=old['origin']['publication'],'current snapshot predates baseline')
    olddates={r['date']:r for r in old['dates']};newdates={r['date']:r for r in new['dates']}
    need(olddates.keys()==newdates.keys(),'date scope differs')
    changes=[];counts=Counter()
    for d,r in olddates.items():
        n=newdates[d]
        for side in ('a','b'):
            a,b=r[side],n[side]
            state=('newly-present' if not a and b else 'no-longer-visible' if a and not b else
              'value-changed' if a and b and a['valueSha256']!=b['valueSha256'] else
              'revision-changed' if a and b and a['revisionSha256']!=b['revisionSha256'] else
              'unchanged-present' if a else 'still-absent')
            counts[state]+=1
            if state not in ('unchanged-present','still-absent') or r['calendarState']!=n['calendarState'] or r['calendar']!=n['calendar']:
                changes.append({'date':d,'side':side.upper(),'state':state,'before':a,'after':b,
                                'calendarBefore':r['calendarState'],'calendarAfter':n['calendarState'],
                                'calendarEvidenceBefore':r['calendar'],'calendarEvidenceAfter':n['calendar']})
    return {'kind':'moex-d1-remediation-delta451','baselineSha256':old['planSha256'],'currentSha256':new['planSha256'],
        'baselineOrigin':old['origin'],'currentOrigin':new['origin'],'counts':dict(counts),'changes':changes,
        'remainingQueue':new['queue'],'readOnly':True,'actionsExecuted':False,
        'note':'Newly present is not proof of authenticity, nor authorization to overwrite or import.'}

def classify(n,actual,links,bad,migration,provider,sync):
    if bad or n!=actual or len(links)>1:return 'inconsistent','integrity-or-receipt-discrepancy'
    if links:return 'linked','import-receipt'
    if sync:return 'unlinked','sync-receipt-present'
    if migration:return 'unlinked','migration-flag'
    if provider=='file':return 'unlinked','file-without-import-journal'
    return 'unlinked','other-without-import-journal'
