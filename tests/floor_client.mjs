import {strict as assert} from 'node:assert';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
const source = readFileSync('addons/moonlight_online/static/src/access.js','utf8').replace(/^import .*;$/gm,'');
class PosData {setup(){} get databaseName(){return 'register'}}
class PosStore {
    resetCashier(){this.cashier=false}
    async closePos(){
        this.resetCashier();
        this.navigate("LoginScreen");
        if(await this.pushOrdersWithClosingPopup()) this.redirectToBackend();
    }
    redirectToBackend(){redirects.push("backend")}
    setCashier(e){this.cashier=e}
    getCashier(){return this.cashier}
    setTable(t){return t}
    setOrder(o){return o}
    transferOrder(){return true}
    getOpenOrders(){return orders}
}
const orders=Array.from({length:96},(_,i)=>({table_id:{id:i+1,floor_id:{id:1+Math.floor(i/24)}}}));
const redirects=[];
let listener;
const storage = new Map();
vm.runInNewContext(source,{window:{location:{replace:url=>redirects.push(url)}},PosStore,PosData,LoginScreen:class{},CashierName:class{},FloorScreen:class{},
    rpcBus:{addEventListener:(name,fn)=>listener=fn},odoo:{pos_config_id:4,pos_session_id:2},
    sessionStorage:{setItem:(k,v)=>storage.set(k,v),getItem:k=>storage.get(k),removeItem:k=>storage.delete(k)},
    patch(base,methods){
        Object.setPrototypeOf(methods,Object.create(Object.getPrototypeOf(base),Object.getOwnPropertyDescriptors(base)));
        Object.defineProperties(base,Object.getOwnPropertyDescriptors(methods));
    }});
const names=new Set();
const store=new PosStore();
store.models={'pos.order':{getBy:()=>orders[0]}};
for(const [employee,floors] of [[1,[1]],[2,[2]],[3,[1,2,3,4]],[false,[]]]){
    const data=new PosData();
    await data.setup({}, {orm:{call:async()=>({employee,floors,online:true})}});
    data.network={offline:true};
    store.data=data;
    store.setCashier({id:employee});
    store.setCashier({id:999});
    assert.notEqual(store.cashier.id,999);
    assert.equal(store.getOpenOrders().length,24*floors.length);
    assert.equal(store.firstPage.page,employee?'FloorScreen':'LoginScreen');
    for(const o of orders){
        if(floors.includes(o.table_id.floor_id.id)) assert.equal(store.setTable(o.table_id),o.table_id);
        else assert.throws(()=>store.setTable(o.table_id),/denied/);
        if(floors.includes(o.table_id.floor_id.id)) assert.equal(store.setOrder(o),o);
        else assert.throws(()=>store.setOrder(o),/denied/);
    }
    if(employee===3) assert.ok(store.transferOrder('a',orders[24].table_id));
    else assert.throws(()=>store.transferOrder('a',orders[24].table_id),/denied/);
    names.add(data.databaseName);
}
assert.equal(names.size,4);
console.log('Employee scope, offline order filtering, transfers, locked state and cache isolation passed.');

// Khadar, Nimcaan and admin lose their grant when the server reports a switch,
// removal of all assignments, or a reduction in allowed floors.
for (const [employee,floors,next] of [[1,[1],{employee:2,floors:[2]}],
    [2,[2],{employee:false,floors:[]}],[3,[1,2,3,4],{employee:3,floors:[1]}]]) {
    redirects.length=0;
    let state={employee,floors,online:true};
    const data=new PosData();
    data.orm={call:async()=>state};
    await data.setup({},data);
    data.network={offline:false};
    store.data=data;
    store.setCashier({id:employee});
    store.mlInbox={orders:[{id:1}],tables:[{id:1}],selection:{id:1},open:true};
    const db=data.databaseName;
    await store.mlCheckAccess();
    assert.equal(redirects.length,0);
    let fail;
    data.synchronizeLocalDataInIndexedDB=()=>new Promise((_,reject)=>{ fail=reject; });
    state={...next,online:true};
    const check=store.mlCheckAccess();
    await new Promise(resolve=>setImmediate(resolve));
    assert.equal(store.getOpenOrders().length,0,'revoked access while saving local orders');
    assert.equal(store.mlOnlineAllowed,false);
    assert.equal(store.mlInbox.orders.length,0);
    assert.equal(store.mlInbox.selection,null);
    assert.equal(data.databaseName,db,'keep pending data in the original employee cache');
    fail(new Error('storage failure'));
    await assert.rejects(check,/storage failure/);
    assert.deepEqual(redirects,['/pos/ui/4/login']);
    assert.equal(store.firstPage.page,'LoginScreen');
    assert.throws(()=>store.setOrder(orders[0]),/denied/);
}
console.log('Revocation during a failed cache save passed for Khadar, Nimcaan and admin.');

for (const mode of ['backend','offline','lock','error']) {
    redirects.length=0;
    const data=new PosData();
    data.orm={call:async (_,method)=>{
        if(method==='ml_floor_lock') redirects.push('lock');
        return {employee:1,floors:[1],online:true};
    }};
    await data.setup({},data);
    store.data=data;
    store.session={id:2};
    store.setCashier({id:1});
    store.navigate=page=>redirects.push(page);
    store.pushOrdersWithClosingPopup=async()=>{
        assert.equal(store.getCashier(),false);
        redirects.push('sync');
        if(mode==='error') throw new Error('sync error');
        return mode==='backend';
    };
    if(mode==='lock'){
        store.resetCashier();
        assert.deepEqual(redirects,['lock','/pos/ui/4/login']);
    } else {
        if(mode==='error') await assert.rejects(store.closePos(),/sync error/);
        else await store.closePos();
        assert.deepEqual(redirects,['LoginScreen','sync','lock',mode==='backend'?'backend':'/pos/ui/4/login']);
    }
    assert.equal(store.getOpenOrders().length,0);
    assert.equal(storage.has('connected_cashier_4'),false);
}
console.log('Backend exit, failed sync, exceptions and PIN lock passed.');
