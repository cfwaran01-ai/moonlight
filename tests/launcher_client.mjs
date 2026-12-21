import {readFileSync} from "node:fs";
import assert from "node:assert/strict";
import vm from "node:vm";
const src = readFileSync("addons/moonlight_workspace/static/src/launcher.js","utf8").replace(/^import .*;$/gm,"");
let methods, opened = false, focused = false, selected;
const allowed = [{id:1,name:"Sales",actionID:6},{id:2,name:"Moonlight Accounting",actionID:12}];
class NavBar { setup() {} }
vm.runInNewContext(src,{NavBar,patch(base, value){Object.setPrototypeOf(value,base);methods=value;},
    useState:x=>x, useRef:()=>({el:{showModal(){opened=true;},close(){opened=false;},focus(){focused=true;}}})});
const view=Object.create(methods);
view.setup();
view.menuService = {getApps:()=>allowed,selectMenu:entry=>selected=entry};
view.openMoonlight();
assert.ok(opened && focused);
assert.deepEqual(view.mlApps,allowed);
view.launcher.query="  ACCOUNT ";
assert.deepEqual(view.mlApps,[allowed[1]]);
view.handleMoonlightKey({key:"Enter",preventDefault(){}});
assert.equal(selected,allowed[1]);
assert.equal(opened,false);
view.openMoonlight();
assert.equal(view.launcher.query,"");
allowed.pop();
view.launcher.query="account";
assert.equal(view.mlApps.length,0);
view.handleMoonlightKey({key:"Enter",preventDefault(){}});
assert.ok(opened);
console.log("Launcher filtering, navigation, empty result and permission changes passed.");
