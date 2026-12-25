/* Local CSV bytes, no supplier transport. */
const ArchiveCsvGap446=(()=>{
 function encode(bytes){
  if(!(bytes instanceof Uint8Array)||!bytes.length||bytes.length>512*1024)throw Error('CSV должен быть не больше 512 КиБ и не пустым');
  let parts=[];for(let i=0;i<bytes.length;i+=8192)parts.push(String.fromCharCode(...bytes.subarray(i,i+8192)));
  return btoa(parts.join(''));
 }
 return {encode};
})();
