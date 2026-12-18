/** @odoo-module **/
export async function dispatch(job, finish, browser = window) {
    if (!job) {
        browser.alert("No new items to print.");
        return;
    }
    const confirm = () => browser.confirm(
        "Ticket #" + job.id + " — did ALL sections print? Check the paper first. OK confirms delivery. Cancel marks the batch failed for retry."
    );
    let ok = false;
    if (job.recover) {
        ok = confirm();
    } else {
        const data = job.payload;
        const frame = browser.document.createElement("iframe");
        frame.style.cssText = "position:fixed;left:-200vw;top:0;width:80mm;height:500px;border:0";
        browser.document.body.append(frame);
        try {
            const doc = frame.contentDocument;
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
            frame.contentWindow.print();
            ok = confirm();
        } catch {
            browser.alert("Printing failed. Check the printer before trying again.");
        } finally {
            frame.remove();
        }
    }
    if (!await finish(job.id, job.token, ok)) throw new Error("Check Kitchen Print History.");
    if (!ok) browser.alert("Batch marked failed. Retry only after checking for partial output.");
}
