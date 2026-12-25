const ArchiveQueue448=(()=>{
 function id(){return Array.from(crypto.getRandomValues(new Uint8Array(16)),x=>x.toString(16).padStart(2,'0')).join('')}
 function merge(a,b){const c=[...a,...b];if(c.length>8||c.reduce((s,x)=>s+x.bytes,0)>2*1024*1024)throw Error('Лимит очереди: 8 CSV, 2 МиБ');return c}
 function body(q){return q.map(x=>x.item)}
 function detail(j){return JSON.stringify(j,null,2)}
 return {id,merge,body,detail};
})();
