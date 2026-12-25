/* Stable routes, families and legacy aliases. No application renderer is replaced. */
(function(root){
 const F=[
 ['dashboard','analytics','Главная','Dashboard',[['dashboard','dashboard','Главная','Dashboard']]],
 ['market','analytics','Обзор рынка','Market overview',[['market','market/overview','Обзор','Overview'],['news','market/news','Новости','News']]],
 ['screener','analytics','Скринер','Screener',[['screener','screener/basic','Базовый','Basic'],['signalsLab','screener/formulas','Формулы','Formulas'],['alerts','screener/alerts','Алерты','Alerts']]],
 ['technical','analytics','Технический анализ','Technical analysis',[['technical','technical/chart','График и индикаторы','Chart and indicators'],['indicatorlab','technical/indicators','Лаборатория индикаторов','Indicator laboratory'],['researchlab','technical/patterns','Паттерны','Patterns']]],
 ['forecast','analytics','Прогнозирование','Forecasting',[['forecast','forecast/forecast','Прогноз','Forecast'],['evidence','forecast/evidence','Проверка (Evidence)','Evidence'],['prolab','forecast/pro','Pro Lab','Pro Lab'],['models','forecast/accuracy','Точность моделей','Model accuracy']]],
 ['backtest','analytics','Backtesting','Backtesting',[['backtest','backtest','Backtesting','Backtesting']]],
 ['portfolio','analytics','Портфель','Portfolio',[['portfolio','portfolio/positions','Позиции','Positions'],['portfolioLab','portfolio/strategies','Стратегии','Strategies'],['dividendLab','portfolio/dividends','Дивиденды','Dividends'],['risk','portfolio/risk','Риски','Risk'],['entitlementLab','portfolio/dividends/rights','Права и аудит','Entitlement and audit','portfolio/dividends']]],
 ['watchlists','analytics','Списки и оповещения','Lists and alerts',[['watchlists','lists/watchlists','Watchlists','Watchlists'],['alerts','lists/alerts','Алерты','Alerts']]],
 ['graphs','analytics','Графики','Charts',[['graphs','charts/moex','MOEX','MOEX'],['worldgraphs','charts/world','WORLD','WORLD']]],
 ['compare','analytics','Сравнение акций','Compare stocks',[['compare','compare','Сравнение акций','Compare stocks']]],
 ['fundamentals','system','Фундаментальный анализ','Fundamentals',[['fundamentals','fundamentals/multiples','Мультипликаторы','Multiples'],['financiallab','fundamentals/statements','Отчётность','Statements']]],
 ['datapolicy','system','Данные и система','Data and system',[['datapolicy','data/sources','Источники','Sources'],['quality','data/quality','Качество данных','Data quality'],['logs','data/status','Состояние','Status']]],
 ['settings','system','Настройки','Settings',[['settings','settings/main','Основные','Main'],['universalsettings','settings/universal','Универсальные','Universal']]],
 ['theory','system','Обучение','Learning',[['theory','learning/course','Курс','Course'],['help','learning/help','Краткая справка и руководство','Quick help and guide']]]
 ].map(([id,group,ru,en,tabs])=>Object.freeze({id,group,ru,en,tabs:Object.freeze(tabs.map(([page,path,ru,en,parent])=>Object.freeze({page,path,ru,en,parent:parent||null,family:id})))}));
 const all=F.flatMap(f=>f.tabs),byPath=new Map(all.map(t=>[t.path,t])),byPage=new Map(all.map(t=>[t.page,t]));
 const groups=new Map(F.map(f=>[f.id,f]));
 const alias={'portfolio-lab':'portfolioLab','lists':'watchlists','charts':'graphs','data':'datapolicy','learning':'theory','academy':'theory'};
 function resolve(value){let k=String(value??'').trim().replace(/^#\/?/,'').replace(/\/$/,'');try{k=decodeURIComponent(k)}catch(_){return null}if(!k)return byPage.get('dashboard');return byPath.get(k)||byPage.get(alias[k]||k)||null}
 const defaultRoute=page=>resolve(page);
 const text=(obj,lang)=>obj?.[lang==='en'?'en':'ru']||'';
 function search(query,lang,labels={}){
  const norm=s=>String(s).normalize('NFKC').toLowerCase().replaceAll('ё','е').trim(),words=norm(query).split(/\s+/).filter(Boolean);
  if(!words.length)return F.map(f=>({family:f.id,target:f.tabs[0].path,label:text(f,lang)}));
  return F.flatMap(f=>{const matched=f.tabs.filter(t=>words.every(w=>norm([f.ru,f.en,t.ru,t.en,t.path,t.page,labels[t.page]?.ru,labels[t.page]?.en].join(' ')).includes(w)));return matched.length?[{family:f.id,target:matched[0].path,label:text(f,lang),matches:matched}]:[]});
 }
 function orden(rank,items,lookup=x=>x.id){const map=new Map((rank||[]).map((x,i)=>[x==='portfolio-lab'?'portfolioLab':x,i]));return [...items].sort((a,b)=>(map.get(lookup(a))??1e6)-(map.get(lookup(b))??1e6))}
 const api=Object.freeze({families:Object.freeze(F),all:Object.freeze(all),resolve,defaultRoute,group:id=>groups.get(id),text,search,orden});
 root.Unified457=api;if(typeof module!=='undefined'&&module.exports)module.exports=api;
})(globalThis);
