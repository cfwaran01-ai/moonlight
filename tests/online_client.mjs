import {readFileSync} from 'node:fs';
import {strict as assert} from 'node:assert';
import vm from 'node:vm';
let ticketMethods, floorMethods, patchMethods, mounted, sound, plays=0;
let inbox={orders:[{id:'ML-A'}],tables:[],methods:[]};
const source=readFileSync('addons/moonlight_online/static/src/inbox.js','utf8').replace(/^import .*;$/gm,'');
class FloorScreen {setup(){} onClickTable(){return "native"}}
class TicketScreen {setup(){}}
class Navbar {setup(){}}
class AudioContext {
 state='running';
 resume(){return Promise.resolve()}
 createOscillator(){return {frequency:{},connect:g=>g,start(){plays++},stop(){}}}
 createGain(){return {gain:{},connect(){}}}
}
vm.runInNewContext(source,{TicketScreen,FloorScreen,FormData: class { constructor(form) {return form.values;} }, Navbar,patch(base,methods){
 Object.setPrototypeOf(methods,base);
 if(base===Navbar.prototype)patchMethods=methods;
 else if(base===FloorScreen.prototype)floorMethods=methods;
 else if(base===TicketScreen.prototype)ticketMethods=methods;
},useState:x=>x,onMounted:f=>mounted=f,onWillUnmount(){},window:{confirm:()=>true,alert:msg=>alerts.push(msg),AudioContext,addEventListener:(e,f)=>sound=f},
 AudioContext,document:{hidden:false},setInterval:()=>0});
const view=Object.create(patchMethods);
view.pos={mlOnlineAllowed:true,config:{module_pos_hr:true,module_pos_restaurant:true},session:{id:1},getCashier:()=>({id:1}),
 data:{orm:{call:async()=>inbox}}};
view.setup();mounted();sound();
const ticket=Object.assign(Object.create(ticketMethods),{pos:view.pos});
ticket.setup();
assert.equal(ticket.mlInbox,view.ml);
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
console.log('Inbox refresh, TicketScreen state and sound requests passed.');

const alerts = [], calls = [];
const pos=view.pos;
const floor=Object.assign(Object.create(floorMethods),{pos});
const table={id:7,getOrder:()=>null};
const item={id:'ML-T',display_number:'#0002',mode:'takeaway'};
view.refreshOnline=()=>{};
view.ml.tables=[table];
view.ml.orders=[item];
pos.router={state:{}};
pos.navigate=name=>pos.router.state.current=name;
pos.setOrder=o=>pos.order=o;
pos.isOrderSyncing=()=>false;
pos.tableHasOrders=()=>false;
pos.data.orm.call=async(...args)=>{calls.push(args);return args[1]==="claim_online"?"lease":42};
pos.data.loadServerOrders=async()=>[{id:42,uuid:'uuid',table_id:table}];
assert.equal(await floor.onClickTable(table),'native');
await view.startOnline(item);
assert.equal(pos.router.state.current,'FloorScreen');
assert.equal(view.ml.selection.display_number,'#0002');
assert.equal(view.ml.open,false);
await floor.cancelOnline();
assert.equal(view.ml.orders.length,1);
assert.equal(view.ml.open,true);
await view.startOnline(item);
await floor.onClickTable({id:9});
pos.tableHasOrders=()=>true;
await floor.onClickTable(table);
assert.deepEqual(calls.map(x=>x[1]),['claim_online','release_online','claim_online']);
calls.length=0;
pos.tableHasOrders=()=>false;
await Promise.all([floor.onClickTable(table),floor.onClickTable(table)]);
assert.deepEqual(JSON.parse(JSON.stringify(calls)),[['moonlight.online','assign_online',[1,'ML-T',1,true,7,'lease']]]);
assert.equal(pos.order.id,42);
assert.equal(pos.router.state.current,'ProductScreen');
assert.equal(view.ml.orders.length,0);
view.ml.orders=[item];
await view.startOnline(item);
pos.data.orm.call=async()=>{throw new Error('offline')};
await floor.onClickTable(table);
assert.equal(view.ml.selection.id,item.id);
assert.equal(view.ml.orders.length,1);
await floor.cancelOnline();
pos.data.orm.call=async(...args)=>{calls.push(args);return false};
await view.rejectOnline(item);
assert.equal(view.ml.orders.length,0);
assert.deepEqual(Array.from(calls.at(-1)[2]),[1,'ML-T',1,false,false,false]);
console.log('Native navigation, cancel, occupied, duplicate, offline and rejection tests passed.');
