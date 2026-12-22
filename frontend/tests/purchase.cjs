const { chromium } = require("playwright-core");
const assert = require("node:assert/strict");
const { base, payment, inspection } = JSON.parse(
  require("node:fs").readFileSync(0, "utf8"),
);
async function login(page, email, password) {
  await page.goto(base);
  await page.locator("[name=email]").fill(email);
  await page.locator("[name=password]").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByRole("button", { name: "Sign out" }).waitFor();
}
const workspace = async (page) =>
  (await (await page.request.get(base + "/api/workspace")).json()).state;
async function verifyPayment(page) {
  const button = (name) => page.getByRole("button", { name, exact: true });
  await login(page, payment.email, payment.password);
  await button("Assist me").click();
  const dialog = page.getByRole("dialog", { name: "Assist me" });
  const taskButton = (name) =>
    dialog.getByRole("button", { name, exact: true });
  async function confirm(task, expected) {
    await taskButton(task).click();
    if (task.startsWith("Compare"))
      await taskButton("Preview draft PO").click();
    await dialog
      .locator(".lf-preview")
      .filter({ hasText: expected })
      .first()
      .waitFor();
    await dialog
      .getByRole("button", { name: /Confirm reviewed actions/ })
      .click();
    await dialog.getByText(/Completed actions/).waitFor();
  }
  await confirm("Match supplier invoices", /Matched/);
  await confirm("Draft a payment proposal for due invoices", /Pending review/);
  await confirm("Compare quotations and draft an order", /\bDraft\b/);
  await page.reload();
  await button("Assist me").click();
  for (const task of [
    "Match supplier invoices",
    "Draft a payment proposal for due invoices",
    "Compare quotations and draft an order",
  ]) {
    await taskButton(task).click();
    await dialog
      .getByText(/No eligible records|No current quotations/)
      .waitFor();
  }
  await page.setViewportSize({ width: 390, height: 844 });
  await taskButton("All actions").click();
  await dialog.locator(".lf-search input").fill("Review extracted invoices");
  await taskButton("Review extracted invoices").click();
  await dialog.getByText(/No extracted invoices/).waitFor();
  assert.equal(
    await dialog.evaluate((d) => d.scrollWidth > d.clientWidth + 1),
    false,
  );

  await page.setViewportSize({ width: 1366, height: 900 });
  await page.context().clearCookies();
  await login(page, payment.reviewer, payment.password);
  await page.getByText("Financial books", { exact: true }).first().click();
  const workflow = page.locator(
    'select:has(option[value="approvePaymentProposal"])',
  );
  for (const action of ["approvePaymentProposal", "recordPaymentProposal"]) {
    await workflow.selectOption(action);
    await page
      .locator('select[aria-label$="payment proposal" i]')
      .selectOption({ index: 1 });
    if (action === "approvePaymentProposal")
      await page
        .getByLabel("Independent approval reason")
        .fill("Reviewed test invoice");
    else
      await page
        .getByLabel("External bank batch reference")
        .fill("TEST-ONLY-21");
    const response = page.waitForResponse(
      (r) =>
        r.url().endsWith("/api/workspace") && r.request().method() === "POST",
    );
    await button("Save / post").click();
    const out = await (await response).json();
    assert.equal(out.detail, undefined);
    assert.equal(
      out.result?.status,
      action === "approvePaymentProposal" ? "Approved" : "Recorded externally",
    );
  }
  await page.reload();
  await button("Assist me").waitFor();
  const state = await workspace(page);
  assert.equal(state.payments.length, 1);
  assert.equal(state.payments[0].amount, 21);
  assert.equal(state.invoices.find((i) => i.number === "INV-1").status, "Paid");
  console.log("PASS independent finance approval and recorded payment");
}
async function verifyImports(page) {
  await login(page, payment.email, payment.password);
  await page.getByText("Company & controls", { exact: true }).first().click();
  const state = await workspace(page);
  const party = state.suppliers[0].id;
  const ref = "SERVICE-" + Date.now();
  const day = state.invoices[0].date;
  await page.getByLabel("Import type").selectOption("invoice");
  const data = [
    "side,party,reference,date,due,account,amount,taxAmount,gross,reason",
    [
      "supplier",
      party,
      ref,
      day,
      day,
      "LED-PUR",
      200,
      10,
      210,
      "Delivery",
    ].join(","),
  ].join("\n");
  await page.getByLabel("CSV file", { exact: true }).setInputFiles({
    name: "test.csv",
    mimeType: "text/csv",
    buffer: Buffer.from(data),
  });
  await page.getByText("Preview invoice postings").click();
  await page.getByText(/Confirm invoice postings/).waitFor();
  assert.equal(
    (await workspace(page)).accountingDocuments.length,
    state.accountingDocuments.length,
  );
  const response = page.waitForResponse((r) => r.url().endsWith("/confirm"));
  await page.getByText(/Confirm invoice postings/).click();
  assert.equal((await response).status(), 200);
  await page.reload();
  await page.getByText("Assist me").waitFor();
  const result = await workspace(page);
  assert.equal(
    result.accountingDocuments.filter(
      (d) => d.number === ref && d.amount === 210,
    ).length,
    1,
  );
  console.log(
    "PASS browser CSV preview, confirmation, persisted AED 210 invoice",
  );

  await page.getByText("Company & controls", { exact: true }).first().click();
  await page.getByLabel("Import type").selectOption("journal");
  const journal = [
    "reference,date,reason,account,debit,credit",
    ["OPEN-TEST", day, "Opening", "LED-BANK", 800, 0].join(","),
    ["OPEN-TEST", day, "Opening", "SYS-OPEN", 0, 800].join(","),
  ].join("\n");
  await page.getByLabel("CSV file", { exact: true }).setInputFiles({
    name: "journal.csv",
    mimeType: "text/csv",
    buffer: Buffer.from(journal),
  });
  await page.getByText("Preview journals").click();
  const committed = page.waitForResponse((r) => r.url().endsWith("/confirm"));
  await page.getByText(/Confirm journal postings/).click();
  assert.equal((await committed).status(), 200);
  assert.equal(
    (await workspace(page)).journal.filter((j) => j.reference === "OPEN-TEST")
      .length,
    1,
  );
  console.log("PASS opening journal confirmation");
  const invoice = result.accountingDocuments.find((d) => d.number === ref);
  for (const [kind, task, csv] of [
    [
      "settlement",
      "settlements",
      "reference,date,side,party,invoice,bankLedger,amount,total\nPAID-210," +
        day +
        ",supplier," +
        party +
        "," +
        invoice.id +
        ",LED-BANK,210,210",
    ],
    [
      "movement",
      "stock movements",
      "reference,date,item,qty,fromWarehouse,toWarehouse,bin,toBin,lot,serial,amount,reason\nISSUE-5," +
        day +
        "," +
        state.items[0].id +
        ",1,WH-MAIN,,,,,,5,Sample issue",
    ],
  ]) {
    await page.reload();
    await page.getByText("Company & controls", { exact: true }).first().click();
    await page.getByLabel("Import type").selectOption(kind);
    await page.getByLabel("CSV file", { exact: true }).setInputFiles({
      name: kind + ".csv",
      mimeType: "text/csv",
      buffer: Buffer.from(csv),
    });
    await page.getByText("Preview " + task).click();
    const button = page.getByRole("button", { name: "Confirm " + task });
    await button.waitFor();
    const before = await workspace(page);
    const response = page.waitForResponse((r) => r.url().endsWith("/confirm"));
    await button.click();
    assert.equal((await response).status(), 200);
    const after = await workspace(page);
    if (kind === "settlement") {
      assert.equal(after.partyFunds.length, before.partyFunds.length + 1);
      assert.equal(
        after.fundAllocations.find((a) => a.invoice === invoice.id).amount,
        210,
      );
    } else {
      assert.equal(after.items[0].stock, before.items[0].stock - 1);
      assert.equal(after.stockMoves[0].sourceReference, "ISSUE-5");
    }
    console.log("PASS browser import " + task);
  }
  const reportResponse = page.waitForResponse((r) =>
    r.url().includes("/api/finance?"),
  );
  await page.getByText("Financial books", { exact: true }).first().click();
  const report = (await (await reportResponse).json()).reports;
  assert.equal(report.balanceDifference, 0);
  assert.ok(report.reconciliation.every((r) => r.difference === 0));
  for (const [label, rows] of [
    ["Trial balance", report.trial],
    ["General ledger", report.ledgerDrilldown],
    ["Invoice ageing", report.ageing],
    ["Control balances", report.reconciliation],
    ["Cash movements", report.cashFlow.entries],
  ]) {
    const pending = page.waitForEvent("download");
    await page
      .getByRole("button", { name: label + " CSV", exact: true })
      .click();
    const artifact = await pending;
    const csv = require("node:fs").readFileSync(await artifact.path(), "utf8");
    const parsed = csv
      .split("\r\n")
      .map((row) => row.slice(1, -1).split('","'));
    const headers = parsed.shift();
    assert.equal(parsed.length, rows.length);
    for (const [idx, fields] of parsed.entries()) {
      assert.deepEqual(
        fields,
        headers.map((h) => String(rows[idx][h] ?? "")),
      );
    }
  }
  console.log("PASS five finance CSV downloads reconciled with saved data");
}
async function verifyReturns(page) {
  const click = async (name) =>
    page.getByRole("button", { name, exact: true }).first().click();
  const row = (id, name) =>
    page
      .locator("tr")
      .filter({ hasText: id })
      .getByRole("button", { name, exact: true })
      .click();
  async function save(button) {
    const response = page.waitForResponse(
      (r) =>
        r.url().endsWith("/api/workspace") && r.request().method() === "POST",
    );
    await button();
    const out = await (await response).json();
    assert.equal(out.detail, undefined);
    assert.ok(out.result);
    return out.result;
  }

  await login(page, inspection.email, inspection.password);
  await click("Purchase invoices");
  const data = await workspace(page);
  const hold = data.receipts.find((r) => r.status === "Inspection hold");
  if (hold) {
    const bill = await save(() => row("HOLD-BILL", "Match"));
    assert.equal(bill.status, "Exception");
    assert.match(bill.reason, /insufficient/);
    await click("Goods receipts");
    await row(hold.id, "Reject inspection");
    await page.getByLabel("Reason / narration").fill("QA rejection");
    assert.equal((await save(() => click("Save voucher"))).status, "Rejected");
    await click("Purchase invoices");
  }
  if (!data.credits.length) {
    await row("INV-1", "Credit");
    await page.getByLabel("Supplier credit reference").fill("CR-TEST");
    await page.getByLabel("qty", { exact: true }).fill("2");
    await page.getByLabel("Reason / narration").fill("Damaged cartons");
    assert.equal((await save(() => click("Save voucher"))).amount, 10.5);
  }
  await click("Goods receipts");
  const receipt = data.receipts.find((r) => r.lines[0].qty === 4);
  if (!data.returns.length) {
    await row(receipt.id, "Return");
    await page.getByLabel("qty", { exact: true }).fill("2");
    await page.getByLabel("Reason / narration").fill("Damaged cartons");
    await save(() => click("Save voucher"));
  }
  await page.reload();
  await page.getByText("Assist me").waitFor();
  const state = await workspace(page);
  assert.equal(state.items.find((i) => i.name === "Cartons").stock, 8);
  assert.equal(
    state.items.find((i) => i.name === "Inspected cartons").stock,
    0,
  );
  assert.equal(state.credits[0].amount, 10.5);
  assert.equal(
    state.invoices.find((i) => i.number === "HOLD-BILL").status,
    "Exception",
  );
  console.log(
    "PASS inspection rejection, invoice exception, supplier credit and return",
  );
  await page.locator(".locale-select select").selectOption("ar");
  await page.locator("html[dir=rtl]").waitFor();
  await click("المساعد");
  await page
    .getByRole("dialog")
    .getByRole("button", {
      name: "إعداد مقترح سداد للفواتير المستحقة",
      exact: true,
    })
    .click();
  await page.getByText(/تأكيد الإجراءات المعروضة/).waitFor();
  console.log("PASS Arabic RTL payment preview");
  await click("إغلاق");
  await click("أوامر الشراء");
  await click("إنشاء أمر الشراء");
  await page.getByRole("button", { name: "حفظ السند" }).waitFor();
  await page.getByLabel("الصنف", { exact: true }).waitFor();
  console.log("PASS Arabic purchase order entry");
  await page
    .locator("#voucher-form")
    .getByRole("button", { name: "إلغاء", exact: true })
    .click();
  await click("فواتير الموردين");
  await click("INV-1");
  const popup = page.waitForEvent("popup");
  await click("Print tax document");
  const doc = await popup;
  await doc.locator("html[dir=rtl]").waitFor();
  await doc.getByText("فاتورة ضريبية").waitFor();
  assert.match(await doc.locator("body").innerText(), /INV-1/);
  assert.equal(
    (
      await doc
        .locator("table")
        .last()
        .locator("tr")
        .last()
        .locator("th")
        .last()
        .innerText()
    ).trim(),
    "21",
  );
  await doc.close();
  console.log("PASS Arabic invoice print preview and AED 21 total");
}
async function verifyManual(page) {
  await login(page, payment.buyer, payment.password);
  const data = await workspace(page);
  assert.equal(data.settings.separation, true);
  async function changeUser(email) {
    await click("Sign out");
    await page.locator("[name=email]").waitFor();
    await login(page, email, payment.password);
    await click("Purchase orders");
  }
  const click = (name) =>
    page.getByRole("button", { name, exact: true }).click();
  const row = (id, name) =>
    page
      .locator("tr")
      .filter({ hasText: id })
      .getByRole("button", { name, exact: true })
      .click();
  async function save(action = () => click("Save voucher")) {
    const [response] = await Promise.all([
      page.waitForResponse(
        (r) =>
          r.url().endsWith("/api/workspace") && r.request().method() === "POST",
      ),
      action(),
    ]);
    const out = await response.json();
    assert.equal(response.status(), 200, out.detail);
    return out.result;
  }
  await click("Purchase orders");
  await click("New Purchase order");
  await page
    .locator('select:has(option[value="' + data.suppliers[0].id + '"])')
    .first()
    .selectOption(data.suppliers[0].id);
  await page.getByLabel("Item", { exact: true }).selectOption(data.items[0].id);
  await page.getByLabel("qty", { exact: true }).fill("2");
  await page.getByLabel("price", { exact: true }).fill("5");
  const po = await save();
  let order = await save(() => row(po.id, "Submit"));
  assert.equal(order.status, "Pending approval");
  assert.equal(
    await page.getByRole("button", { name: "Approve stage" }).count(),
    0,
  );
  await changeUser(payment.approver);
  order = await save(() => row(po.id, "Approve stage"));
  assert.equal(order.status, "Approved");
  await changeUser(payment.buyer);
  await save(() => row(po.id, "Record dispatch"));
  await changeUser(payment.stores);
  await row(po.id, "Receive");
  await save();
  await changeUser(payment.reviewer);
  await row(po.id, "Enter bill");
  await page.getByLabel("Supplier invoice reference").fill("MANUAL-1");
  const invoice = await save();
  await click("Purchase invoices");
  for (const name of ["Match", "Post"]) await save(() => row("MANUAL-1", name));
  await row("MANUAL-1", "Record payment");
  await page.getByLabel("Amount paid").fill(String(invoice.amount));
  await page.getByLabel("External payment reference").fill("TEST-10");
  await save();
  await changeUser(payment.buyer);
  await save(() => row(po.id, "Close order"));
  await changeUser(payment.reviewer);
  await page.reload();
  await page.getByText("Assist me").waitFor();
  const state = await workspace(page);
  assert.equal(state.orders.find((o) => o.id === po.id).status, "Closed");
  assert.equal(state.invoices.find((i) => i.id === invoice.id).status, "Paid");
  assert.equal(
    state.items.find((i) => i.id === data.items[0].id).stock,
    data.items[0].stock + 2,
  );
  console.log(
    "PASS buyer, approver, stores and finance through payment and closure",
  );
  await click("Bank reconciliation");
  await click("New Bank statement line");
  await page.getByLabel("Bank statement reference").fill("TEST-10");
  await page.getByLabel("Amount", { exact: true }).fill(String(invoice.amount));
  await page
    .locator('select:has(option[value="credit"])')
    .selectOption("credit");
  const statement = await save();
  await click("Assist me");
  const dialog = page.getByRole("dialog", { name: "Assist me" });
  await dialog
    .getByRole("button", { name: "Reconcile exact bank matches", exact: true })
    .click();
  const approve = dialog.getByRole("button", {
    name: /Confirm reviewed actions/,
  });
  await approve.waitFor();
  assert.equal(
    (await workspace(page)).bankStatements.find((b) => b.id === statement.id)
      .status,
    "Unreconciled",
  );
  await approve.click();
  await dialog.getByText(/Completed actions/).waitFor();
  await page.reload();
  await page.getByText("Assist me").waitFor();
  const reconciled = await workspace(page);
  const match = reconciled.bankStatements.find((b) => b.id === statement.id);
  assert.equal(match.status, "Reconciled");
  assert.equal(
    match.transaction,
    state.payments.find((p) => p.reference === "TEST-10").id,
  );
  assert.equal(reconciled.payments.length, state.payments.length);
  console.log(
    "PASS bank preview, confirmation, single payment and persisted match",
  );
}
async function main() {
  const browser = await chromium.launch({ channel: "chrome" });
  try {
    const entry = await browser.newPage();
    await entry.goto(base);
    await entry.getByRole("button", { name: "العربية" }).click();
    await entry.locator("html[dir=rtl]").waitFor();
    await entry.getByRole("button", { name: "تسجيل الدخول" }).waitFor();
    assert.equal(
      await entry.locator("[name=code]").getAttribute("type"),
      "password",
    );
    await entry.close();
    for (const verify of [
      verifyPayment,
      verifyImports,
      verifyManual,
      verifyReturns,
    ]) {
      const page = await browser.newPage();
      page.setDefaultTimeout(15000);
      const errors = [];
      page.on("pageerror", (error) => errors.push(error.message));
      await verify(page);
      assert.deepEqual(errors, []);
      await page.close();
    }
  } finally {
    await browser.close();
  }
}
main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
