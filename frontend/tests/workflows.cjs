const { chromium } = require("playwright-core"),
  fs = require("fs"),
  assert = require("node:assert/strict");
(async () => {
  const browser = await chromium.launch({ channel: "chrome" });
  try {
    const base = process.env.APP_ORIGIN;
    assert.ok(
      ["http://127.0.0.1:3317", "http://127.0.0.1:3327"].includes(base),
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
    await p.locator(".lf-trigger").first().click();
    const search = p.getByLabel("Describe a task");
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
