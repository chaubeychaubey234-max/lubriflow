const { chromium } = require("playwright-core"),
  fs = require("fs"),
  assert = require("node:assert/strict");
(async () => {
  const browser = await chromium.launch({ channel: "chrome" });
  try {
    const base = process.env.APP_ORIGIN;
    assert.ok(
      [
        "http://127.0.0.1:3317",
        "http://127.0.0.1:3331",
        "http://127.0.0.1:3327",
      ].includes(base),
    );
    const lines = fs.readFileSync(process.argv[2], "utf8").split("\n");
    async function login(role) {
      const [, email, password] = lines
        .find((l) => l.startsWith(role + " "))
        .split(/\s+/);
      const p = await browser.newPage();
      p.setDefaultTimeout(10000);
      p.on("pageerror", (e) => console.error(e.message.slice(0, 120)));
      await p.goto(base);
      await p.locator("[name=email]").fill(email);
      await p.locator("[name=password]").fill(password);
      await p.getByRole("button", { name: "Sign in" }).click();
      return p;
    }
    const p = await login("admin");
    await p.getByRole("button", { name: "Correction requests" }).click();
    const requests = p.getByRole("dialog", { name: "Correction requests" });
    await requests.getByLabel("Record type").selectOption("items");
    await requests.getByLabel("Record to review").selectOption({ index: 1 });
    await requests
      .getByLabel("Reason or resolution")
      .fill("Check item classification");
    await requests.getByRole("button", { name: "Submit request" }).click();
    await requests.getByRole("button", { name: "Save revision" }).click();
    await requests
      .getByLabel("Reason or resolution")
      .fill("Please verify catalogue category");
    await requests.getByRole("button", { name: "Save revision" }).click();
    await requests.getByText(/Prior versions/).waitFor();
    await requests
      .getByRole("button", { name: "Withdraw", exact: true })
      .click();
    await requests
      .getByLabel("Reason or resolution")
      .fill("No changes required");
    await requests
      .getByRole("button", { name: "Withdraw", exact: true })
      .click();
    await requests.getByText("No changes required").waitFor();
    await requests.getByLabel("Entry type").selectOption("Note");
    await requests.getByLabel("Record to review").selectOption({ index: 1 });
    await requests
      .getByLabel("Reason or resolution")
      .fill("Personal follow-up");
    await requests.getByRole("button", { name: "Save personal note" }).click();
    await requests.getByRole("button", { name: "Edit personal note" }).click();
    await requests
      .getByLabel("Reason or resolution")
      .fill("Updated personal follow-up");
    await requests.getByRole("button", { name: "Save personal note" }).click();
    await requests.getByText(/Updated personal follow-up/).waitFor();
    console.log("PASS versioned personal record note");
    await requests.getByRole("button", { name: "Close", exact: true }).click();
    console.log("PASS correction request and withdrawal history");
    await p.getByRole("button", { name: "Edit records" }).click();
    const edit = p.getByRole("dialog", { name: "Edit records" });
    await edit
      .getByRole("combobox", { name: "Record type" })
      .selectOption("items");
    await edit
      .getByRole("combobox", { name: "Field" })
      .selectOption("itemCategory");
    await edit
      .getByRole("combobox", { name: "Target record" })
      .selectOption({ index: 1 });
    await edit.getByLabel("New value").fill("Packaging review");
    await edit.getByLabel("Reason for change").fill("Classification");
    await edit.getByText("Add to workflow").click();
    await edit
      .getByRole("combobox", { name: "Field" })
      .selectOption("itemLeadTime");
    await edit
      .getByRole("combobox", { name: "Target record" })
      .selectOption({ index: 1 });
    await edit.getByLabel("New value").fill("27");
    await edit.getByText("Add to workflow").click();
    await edit.getByText(/Preview changes/).click();
    await edit.getByText("Confirm changes").click();
    await edit.getByText(/Saved changes/).waitFor();
    await edit.getByText("Close", { exact: true }).click();
    const saved = await p.evaluate(
      async () => (await (await fetch("/api/workspace")).json()).state.items[0],
    );
    assert.equal(saved.leadDays, 27);
    assert.equal(saved.category, "Packaging review");
    console.log(
      "PASS confirmed two separate field changes from the global editor",
    );
    await p.locator(".lf-trigger").first().click();
    const search = p.getByLabel("Describe a task");
    await search.fill(
      "Could you please change the category of " +
        saved.id +
        " to Office because audit then change its item lead time to 12 days because new lead time?",
    );
    await search.press("Enter");
    await p.getByText(/Confirm the entire sequence/).waitFor();
    await p.locator(".lf-confirm").click();
    await p
      .getByText(/Completed actions/)
      .first()
      .waitFor();
    const updated = await p.evaluate(
      async () => (await (await fetch("/api/workspace")).json()).state.items[0],
    );
    assert.equal(updated.category, "Office");
    assert.equal(updated.leadDays, 12);
    console.log("PASS conversational English follow-up and persisted edits");
    await p.keyboard.press("Escape");
    await p.locator(".lf-trigger").first().click();
    await search.fill("Draft purchase orders then submit them for approval");
    await p.getByText(/Multi-step workflows and saved routines/).click();
    p.once("dialog", (dialog) => dialog.accept("Daily order run"));
    await p.getByRole("button", { name: "Save routine", exact: true }).click();
    await p
      .getByRole("button", { name: "Daily order run", exact: true })
      .click();
    await p.getByText(/Confirm the entire sequence/).waitFor();
    await p.locator(".lf-confirm").click();
    await p
      .getByText(/Completed actions/)
      .first()
      .waitFor();
    await p.keyboard.press("Escape");
    const count = await p.evaluate(async () => {
      const { state } = await (await fetch("/api/workspace")).json();
      return state.orders.filter(
        (o) => o.source?.startsWith("PR-") && o.status === "Pending approval",
      ).length;
    });
    assert.equal(count, 2);
    console.log(
      "PASS saved routine converts two requests and submits only new orders",
    );
    await p.getByRole("button", { name: /Team centre/ }).click();
    const d = p.getByRole("dialog", { name: "Team centre" });
    await d.getByRole("button", { name: "Roles", exact: true }).click();
    await d.locator("form select").first().selectOption("requester");
    await d.locator("[name=name]").fill("Isolated requester");
    await d.locator("[name=scope]").selectOption("own");
    await d.locator("[name=modules][value=requisitions]").check();
    await d.locator("[name=fields][value=lines]").check();
    await d.locator("[name=fields][value=amounts]").check();
    await d.getByText("Hide fields for individual record types").click();
    await d
      .locator("summary")
      .filter({ hasText: /^requisitions$/ })
      .click();
    await d.locator('[name="hide.requisitions"][value=amounts]').check();
    await d.locator("[name=actions][value=requisition]").check();
    await d.locator("[name=actions][value=adjustRequest]").check();
    await d.locator("[name=fields][value=notes]").check();
    await d.locator("[name=actions][value=requestNote]").check();
    await d.locator("[name=automate]").check();
    await d.getByText("Reports and CSV exports").click();
    await d.locator("[name=exports][value=requisitions]").check();
    await d.getByText("Save role", { exact: true }).click();
    await d
      .locator("option")
      .filter({ hasText: "Isolated requester" })
      .first()
      .waitFor({ state: "attached" });
    await d.getByRole("button", { name: "Directory", exact: true }).click();
    const entry = d.locator("details").filter({
      has: p.locator("summary").filter({ hasText: "Demo requester" }),
    });
    await entry.locator("summary").click();
    await entry
      .locator("[name=policy]")
      .selectOption({ label: "Isolated requester" });
    const response = p.waitForResponse(
      (r) => r.url().endsWith("/api/team") && r.request().method() === "POST",
    );
    await entry.getByText("Save profile").click();
    assert.ok((await response).ok());
    const staff = await login("requester");
    await staff.getByText("Purchasing desk").waitFor();
    await staff.locator("[name=qty]").fill("3");
    staff.once("dialog", (dialog) => dialog.accept());
    await staff.getByRole("button", { name: "Submit request" }).click();
    await staff.getByText(/Saved · PR-/).waitFor();
    await staff.reload();
    await staff.locator("summary").filter({ hasText: /PR-/ }).waitFor();
    assert.equal(
      await staff.locator("summary").filter({ hasText: /PR-/ }).count(),
      1,
    );
    await staff.getByRole("button", { name: "Edit records" }).click();
    const restricted = staff.getByRole("dialog", { name: "Edit records" });
    await restricted
      .getByRole("combobox", { name: "Target record" })
      .selectOption({ index: 1 });
    await restricted.getByLabel("New value").fill("Warehouse pickup");
    await restricted
      .getByLabel("Reason for change")
      .fill("Delivery preference");
    await restricted.getByText("Add to workflow").click();
    await restricted.getByText(/Preview changes/).click();
    await restricted.getByText("Confirm changes").click();
    await restricted.getByText(/Saved changes/).waitFor();
    await restricted.getByText("Close", { exact: true }).click();
    console.log(
      "PASS private workflow changes only an authorized request note",
    );
    await staff.getByText("Change my requested quantity").click();
    await staff
      .getByRole("combobox", { name: "Document" })
      .selectOption({ index: 1 });
    await staff.getByLabel("New quantity").fill("6");
    await staff.getByLabel("Reason", { exact: true }).fill("Additional units");
    staff.once("dialog", (dialog) => dialog.accept());
    await staff.getByRole("button", { name: "Review change" }).click();
    await staff.getByText(/Saved · PR-/).waitFor();
    const file = staff.waitForEvent("download");
    await staff
      .getByRole("button", { name: /Export all permitted rows/ })
      .click();
    assert.equal((await file).suggestedFilename(), "requisitions.csv");
    console.log(
      "PASS restricted requester changes quantity and exports authorized records",
    );
    const record = await staff.evaluate(
      async () =>
        (await (await fetch("/api/workspace")).json()).state.records
          .requisitions[0],
    );
    assert.equal(record.lines[0].qty, 6);
    assert.equal(record.note, "Warehouse pickup");
    assert.ok(record.lines.length && !("price" in record.lines[0]));
    await staff.getByRole("searchbox").fill("Count pending requisitions");
    await staff.getByText("Visible records · requisitions · 1").waitFor();
    console.log("PASS record override and visible status count");
    console.log(
      "PASS private desk restricts records and preserves submitted request",
    );
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
