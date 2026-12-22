import {strict as assert} from 'node:assert';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
const source = readFileSync('addons/moonlight_online/static/src/access.js','utf8').replace(/^import .*;$/gm,'');
class PosData {setup(){} get databaseName(){return 'register'}}
class PosStore {
    setCashier(e){this.cashier=e}
    getCashier(){return this.cashier}
    setOrder(o){return o}
    transferOrder(){return true}
    getOpenOrders(){return orders}
}
const orders=[1,2,3,4].map(id=>({table_id:{floor_id:{id}}}));
let listener;
const storage = new Map();
vm.runInNewContext(source,{PosStore,PosData,LoginScreen:class{},CashierName:class{},FloorScreen:class{},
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
    assert.equal(store.getOpenOrders().length,floors.length);
    assert.equal(store.firstPage.page,employee?'FloorScreen':'LoginScreen');
    for(const o of orders){
        if(floors.includes(o.table_id.floor_id.id)) assert.equal(store.setOrder(o),o);
        else assert.throws(()=>store.setOrder(o),/denied/);
    }
    if(employee===3) assert.ok(store.transferOrder('a',orders[1].table_id));
    else assert.throws(()=>store.transferOrder('a',orders[1].table_id),/denied/);
    names.add(data.databaseName);
}
assert.equal(names.size,4);
console.log('Employee scope, offline order filtering, transfers, locked state and cache isolation passed.');
