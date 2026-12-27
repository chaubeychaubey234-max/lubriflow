const { chromium } = require("playwright-core"),
  fs = require("fs");
(async () => {
  const browser = await chromium.launch({ channel: "chrome" });
  let admin;
  const roles = new Set();
  try {
    for (const line of fs
      .readFileSync(process.argv[2], "utf8")
      .split("\n")
      .filter((l) => l.includes("@example.invalid"))) {
      const [role, email, password] = line.trim().split(/\s+/),
        p = await browser.newPage();
      p.setDefaultTimeout(6500);
      roles.add(role);
      const started = Date.now();
      await p.goto(
        ["http://127.0.0.1:3331","http://127.0.0.1:3327","http://127.0.0.1:3321","http://127.0.0.1:3324"].includes(process.env.APP_ORIGIN)
          ? process.env.APP_ORIGIN
          : "http://127.0.0.1:3317",
      );
      await p.locator("[name=email]").fill(email);
      await p.locator("[name=password]").fill(password);
      await p.getByRole("button", { name: "Sign in" }).click();
      await p.locator(".sidebar nav button").first().waitFor();
      await p.locator(".lf-navgroup button").first().click();
      await p
        .locator(".lf-navgroup button")
        .first()
        .evaluate((el) => {
          if (el.getAttribute("aria-current") !== "page")
            throw Error("Navigation failed");
        });
      console.log("FIRST_LINK_MS", role, Date.now() - started);
      if (role === "buyer") {
        const queue = p
          .locator("details")
          .filter({ has: p.locator(".lf-queue-line") })
          .first();
        await queue.locator("summary").first().click();
        const notice = p.locator(".lf-queue-line").first();
        await notice.locator("summary").click();
        await notice
          .getByRole("button", { name: /Take ownership|تولي المتابعة/ })
          .click();
        await notice
          .locator("summary")
          .filter({ hasText: /Assigned to me|مسندة إلي/ })
          .waitFor();
        console.log("PASS buyer takes ownership");
        let attempts = 0;
        await p.route("**/api/assist/orders?*", (route) =>
          ++attempts === 1 ? route.abort() : route.continue(),
        );
        const recovered = p.waitForResponse(
          (r) => r.url().includes("/api/assist/orders?") && r.ok(),
          { timeout: 12000 },
        );
        await p.locator(".lf-trigger").first().click();
        await recovered;
        if (attempts < 2) throw Error("Missing retry");
        console.log("PASS polling retry");
        await p
          .getByRole("button", {
            name: /Review overdue deliveries|مراجعة التوريدات المتأخرة/,
          })
          .click();
        const clear = p.getByRole("button", {
          name: /Clear delivery review|مسح مراجعة التوريدات/,
        });
        await clear.waitFor();
        if (
          await p
            .getByRole("button", { name: /Preview reminders|معاينة التذكيرات/ })
            .isEnabled()
        )
          throw Error("Unselected orders cannot be chased");
        await clear.click();
        await clear.waitFor({ state: "hidden" });
        console.log("PASS buyer overdue review and clear");
        await p.keyboard.press("Escape");
      }
      console.log(
        "ROLE",
        role,
        await p.locator(".brand small").innerText(),
        await p.locator("nav button").count(),
      );
      const links = p.locator(".lf-navgroup button");
      const count = await links.count();
      for (let i = 0; i < count; i++) {
        const link = links.nth(i);
        await p.setViewportSize({ width: 1366, height: 850 });
        await link.click();
        await p.waitForFunction(
          (i) =>
            document
              .querySelectorAll(".lf-navgroup button")
              [i]?.getAttribute("aria-current") === "page",
          i,
        );
        for (const width of [1366, 390]) {
          await p.setViewportSize({ width, height: 850 });
          const excess = await p.evaluate(
            () => document.documentElement.scrollWidth - innerWidth,
          );
          if (excess > 0)
            throw Error(
              "OVERFLOW " +
                role +
                " " +
                i +
                " " +
                width +
                " " +
                (await p.evaluate(() =>
                  JSON.stringify(
                    Array.from(document.querySelectorAll("main *"))
                      .filter(
                        (el) =>
                          el.getBoundingClientRect().right > innerWidth &&
                          el.getBoundingClientRect().left < innerWidth,
                      )
                      .slice(0, 8)
                      .map((el) => [
                        el.tagName,
                        el.className,
                        el.parentElement.className,
                        el.getBoundingClientRect().right,
                      ]),
                  ),
                )),
            );
        }
      }
      console.log("NAVIGATED", role, count);
      await p.setViewportSize({ width: 1366, height: 850 });
      await links.first().click();
      if (role === "admin" || role === "finance") {
        if (role === "admin") admin = p;
        await admin.locator(".locale-select select").selectOption("en");
        await admin.locator("html[dir=ltr]").waitFor();
        if (role === "finance") await p.reload();
        await p
          .locator("nav")
          .getByRole("button", { name: "Financial books", exact: true })
          .click();
        await p.locator(".toolbar").first().waitFor();
        if (role === "finance") {
          await p.locator(".lf-trigger").first().click();
          const request = p
            .locator(".lf-assistant")
            .getByLabel("Describe a task");
          await request.fill("Prepare payments except for Atlas Tools");
          await request.press("Enter");
          await p.getByText(/Choose an action explicitly/).waitFor();
          await request.fill("Prepare payments for Dune Packaging");
          await request.press("Enter");
          await p
            .getByText(/Proposal only. Requires independent approval/)
            .waitFor();
          await p.keyboard.press("Escape");
          console.log(
            "PASS constrained payment request, cancellation and unsupported restriction",
          );
          const cash = p.locator(".cash-review");
          await cash.getByText("Review cash outlook", { exact: true }).click();
          await cash
            .getByText("Select earliest eligible", { exact: true })
            .click();
          await cash
            .getByText("Preview payment proposal", { exact: true })
            .click();
          await cash
            .getByText("Confirm proposal for review", { exact: true })
            .click();
          await cash.getByText(/Saved for independent review/).waitFor();
          await cash.getByText("Review cash outlook", { exact: true }).click();
          await cash
            .locator("summary")
            .filter({ hasText: /PP-/ })
            .first()
            .waitFor();
          console.log("PASS finance proposal preview, confirm and reload");
          const assist = p.locator(".lf-assistant");
          await p.locator(".lf-trigger").first().click();
          const ask = assist.getByLabel("Describe a task");
          await ask.fill("Explain invoice differences");
          await ask.press("Enter");
          await assist.getByText("Refresh checks", { exact: true }).waitFor();
          await assist
            .locator("summary")
            .filter({ hasText: "Review required" })
            .first()
            .click();
          await assist
            .getByText(/Net unit price/)
            .first()
            .waitFor();
          await assist.getByText("All actions", { exact: true }).click();
          await ask.fill("Show cash forecast");
          await ask.press("Enter");
          await assist.getByText("Refresh outlook", { exact: true }).waitFor();
          await p.keyboard.press("Escape");
          console.log(
            "PASS finance assistant invoice evidence and cash forecast",
          );
          await admin.reload();
          await admin.locator(".locale-select select").waitFor();
        }
        for (const lang of ["en", "ar"]) {
          if (lang === "ar") {
            await admin.locator(".locale-select select").selectOption("ar");
            await admin.locator("html[dir=rtl]").waitFor();
            if (role === "finance") {
              await p.reload();
              await p
                .locator("nav")
                .getByRole("button", { name: "الحسابات", exact: true })
                .click();
            }
          }
          for (const width of [1366, 1280, 1093, 911, 683, 390]) {
            await p.setViewportSize({ width, height: 850 });
            await p.waitForTimeout(100);
            const overflow = await p.evaluate(
              () => document.documentElement.scrollWidth - innerWidth,
            );
            console.log("BOOKS", role, lang, width, overflow);
            if (overflow > 0) throw Error("Books overflow");
            const close = p.getByRole("button", {
              name: lang === "ar" ? "إغلاق الفترة" : "Close period",
              exact: true,
            });
            await close.focus();
            await p.keyboard.press("Shift+Tab");
            await p.keyboard.press("Tab");
            if (!(await close.evaluate((el) => el === document.activeElement)))
              throw Error("Keyboard access failed");
          }
        }
      }
      if (role !== "admin") await p.close();
    }
    if (roles.size !== 8) throw Error("Missing roles");
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e.message);
  process.exitCode = 1;
});
