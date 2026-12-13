const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('fs'),vm=require('vm'),path=require('path');
const html=fs.readFileSync(process.env.MOEX_HTML||path.join(__dirname,'../../MOEX_StockForecast.html'),'utf8');
const main=require('../coverage/engine.cjs').mainScript(html);
const line=n=>{const i=main.indexOf(n);assert(i>=0,n);return main.slice(i,main.indexOf('\n',i))};
const c=vm.createContext({});vm.runInContext(['const __A11Y_ID_LABELS=','function __controlLabelFromId(','function dqFormatAge(','function providerDelayLabel('].map(line).join('\n'),c);
test('accessible control labels known, generated and empty',()=>{assert.equal(c.__controlLabelFromId('quickTheme'),'Тема оформления');assert.equal(c.__controlLabelFromId('priceThreshold'),'Поле: цена порог');assert.equal(c.__controlLabelFromId('RSI_period'),'Поле: RSI период');assert.equal(c.__controlLabelFromId(''),'Поле ввода')});
test('data age display at unit boundaries and missing values',()=>{for(const [n,w] of [[null,'неизвестно'],[NaN,'неизвестно'],[Infinity,'неизвестно'],[0,'0 сек'],[59,'59 сек'],[60,'1 мин'],[3599,'59 мин'],[3600,'1 ч'],[86399,'23 ч'],[86400,'1 д']])assert.equal(c.dqFormatAge(n),w)});
test('provider delay labels distinguish file, unknown and all providers',()=>{for(const id of ['moex','alor','finam','tbank','custom','file'])assert.notEqual(c.providerDelayLabel(id),'задержка не определена');assert.equal(c.providerDelayLabel('unknown'),'задержка не определена');assert.match(c.providerDelayLabel('file'),/не подтверждаются/)});
