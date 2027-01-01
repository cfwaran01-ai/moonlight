import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
const {dispatch} = await import("data:text/javascript;base64," + Buffer.from(readFileSync("addons/moonlight_kitchen/static/src/print/ticket.js", "utf8")).toString("base64"));

function fixture({unavailable=false, throws=false, omitAfterprint=false} = {}) {
    const calls=[], roots=[], listeners=new Map(), timers=new Map();
    let n=0;
    function el(tag) {
        const events=new Map();
        return {tag, children:[], textContent:"", className:"", hidden:false,
            append(child){this.children.push(child);},
            getBoundingClientRect(){return {width:200};},
            remove(){this.removed=true;},
            addEventListener(name, fn){events.set(name,fn);},
            removeEventListener(name){events.delete(name);},
            click(){events.get("click")?.();},
        };
    }
    const body=el("body");
    body.append=(root)=>roots.push(root);
    const browser={document:{body,createElement:el},
        confirm(){throw Error("Routine confirmation forbidden");},
        addEventListener(name,fn){listeners.set(name,fn);},
        removeEventListener(name){listeners.delete(name);},
        setTimeout(fn){timers.set(++n,fn);return n;},
        clearTimeout(id){timers.delete(id);},
        afterprint(){listeners.get("afterprint")?.();},
        print:unavailable?undefined:()=>{
            calls.push("print:"+roots.at(-1).children.find(e=>e.tag==="article").children[0].textContent);
            if(throws) throw Error("unknown spooler state");
            if(!omitAfterprint) browser.afterprint();
        }
    };
    return {browser,calls,roots,timers};
}
const payload={table:51,order:"27.01.001",waiter:"QA",paper:"80",sequential:true,
    pages:{BARISTA:[{qty:2,product:"Tea",note:"No milk"}],KITCHEN:[{qty:1,product:"Rice",previous:true},{qty:1,product:"Rice"}]}};
const job={id:42,token:"test",payload};
{
    const f=fixture();
    let tries=0;
    await dispatch(job,async(id,token,outcome)=>{
        assert.equal(id,42);assert.equal(token,"test");
        f.calls.push(outcome);
        if(++tries===1) throw Error("response lost");
        return true;
    },f.browser);
    assert.deepEqual(f.calls,["print:KITCHEN","submitted:KITCHEN","submitted:KITCHEN","print:BARISTA","submitted:BARISTA"]);
    assert.equal(f.roots.length,2);
    for (const root of f.roots) {
        const meta = root.children.find(e=>e.tag==="article").children.find(e=>e.className==="ml-ticket-meta");
        assert.deepEqual(meta.children.map(e=>e.textContent), ["Table 51", "Order 27.01.001"]);
    }
    assert.equal(f.roots[0].children.find(e=>e.tag==="article").children[0].textContent,"KITCHEN");
    assert.equal(f.roots.every(r=>r.removed),true);
    await dispatch(false,()=>{throw Error("No empty tickets");},f.browser);
    assert.equal(f.roots.length,2);
}
{
    const f=fixture({unavailable:true});
    await assert.rejects(dispatch(job,async(id,token,outcome)=>{assert.equal(outcome,"failed:KITCHEN");return true;},f.browser),e=>e.retryable===true);
    assert.equal(f.roots.length,0);
}
{
    const f=fixture({throws:true});
    await assert.rejects(dispatch(job,()=>{throw Error("Never acknowledge uncertain submission");},f.browser),/Check output/);
    assert.deepEqual(f.calls,["print:KITCHEN"]);
}
{
    const f=fixture();
    await assert.rejects(dispatch(job,async()=>false,f.browser),/Check Kitchen Print History/);
    assert.deepEqual(f.calls,["print:KITCHEN"]);
}
{
    const f=fixture({omitAfterprint:true});
    const running=dispatch(job,async(id,token,outcome)=>{f.calls.push(outcome);return true;},f.browser);
    assert.deepEqual(f.calls,["print:KITCHEN"]);
    for(const fn of f.timers.values()) fn();
    const next=f.roots[0].children.at(-1);
    assert.equal(next.textContent,"Print Barista Ticket");assert.equal(next.hidden,false);
    next.click();
    await new Promise(r=>setImmediate(r));
    assert.deepEqual(f.calls,["print:KITCHEN","submitted:KITCHEN","print:BARISTA"]);
    f.browser.afterprint();
    await running;
    assert.equal(f.calls.at(-1),"submitted:BARISTA");
}
{
    const f=fixture();
    await dispatch({...job,payload:{...payload,reprint:true,pages:{BARISTA:payload.pages.BARISTA,KITCHEN:[]}}},async()=>true,f.browser);
    assert.deepEqual(f.calls,["print:BARISTA"]);
    assert.equal(f.roots[0].children.find(e=>e.tag==="article").children[1].textContent,"(COPY)");
}
console.log("PASS: sequential dialogs, independent acknowledgements, no duplicate dispatch, copy, Safari fallback");
