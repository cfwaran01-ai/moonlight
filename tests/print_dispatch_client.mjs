import assert from "node:assert/strict";
import {readFileSync} from "node:fs";

const source = readFileSync("addons/moonlight_kitchen/static/src/print/ticket.js", "utf8");
const {dispatch} = await import("data:text/javascript;base64," + Buffer.from(source).toString("base64"));

function fixture({unavailable=false, throws=false} = {}) {
    const calls = [], frames = [], timers = new Map();
    let timer = 0;
    function el(tag) {
        return {tag, children: [], textContent: "", style: {},
            get childElementCount() {return this.children.length;},
            append(child) {this.children.push(child);}};
    }
    const document = {body:el("body"), head:el("head"), createElement(tag) {
        if (tag !== "iframe") return el(tag);
        const frame = el(tag);
        const doc = {body:el("body"), head:el("head"), createElement:el};
        frame.contentDocument = doc;
        frame.contentWindow = {
            addEventListener(name, fn) {assert.equal(name, "afterprint"); frame.afterprint=fn;},
            print: unavailable ? undefined : () => {
                calls.push("print");
                if (throws) throw Error("unknown spooler state");
            },
        };
        frame.remove = () => {frame.removed = true;};
        frames.push(frame);
        return frame;
    }};
    const browser = {document,
        confirm() {throw Error("Routine confirmation is forbidden");},
        alert() {throw Error("Routine alert is forbidden");},
        setTimeout(fn) {timers.set(++timer,fn);return timer;},
        clearTimeout(id) {timers.delete(id);}
    };
    return {browser, calls, frames, timers};
}
const job = {id:42,token:"test",payload:{table:51,order:"TEST",waiter:"QA",paper:"80",
    pages:{KITCHEN:[{qty:1,product:"Rice"}],BARISTA:[{qty:2,product:"Tea",note:"No milk"}]}}};

{
    const f=fixture();
    let tries=0;
    await dispatch(job, async(id,token,outcome)=>{
        assert.equal(id,42); assert.equal(token,"test"); assert.equal(outcome,"submitted");
        f.calls.push("ack");
        if (++tries===1) throw Error("response lost");
        return true;
    }, f.browser);
    assert.deepEqual(f.calls,["print","ack","ack"]);
    assert.equal(f.frames[0].contentDocument.body.children.length,2);
    assert.equal(f.frames[0].removed,undefined,"Do not remove print document immediately");
    f.frames[0].afterprint();
    for (const fn of f.timers.values()) fn();
    assert.equal(f.frames[0].removed,true);
    await dispatch(false,()=>{throw Error("No empty tickets");},f.browser);
    assert.equal(f.frames.length,1);
}
{
    const f=fixture({unavailable:true});
    await assert.rejects(dispatch(job,async(id,token,outcome)=>{
        assert.equal(outcome,false);f.calls.push("failed");return true;
    },f.browser), e=>e.retryable===true);
    assert.deepEqual(f.calls,["failed"]);
    assert.equal(f.frames[0].removed,true);
}
{
    const f=fixture({throws:true});
    await assert.rejects(dispatch(job,()=>{throw Error("Never acknowledge uncertain submission");},f.browser),/Check output/);
    assert.deepEqual(f.calls,["print"]);
}
{
    const f=fixture();
    await assert.rejects(dispatch(job,async()=>{f.calls.push("ack");return false;},f.browser),/Check Kitchen Print History/);
    assert.deepEqual(f.calls,["print","ack","ack"]);
}
console.log("Browser dispatch: section pages, automatic recording, no popups, safe retry and uncertain output passed");
