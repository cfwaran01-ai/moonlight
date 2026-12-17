import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import vm from "node:vm";
let action, tick, unmount, afterPrint, count=0;
const api = {
    Component: class {}, useState:s=>s, useService:()=>orm,
    registry:{category:()=>({add:(name,c)=>{action=c;}})},
    onMounted:cb=>{tick=cb;}, onWillUnmount:cb=>{unmount=cb;},
    setInterval:()=>123, clearInterval:id=>assert.equal(id,123),
    window:{addEventListener:(name,fn)=>{assert.equal(name,"afterprint"); afterPrint=fn;},
            print:()=>{assert.equal(classes.has("ml-print"),true);count++;}}
};
let calls=[];
const ticket={id:31,revision:"demo",stage:"new"};
const orm={call:async(model,method,args)=>{calls.push([method,...args]);return [ticket];}};
const code=readFileSync("addons/moonlight_kitchen/static/src/board.js","utf8");
vm.runInNewContext(code.replace(/^import .*$/gm,""),api);
const board=new action();
board.setup();
tick();
await new Promise(resolve=>setImmediate(resolve));
assert.equal(board.state.rows[0],ticket);
await board.refresh(ticket);
assert.deepEqual(calls,[["tickets"],["advance",31,"demo","new"],["tickets"]]);
const classes=new Set();
classes.remove=classes.delete;
board.printTicket({currentTarget:{closest:q=>{assert.equal(q,"article");return {classList:classes};}}});
afterPrint();
assert.equal(count,1);
assert.equal(classes.size,0);
orm.call=async()=>{throw Error("network")};
await board.refresh();
assert.ok(board.state.error);
unmount();
console.log("Kitchen client mock passed");
