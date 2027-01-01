/** @odoo-module **/

// Print from the top-level document, not an off-screen iframe. iOS Safari can
// capture a blank iframe or return before its native print sheet has closed.
const STATIONS = ["KITCHEN", "BARISTA"];

export function buildTicket(doc, job, section) {
    const data = job.payload;
    const root = doc.createElement("section");
    root.className = "ml-print-root";
    const style = doc.createElement("style");
    style.textContent = `
        .ml-print-root {position:fixed;inset:0;z-index:2147483647;background:white;
            color:black;overflow:auto;display:flex;align-items:center;flex-direction:column;
            font:11pt/1.15 monospace;padding:8px;box-sizing:border-box}
        .ml-print-root article {background:white;color:black;box-sizing:border-box;width:${data.paper === "58" ? "48" : "72"}mm;
            max-width:100%;padding:1mm;overflow-wrap:anywhere}
        .ml-print-root h1 {text-align:center;font-size:17pt;line-height:1.1;margin:0 0 1mm}
        .ml-print-root .ml-copy {font-size:16pt;font-weight:900;text-align:center;margin:0 0 1mm}
        .ml-print-root .ml-ticket-meta {display:flex;justify-content:space-between;gap:1mm;white-space:nowrap;font-size:${data.paper === "58" ? "8" : "10"}pt;font-weight:bold}
        .ml-print-root .ml-ticket-waiter {text-align:center;font-weight:bold;margin:0.5mm 0}
        .ml-print-root .ml-ticket-items {border-top:1px dashed black;border-bottom:1px dashed black;padding:1mm 0}
        .ml-print-root .ml-ticket-line {padding:0.5mm 0;break-inside:avoid}
        .ml-print-root p {white-space:pre-wrap;margin:0.5mm 0}
        .ml-print-root .ml-ticket-old {display:block;text-decoration:line-through;font-weight:normal}
        .ml-print-root .ml-ticket-time {font-size:8pt;text-align:center;margin-top:1mm}
        .ml-print-root .ml-print-next {margin:12px;padding:12px;border:0;background:#222;color:white;border-radius:5px;font:16px sans-serif}
        .ml-print-root .ml-print-next[hidden] {display:none!important}
        @media print {
            @page {margin:0}
            html,body {width:auto!important;height:auto!important;overflow:visible!important;margin:0!important;padding:0!important;background:white!important}
            body > :not(.ml-print-root) {display:none!important}
            body > section.ml-print-root {display:block!important;position:static!important;inset:auto!important;margin:0!important;padding:0!important;height:auto!important;width:auto!important;overflow:visible!important;z-index:auto!important}
            body > section.ml-print-root, body > section.ml-print-root * {visibility:visible!important}
            .ml-print-root article {max-width:none!important;break-inside:auto}
            .ml-print-root .ml-print-next {display:none!important}
        }`;
    root.append(style);
    function add(parent, tag, value, className) {
        const el = doc.createElement(tag);
        if (value !== undefined) el.textContent = value;
        if (className) el.className = className;
        parent.append(el);
        return el;
    }
    const page = add(root, "article");
    add(page, "h1", section);
    if (data.reprint) add(page, "div", "(COPY)", "ml-copy");
    const meta = add(page, "div", undefined, "ml-ticket-meta");
    add(meta, "span", "Table " + data.table);
    add(meta, "span", "Order " + String(data.order).replace(/^Order\s+/i, ""));
    add(page, "p", "Waiter: " + data.waiter, "ml-ticket-waiter");
    const items = add(page, "div", undefined, "ml-ticket-items");
    for (const item of data.pages[section] || []) {
        const row = add(items, "div", undefined, "ml-ticket-line");
        add(row, item.previous ? "s" : "b",
            (item.cancel ? "CANCEL " : "") + item.qty + " × " + item.product,
            item.previous ? "ml-ticket-old" : undefined);
        if (item.note) add(row, item.previous ? "s" : "p", item.note,
            item.previous ? "ml-ticket-old" : undefined);
    }
    if (data.note) add(page, "p", data.note);
    add(page, "p", new Date().toLocaleString() + " · #" + job.id, "ml-ticket-time");
    return root;
}

// Await an actual dialog-close event; if Safari omits it, the waiter can
// continue from the visible document. Continuing does not re-send this ticket.
function waitForDialogClose(browser, root, nextStation) {
    const button = browser.document.createElement("button");
    button.type = "button";
    button.className = "ml-print-next";
    button.textContent = nextStation ? "Print " + (nextStation === "BARISTA" ? "Barista" : "Kitchen") + " Ticket" : "Close";
    button.hidden = true;
    root.append(button);
    let cleanup;
    const promise = new Promise(resolve => {
        let timer;
        const done = () => {
            browser.removeEventListener("afterprint", done);
            browser.clearTimeout(timer);
            button.removeEventListener("click", done);
            resolve();
        };
        browser.addEventListener("afterprint", done, {once:true});
        button.addEventListener("click", done, {once:true});
        timer = browser.setTimeout(() => {button.hidden = false;}, 1000);
        cleanup = () => {
            browser.removeEventListener("afterprint", done);
            browser.clearTimeout(timer);
            button.removeEventListener("click", done);
        };
    });
    return {promise, cleanup};
}

export async function dispatch(job, finish, browser = window) {
    if (!job) return;
    async function acknowledge(outcome) {
        for (let attempt = 0; attempt < 2; attempt++) {
            try {
                if (await finish(job.id, job.token, outcome)) return;
            } catch { /* a retry of the identical acknowledgement is idempotent */ }
        }
        throw new Error("Could not record ticket #" + job.id + ". Check Kitchen Print History before printing again.");
    }
    if (job.recover) {
        // Only an administrator reviews uncertain legacy or interrupted output.
        let outcome = browser.confirm("Resolve ticket #" + job.id + ": did all sections print?");
        if (!outcome && Object.keys(job.payload.pages).length === 2) {
            for (const section of STATIONS) {
                if (browser.confirm("Did only " + section + " print?")) { outcome = section; break; }
            }
        }
        if (!outcome && !browser.confirm("Confirm that no section printed?")) return;
        await acknowledge(outcome);
        return;
    }
    // Existing history jobs are created by the upgraded server. Legacy pending
    // output is handled by the administrator recovery path above.
    if (!job.payload.sequential) throw new Error("Reload POS before printing.");
    const sections = STATIONS.filter(section => job.payload.pages[section]?.length);
    for (const [index, section] of sections.entries()) {
        let root, closing, invoked = false;
        try {
            const doc = browser.document;
            if (!doc?.body || typeof browser.print !== "function") throw new Error("Browser printing is unavailable.");
            root = buildTicket(doc, job, section);
            doc.body.append(root);
            // Force layout before opening the native print sheet. A visible
            // document avoids the blank iOS preview caused by an offscreen frame.
            root.getBoundingClientRect();
            closing = waitForDialogClose(browser, root, sections[index + 1]);
            invoked = true;
            browser.print();
        } catch (error) {
            closing?.cleanup();
            root?.remove();
            if (invoked) {
                throw new Error("Browser print error on ticket #" + job.id + ". Check output in Kitchen Print History before retrying.");
            }
            await acknowledge("failed:" + section);
            const failure = new Error("Could not open browser printing. Select Retry Print.");
            failure.retryable = true;
            throw failure;
        }
        // Never use a timer alone as proof that a sheet closed. If the browser
        // omits afterprint, the visible continuation button remains available.
        await closing.promise;
        closing.cleanup();
        root.remove();
        await acknowledge("submitted:" + section);
    }
}
