/** @odoo-module **/
// This status records a browser print request, not physical paper delivery.
export async function dispatch(job, finish, browser = window) {
    if (!job) return;
    // Retry only the acknowledgement, never the print itself, if its response is lost.
    async function acknowledge(outcome) {
        for (let attempt = 0; attempt < 2; attempt++) {
            try {
                if (await finish(job.id, job.token, outcome)) return;
            } catch { /* an identical acknowledgement is idempotent */ }
        }
        throw new Error("Could not record ticket #" + job.id + ". Check Kitchen Print History before printing again.");
    }
    if (job.recover) {
        // Legacy or interrupted jobs need a separate administrator review.
        let outcome = browser.confirm("Resolve ticket #" + job.id + ": did all sections print?");
        if (!outcome && Object.keys(job.payload.pages).length === 2) {
            for (const section of Object.keys(job.payload.pages)) {
                if (browser.confirm("Did only " + section + " print?")) { outcome = section; break; }
            }
        }
        if (!outcome && !browser.confirm("Confirm that no section printed?")) return;
        await acknowledge(outcome);
        return;
    }
    let frame;
    let invoked = false;
    try {
        const data = job.payload;
        frame = browser.document.createElement("iframe");
        frame.style.cssText = "position:fixed;left:-200vw;top:0;width:80mm;height:500px;border:0";
        browser.document.body.append(frame);
        const doc = frame.contentDocument;
        if (!doc?.body || !doc.head || typeof frame.contentWindow?.print !== "function") {
            throw new Error("Browser printing is unavailable.");
        }
        const style = doc.createElement("style");
        style.textContent = "@page{margin:0}body{margin:0;color:black;font:12pt monospace;overflow-wrap:anywhere}article{box-sizing:border-box;padding:2mm;width:" +
            (data.paper === "58" ? "48" : "72") + "mm}article+article{break-before:page}h1{text-align:center;font-size:19pt}div{border-top:1px dashed;padding:2mm 0;break-inside:avoid}p{white-space:pre-wrap;margin:1mm 0}";
        doc.head.append(style);
        function add(parent, tag, value) {
            const el = doc.createElement(tag);
            if (value) el.textContent = value;
            parent.append(el);
            return el;
        }
        for (const [section, items] of Object.entries(data.pages)) {
            if (!items.length) continue;
            const page = add(doc.body, "article");
            add(page, "h1", (data.reprint ? "REPRINT · " : "") + section);
            add(page, "b", "Table " + data.table);
            add(page, "p", "Order " + data.order + " · #" + job.id);
            add(page, "p", "Waiter " + data.waiter);
            add(page, "p", new Date().toLocaleString());
            for (const item of items) {
                const row = add(page, "div");
                add(row, "b", (item.cancel ? "CANCEL " : "") + item.qty + " × " + item.product);
                if (item.note) add(row, "p", item.note);
            }
            if (data.note) add(page, "div", data.note);
        }
        if (!doc.body.childElementCount) throw new Error("Empty ticket");
        const printWindow = frame.contentWindow;
        // Mobile Safari may return before the system print sheet closes. Keep
        // the document alive through afterprint (or a bounded fallback).
        const cleanup = () => frame.remove();
        const expiry = browser.setTimeout(cleanup, 5 * 60 * 1000);
        printWindow.addEventListener("afterprint", () => {
            browser.clearTimeout(expiry);
            browser.setTimeout(cleanup, 1000);
        }, {once: true});
        invoked = true;
        printWindow.print();
    } catch (error) {
        frame?.remove();
        if (invoked) {
            // A throwing print implementation may already have queued output.
            // Leave it pending; never automatically submit a second ticket.
            throw new Error("Browser print error on ticket #" + job.id + ". Check output in Kitchen Print History before retrying.");
        }
        await acknowledge(false);
        const failure = new Error("Could not open browser printing. Select Retry Print.");
        failure.retryable = true;
        throw failure;
    }
    await acknowledge("submitted");
}
