const { chromium } = require("playwright-core");
const fs = require("fs");
const assert = require("node:assert/strict");
(async () => {
  const browser = await chromium.launch({ channel: "chrome" });
  try {
    const base = process.env.APP_ORIGIN;
    assert.ok(
      [
        "http://127.0.0.1:3317",
        "http://127.0.0.1:3331","http://127.0.0.1:3327",
        "http://127.0.0.1:3324",
        "http://127.0.0.1:3321",
      ].includes(base),
    );
    const accounts = fs.readFileSync(process.argv[2], "utf8").split("\n");
    async function login(role) {
      const [, email, pass] = accounts
        .find((l) => l.startsWith(role + " "))
        .trim()
        .split(/\s+/);
      const p = await browser.newPage();
      p.setDefaultTimeout(9000);
      p.on("pageerror", (e) =>
        console.error("Browser error", e.message.slice(0, 150)),
      );
      await p.goto(base);
      await p.locator("[name=email]").fill(email);
      await p.locator("[name=password]").fill(pass);
      await p.getByRole("button", { name: "Sign in" }).click();
      await p.getByRole("button", { name: /Team centre/ }).waitFor();
      return p;
    }
    const p = await login("admin"),
      b = await login("buyer");
    const button = (where, name) =>
      where.getByRole("button", { name, exact: true });
    await p.getByRole("button", { name: /Team centre/ }).click();
    const d = p.getByRole("dialog", { name: "Team centre" });
    await button(d, "Departments").click();
    await d.locator("[name=name]").fill("Procurement");
    await button(d, "Create department").click();

    await button(d, "Update department").waitFor();
    await button(d, "Roles").click();
    await d.locator("[name=name]").fill("Procurement clerk");
    await d.locator("[name=actions][value=comment]").check();
    await button(d, "Save role").click();
    await d
      .locator("option")
      .filter({ hasText: "Procurement clerk" })
      .first()
      .waitFor({ state: "attached" });
    await button(d, "Directory").click();
    const entry = d
      .locator("details")
      .filter({ has: p.locator("summary").filter({ hasText: "Demo buyer" }) });
    await entry.locator("summary").click();
    await entry
      .locator("[name=department]")
      .selectOption({ label: "Procurement" });
    await entry.locator("[name=manager]").selectOption({ label: "Demo admin" });
    await entry.locator("[name=title]").fill("Purchaser");
    await button(entry, "Save profile").click();
    await d.locator("summary").filter({ hasText: "Purchaser" }).waitFor();
    await button(d, "Hierarchy").click();
    await d.locator("li li").filter({ hasText: "Purchaser" }).waitFor();
    await button(d, "Agents").click();
    await button(d, "Plan new work").waitFor();
    await button(d, "Close").click();
    console.log(
      "PASS team department, custom role, directory, reporting line and agent controls",
    );
    const result = await p.evaluate(async () => {
      const get = async (path) => (await fetch("/api/" + path)).json();
      const team = await get("team"),
        workspace = await get("workspace");
      const response = await fetch("/api/team", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Lubriflow-Request": "1",
        },
        body: JSON.stringify({
          action: "task",
          version: team.version,
          owner: team.people.find((u) => u.role === "buyer").id,
          target: workspace.state.orders[0].id,
          collection: "orders",
          note: "Check delivery date",
        }),
      });
      return response.status;
    });
    assert.equal(result, 200);
    await b.getByRole("button", { name: /Team centre 1/ }).click();
    const inbox = b.getByRole("dialog", { name: "Team centre" });
    const task = inbox
      .locator("details")
      .filter({ hasText: "Check delivery date" });
    await task.locator("summary").click();
    await task.getByLabel("Decision").selectOption("Done");
    await task.locator("textarea").first().fill("Verified today");
    await button(task, "Save reply").click();
    await inbox.locator("summary").filter({ hasText: "Done" }).waitFor();
    await b.setViewportSize({ width: 390, height: 844 });
    assert.ok(
      await inbox.evaluate((el) => el.scrollWidth <= el.clientWidth + 1),
    );
    console.log(
      "PASS two concurrent staff sessions, notification, task completion and mobile width",
    );
    const credentials = await p.evaluate(async () => {
      const { state } = await (await fetch("/api/workspace")).json();
      const email = crypto.randomUUID() + "@example.invalid",
        password = crypto.randomUUID();
      const saved = await fetch("/api/users", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Lubriflow-Request": "1",
        },
        body: JSON.stringify({
          name: "Test vendor",
          email,
          password,
          role: "supplier",
          supplier_id: state.suppliers[0].id,
        }),
      });
      if (!saved.ok) throw Error("Account setup failed");
      return { email, password };
    });
    const vendor = await browser.newPage();
    vendor.setDefaultTimeout(8000);
    await vendor.goto(base);
    await vendor.locator("[name=email]").fill(credentials.email);
    await vendor.locator("[name=password]").fill(credentials.password);
    await button(vendor, "Sign in").click();
    await vendor.getByText("New request or delivery proposal").click();
    await vendor
      .locator(".team textarea")
      .first()
      .fill("Can we deliver on Monday?");
    await button(vendor, "Submit request").click();
    await vendor.getByText("Submitted for review.").waitFor();
    await p.getByRole("button", { name: /Team centre/ }).click();
    await button(d, "Supplier requests").click();
    await d.locator("summary").filter({ hasText: "Question" }).click();
    await d
      .getByLabel("Message", { exact: true })
      .fill("Please propose an arrival date.");
    await d.locator("[name=status]").selectOption("In review");
    await button(d, "Send reply").click();
    await d.getByText(/Saved/).waitFor();
    await button(vendor, "Refresh requests").click();
    await vendor.locator("summary").filter({ hasText: "In review" }).click();
    await vendor.getByText(/Please propose an arrival date/).waitFor();
    console.log("PASS supplier to administrator conversation and response");
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
