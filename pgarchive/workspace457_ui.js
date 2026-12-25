/* UI only; all old renderers still consume their exact currentPage keys. */
(function(root){
 const R=root.Unified457;let selectedRoute=null,rank=null;
 const T=(ru,en)=>lang()==='en'?en:ru, E=(tag,txt)=>{const e=document.createElement(tag);if(txt!==undefined)e.textContent=txt;return e};
 function navigate(value,fromHistory=false){const t=R.resolve(value);if(!t)return null;selectedRoute=t;
  if(!fromHistory&&location.hash!=='#'+t.path){try{history.pushState(null,'','#'+t.path)}catch(_){location.hash=t.path}}
  return t.page;
 }
 function active(page){return selectedRoute?.page===page?selectedRoute:R.defaultRoute(page)}
 function tab(t,route){const a=E('a',R.text(t,lang()));a.href='#'+t.path;a.className='u457-tab';if(t.path===route.path||route.parent===t.path)a.setAttribute('aria-current',t.path===route.path?'page':'location');a.onclick=e=>{if(e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;e.preventDefault();setPage(t.path)};return a}
 function sync(page){
  const t=active(page),bar=document.getElementById('u457Tabs'),nav=document.getElementById('nav');if(!t||!bar||!nav)return;
  const family=R.group(t.family);
  for(const b of nav.querySelectorAll('button[data-page]')){
   const id=b.dataset.page,visible=!!R.group(id);b.hidden=!visible;
   if(visible){const f=R.group(id),label=R.text(f,lang());b.querySelector('.txt').textContent=label;b.setAttribute('aria-label',label);b.title=label}
   const on=visible&&id===t.family;b.classList.toggle('active',on);if(on)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');
  }
  bar.replaceChildren();bar.hidden=family.tabs.length<=1;
  if(!bar.hidden){const row=E('div');row.className='u457-tabs';row.setAttribute('aria-label',T('Подразделы','Subsections'));for(const x of R.orden(rank,family.tabs.filter(x=>!x.parent),x=>x.page))row.append(tab(x,t));bar.append(row);
   if(t.path==='portfolio/dividends'||t.parent==='portfolio/dividends'){const sub=E('div');sub.className='u457-tabs u457-subtabs';sub.setAttribute('aria-label',T('Дивидендный учёт','Dividend accounting'));sub.append(tab({...R.resolve('portfolio/dividends'),ru:'Дивидендный портфель',en:'Dividend portfolio'},t),tab(R.resolve('portfolio/dividends/rights'),t));bar.append(sub)}
  }
  const crumb=document.getElementById('crumb');if(crumb)crumb.textContent=R.text(family,lang())+(family.tabs.length>1?' / '+R.text(t,lang()):'');
 }
 function order(r){rank=r?.customOrder?r.order:null;const nav=document.getElementById('nav');if(!nav)return;
  for(const [i,g] of [...nav.querySelectorAll('.nav-group')].entries()){const name=i?'system':'analytics';g.hidden=false;const buttons=[...g.querySelectorAll('button[data-page]')],map=new Map(buttons.map(b=>[b.dataset.page,b]));for(const f of R.orden(rank,R.families.filter(x=>x.group===name)))if(map.has(f.id))g.append(map.get(f.id));for(const b of buttons)if(!R.group(b.dataset.page))g.append(b)}
  sync(currentPage);
 }
 function mobile(){
  const list=document.getElementById('a412NavItems'),q=document.getElementById('a412NavSearch'),result=document.getElementById('a412NavResult');if(!list||!q||!result)return;
  const matches=R.search(q.value,lang(),PAGE_LABELS),route=active(currentPage);list.replaceChildren();let n=0;
  for(const group of ['analytics','system']){const box=E('section');box.className='a412-nav-group';box.append(E('h3',group==='analytics'?T('АНАЛИТИКА','ANALYTICS'):T('СИСТЕМА','SYSTEM')));
   for(const m of R.orden(rank,matches.filter(x=>R.group(x.family).group===group),x=>x.family)){const b=E('button',m.label);b.type='button';b.dataset.targetPage=m.target;if(m.family===route?.family)b.setAttribute('aria-current','page');box.append(b);n++;
    if(q.value.trim()&&m.matches){for(const t of m.matches){if(t.path===m.target)continue;const sub=E('button','↳ '+R.text(t,lang()));sub.type='button';sub.dataset.targetPage=t.path;box.append(sub)}}
   }if(box.children.length>1)list.append(box)
  }result.textContent=n?T('Разделов: ','Sections: ')+n:T('Ничего не найдено','No results');
 }
 root.Unified457UI={navigate,sync,order,mobile,active};
 const start=R.resolve(location.hash);if(start)selectedRoute=start;
 window.addEventListener('hashchange',()=>{const t=R.resolve(location.hash);if(t&&active(currentPage)?.path!==t.path)setPage(t.path,true)});
 window.addEventListener('popstate',()=>{const t=R.resolve(location.hash);if(t&&active(currentPage)?.path!==t.path)setPage(t.path,true)});
 // context help and onboarding installed after all page definitions.
 function ready(){if(start&&currentPage!==start.page)setPage(start.path,true);else sync(currentPage);if(root.Academy457UI)root.Academy457UI.init()}
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',ready,{once:true});else queueMicrotask(ready);
})(globalThis);
