from pathlib import Path
import json
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
report={'status':'FAIL','checks':[],'pageErrors':[],'consoleErrors':[],'expectedBlockedExternal':[]}
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    context=browser.new_context(viewport={'width':1500,'height':1100},locale='ru-RU')
    page=context.new_page()
    page.route('https://**/*',lambda route:route.abort())
    page.on('pageerror',lambda e:report['pageErrors'].append(str(e)))
    page.on('console',lambda m:report['expectedBlockedExternal'].append(m.text) if m.type=='error' and 'net::ERR_FAILED' in m.text else report['consoleErrors'].append(m.text) if m.type=='error' else None)
    page.evaluate("(()=>{const U=window.URL;window.URL=new Proxy(U,{construct(t,a){if(a.length>1&&(a[1]==='about:blank'||a[1]===''))a[1]='http://127.0.0.1:8765/';return Reflect.construct(t,a)}})})()")
    page.set_content((ROOT/'MOEX_StockForecast.html').read_text(encoding='utf-8'),wait_until='domcontentloaded',timeout=30000)
    page.wait_for_function("typeof SF4Multi==='object'&&typeof SF4Dividend==='object'&&typeof SF4ISS==='object'",timeout=15000)
    # Directly exercise temporal FX, Backtesting risk, corporate action and instrument settlement APIs in Chromium.
    api=page.evaluate("""()=>{
      const fx=[
       {currency:'USD',rateDate:'2026-01-01',basePerUnit:90,knownAt:'2026-01-01T10:00:00Z',source:'fixture'},
       {currency:'USD',rateDate:'2026-01-02',basePerUnit:91,knownAt:'2026-01-03T10:00:00Z',source:'fixture'}
      ];
      const marks=SF4Multi.buildHistoricalFxMarks(fx,['2026-01-01','2026-01-02','2026-01-03'],['USD'],'RUB',{cutoffs:['2026-01-01T23:59:59Z','2026-01-02T23:59:59Z','2026-01-03T23:59:59Z']});
      const bt=SF4Multi.riskFromBacktest({id:'BT-UI',baseCurrency:'RUB',equity:[{date:'2026-01-01',value:100},{date:'2026-01-02',value:110},{date:'2026-01-03',value:99}]},{minObservations:2});
      const actions=SF4Dividend.eligibleCorporateActions([{id:'D1',ticker:'AAA',type:'DIVIDEND',amount:2,currency:'RUB',announcementDate:'2026-01-01',knownAt:'2026-01-01T10:00:00Z',exDate:'2026-01-02',recordDate:'2026-01-03',paymentDate:'2026-01-10',source:'fixture'}],'2026-01-05');
      const cal={schema:'moex-stockforecast.instrument-settlement-calendar',schemaVersion:1,complete:true,source:'fixture',sessions:[{tradeDate:'2026-01-02',settleCode:'T1',market:'shares',board:'TQBR',currency:'RUB',ticker:'AAA',settlementDate:'2026-01-05'}]};
      const settle=SF4ISS.resolveInstrumentSettlement({tradeDate:'2026-01-02',settleCode:'T1',market:'shares',board:'TQBR',currency:'RUB',ticker:'AAA'},cal);
      return {fx:marks.marks.map(x=>x.fx.USD),fxKnownAt:marks.audit[1].rates[0].knownAt,bt:{observations:bt.observations,maxDrawdownPct:bt.maxDrawdownPct},eligible:actions.eligible.map(x=>x.id),settlement:settle.settlementDate};
    }""")
    assert api['fx']==[90,90,91]
    assert api['fxKnownAt']=='2026-01-01T10:00:00Z'
    assert api['bt']['observations']==2 and api['bt']['maxDrawdownPct']>0
    assert api['eligible']==['D1'] and api['settlement']=='2026-01-05'
    report['checks'].append('point_in_time_fx_and_backtest_risk_api_in_chromium')
    page.locator('[data-page="portfolioLab"]').click(force=True)
    profile={
      'base':'RUB','asOf':'2026-01-03',
      'rows':[
        {'id':'1','date':'2026-01-01','type':'DEPOSIT','currency':'RUB','amount':100000},
        {'id':'2','date':'2026-01-01','type':'FX','currency':'RUB','amount':90000,'toCurrency':'USD','toAmount':1000},
        {'id':'3','date':'2026-01-01','type':'BUY','currency':'USD','ticker':'AAA','quantity':2,'price':50,'fee':0}
      ],
      'marks':[
        {'date':'2026-01-01','prices':{'USD:AAA':50},'fx':{'USD':90}},
        {'date':'2026-01-02','prices':{'USD:AAA':51},'fx':{'USD':90}},
        {'date':'2026-01-03','prices':{'USD:AAA':52},'fx':{'USD':91}}
      ],
      'risk':{'confidence':0.8,'annualPeriods':252,'annualRiskFree':0},
      'fxCurrencies':['USD'],
      'fxOptions':{'cutoffs':['2026-01-01T23:59:59Z','2026-01-02T23:59:59Z','2026-01-03T23:59:59Z']},
      'fxHistory':[
        {'currency':'USD','rateDate':'2026-01-01','basePerUnit':90,'knownAt':'2026-01-01T10:00:00Z','source':'fixture'},
        {'currency':'USD','rateDate':'2026-01-02','basePerUnit':91,'knownAt':'2026-01-03T10:00:00Z','source':'fixture'}
      ],
      'backtest':{'id':'BT-UI','baseCurrency':'RUB','equity':[{'date':'2026-01-01','value':100},{'date':'2026-01-02','value':110},{'date':'2026-01-03','value':99}]},
      'backtestRiskOptions':{'confidence':0.8,'minObservations':2}
    }
    page.locator('#mc-profile').fill(json.dumps(profile))
    page.locator('#mc-value').click()
    for _ in range(100):
        if 'заверш' in page.locator('#mc-status').inner_text().lower():
            break
        page.wait_for_timeout(100)
    else:
        raise AssertionError('Portfolio lab calculation did not finish: '+page.locator('#mc-status').inner_text())
    result=json.loads(page.locator('#mc-result').inner_text())
    assert len(result['historicalFxAudit'])==3
    assert result['historicalFxAudit'][1]['rates'][0]['basePerUnit']==90
    assert result['historicalFxAudit'][2]['rates'][0]['basePerUnit']==91
    assert result['backtestPathRisk']['source']=='Backtesting Pro equity curve'
    report['checks'].append('portfolio_lab_historical_fx_and_backtest_risk_json_profile')
    page.locator('[data-page="dividendLab"]').click(force=True)
    tools=page.locator('details').filter(has_text='Хронология корпоративных событий и расчёт по инструменту')
    tools.locator('summary').click()
    action={'id':'D1','ticker':'AAA','type':'DIVIDEND','amount':2,'currency':'RUB','announcementDate':'2026-01-01','knownAt':'2026-01-01T10:00:00Z','exDate':'2026-01-02','recordDate':'2026-01-03','paymentDate':'2026-01-10','source':'fixture'}
    tools.locator('textarea[aria-label="Корпоративные события JSON"]').fill(json.dumps([action]))
    tools.locator('input[type=date]').fill('2026-01-05')
    tools.get_by_role('button',name='Проверить известность на дату').click()
    out=json.loads(tools.locator('pre').inner_text())
    assert [x['id'] for x in out['eligible']]==['D1']
    trade={'tradeDate':'2026-01-02','ticker':'AAA','settleCode':'T1','market':'shares','board':'TQBR','currency':'RUB'}
    cal={'schema':'moex-stockforecast.instrument-settlement-calendar','schemaVersion':1,'complete':True,'source':'fixture','sessions':[{'tradeDate':'2026-01-02','settleCode':'T1','market':'shares','board':'TQBR','currency':'RUB','ticker':'AAA','settlementDate':'2026-01-05'}]}
    tools.locator('textarea[aria-label="Параметры сделки JSON"]').fill(json.dumps(trade))
    tools.locator('textarea[aria-label="Инструментальный календарь расчётов JSON"]').fill(json.dumps(cal))
    tools.get_by_role('button',name='Определить дату расчёта').click()
    settle=json.loads(tools.locator('pre').inner_text())
    assert settle['settlementDate']=='2026-01-05'
    report['checks'].append('corporate_action_timeline_and_instrument_settlement_ui')
    report['status']='PASS' if not report['pageErrors'] and not report['consoleErrors'] else 'FAIL'
    browser.close()
(ROOT/'reports'/'BROWSER_STAGE035.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False,indent=2))
