import {readFileSync} from 'node:fs';
import {strict as assert} from 'node:assert';
import vm from 'node:vm';
let patchMethods, mounted, sound, plays=0;
let inbox={orders:[{id:'ML-A'}],tables:[],methods:[]};
const source=readFileSync('addons/moonlight_online/static/src/inbox.js','utf8').replace(/^import .*;$/gm,'');
class Navbar {setup(){}}
class AudioContext {
 state='running';
 resume(){return Promise.resolve()}
 createOscillator(){return {frequency:{},connect:g=>g,start(){plays++},stop(){}}}
 createGain(){return {gain:{},connect(){}}}
}
vm.runInNewContext(source,{Navbar,patch(base,methods){
 Object.setPrototypeOf(methods,base);patchMethods=methods;
},useState:x=>x,onMounted:f=>mounted=f,onWillUnmount(){},window:{AudioContext,addEventListener:(e,f)=>sound=f},
 AudioContext,document:{hidden:false},setInterval:()=>0});
const view=Object.create(patchMethods);
view.pos={config:{module_pos_hr:true,module_pos_restaurant:true},session:{id:1},getCashier:()=>({id:1}),
 data:{orm:{call:async()=>inbox}}};
view.setup();mounted();sound();
await new Promise(resolve=>setImmediate(resolve));
assert.equal(view.ml.open,true);assert.equal(view.ml.orders.length,1);
view.ml.open=false;
await view.refreshOnline();
assert.equal(view.ml.open,false);
inbox={...inbox,orders:[...inbox.orders,{id:'ML-B'}]};
await view.refreshOnline();
assert.equal(plays,2);assert.equal(view.ml.open,true);
await view.refreshOnline();
assert.equal(plays,2);
console.log('Inbox refresh, popup and sound requests passed.');
