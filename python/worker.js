let call;
onmessage=async({data:m})=>{
try{
 if(!call){
   const source=fetch(m.kind+'.py').then(r=>r.text());
   importScripts('py/pyodide.js');
   const py=await loadPyodide({indexURL:new URL('py/',location.href).href});
   py.runPython(await source);call=py.globals.get('call');
 }
 postMessage(JSON.parse(call(JSON.stringify(m))));
}catch(err){postMessage({error:String(err).slice(-240),boot:!call})}
};
