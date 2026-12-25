/* Local file picker. No market URL or supplier call. */
const ArchiveFileGap445=(()=>{
 const supports=(p,w)=>p.mode==='manual-review'&&p.sources[w.side]?.provider==='file'&&p.sources[w.side]?.interval==='D1';
 function read(text){
  const f=JSON.parse(text.replace(/^\uFEFF/,''));
  if(!f||f.schema!=='moex-d1-file-gap-v1'||!Array.isArray(f.rows)||!f.rows.length||f.rows.length>30)
   throw Error('Нужен JSON по шаблону с 1–30 заполненными свечами');
  return f;
 }
 return {supports,read};
})();
