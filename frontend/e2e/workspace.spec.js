import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

// Deterministic publisher fixtures are used only in tests; production always calls Crossref.
const publication = (i = 1) => ({
  DOI: `10.1000/test${i}`,
  title: [`Evidence-based retrieval study ${i}`],
  author: [{ given: "Ada", family: "Researcher" }],
  published: { "date-parts": [[2025]] },
  "container-title": ["Research Journal"],
  abstract:
    "<jats:p>We evaluate retrieval against a baseline and report its limitations.</jats:p>",
  "is-referenced-by-count": 42,
});
async function authenticateTestUser(page) {
  await page.addInitScript(() => {
    sessionStorage.setItem(
      "scientia.session-token",
      "e2e-session-token-not-valid-outside-this-test",
    );
  });
  await page.route("**/api/auth/me", (route) =>
    route.fulfill({
      json: { user: { id: "e2e-user", email: "researcher@example.test" } },
    }),
  );
  await page.route("**/api/health", (route) =>
    route.fulfill({
      json: {
        mode: "advanced (Gemini)",
        retrieval: "hybrid_bm25",
        storage_mode: "ephemeral",
      },
    }),
  );
  await page.route("**/api/documents", (route) =>
    route.fulfill({ json: { documents: [] } }),
  );
  await page.route("**/api/research/review", (route) =>
    route.fulfill({
      json: {
        response: "Deterministic UI fixture; not a generated research result.",
        sources: [],
        mode: "test_fixture",
      },
    }),
  );
}
async function search(page) {
  await page.route("https://api.crossref.org/works?**", (route) =>
    route.fulfill({
      json: {
        message: {
          items: [publication(1), publication(2)],
          "total-results": 28,
        },
      },
    }),
  );
  await page.getByRole("textbox", { name: "Research query" }).fill("retrieval");
  await page.getByRole("button", { name: "Search academic papers" }).click();
  await expect(
    page.getByRole("heading", { name: "Evidence-based retrieval study 1" }),
  ).toBeVisible();
}
test("search, filtering, bookmarking, notes, comparison and export survive navigation", async ({
  page,
}) => {
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await authenticateTestUser(page);
  await page.goto("./");
  await search(page);
  await page.getByLabel("From year", { exact: true }).selectOption("2024");
  await expect(
    page.getByRole("heading", { name: "Evidence-based retrieval study 1" }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Bookmark paper", exact: true })
    .nth(1)
    .click();
  await page
    .getByRole("button", { name: "Bookmark paper", exact: true })
    .first()
    .click();
  await page.getByRole("button", { name: "My library" }).click();
  await page
    .getByRole("textbox", {
      name: "Notes for Evidence-based retrieval study 1",
    })
    .fill("Check evaluation reproducibility.");
  await page.getByRole("checkbox").first().check();
  await page.getByRole("checkbox").nth(1).check();
  await page.getByRole("button", { name: "Review 2 papers" }).click();
  await expect(page.getByRole("table")).toBeVisible();
  const downloaded = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export report" }).click();
  expect((await downloaded).suggestedFilename()).toBe(
    "scientia-literature-review.md",
  );
  await page.getByRole("button", { name: "My library" }).click();
  await page.reload();
  await expect(
    page.getByRole("textbox", {
      name: "Notes for Evidence-based retrieval study 1",
    }),
  ).toHaveValue("Check evaluation reproducibility.");
  expect(errors).toEqual([]);
});
test("publication API errors and empty states stay actionable", async ({
  page,
}) => {
  await authenticateTestUser(page);
  await page.route("https://api.crossref.org/works?**", (route) =>
    route.fulfill({ status: 500, body: "{}" }),
  );
  await page.goto("./");
  await page
    .getByRole("textbox", { name: "Research query" })
    .fill("unknown topic");
  await page.getByRole("button", { name: "Search academic papers" }).click();
  await expect(page.getByRole("alert")).toContainText("500");
  await page.unroute("https://api.crossref.org/works?**");
  await page.route("https://api.crossref.org/works?**", (route) =>
    route.fulfill({ json: { message: { items: [], "total-results": 0 } } }),
  );
  await page.getByRole("button", { name: "Search academic papers" }).click();
  await expect(
    page.getByRole("heading", { name: "No papers found" }),
  ).toBeVisible();
});
test("hash navigation, browser back, theme and keyboard access work", async ({
  page,
}) => {
  await authenticateTestUser(page);
  await page.goto("./#library");
  await expect(page.getByRole("heading", { name: "My library" })).toBeVisible();
  await page
    .getByRole("button", { name: "Research history", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Research history" }),
  ).toBeVisible();
  await page.goBack();
  await expect(page.getByRole("heading", { name: "My library" })).toBeVisible();
  await page.getByRole("button", { name: "Switch to dark theme" }).click();
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  // A new navigation starts a keyboard traversal without reload-restored focus.
  const keyboardPage = await page.context().newPage();
  await authenticateTestUser(keyboardPage);
  await keyboardPage.goto("./#library");
  await expect(keyboardPage.getByRole("heading", { name: "My library" })).toBeVisible();
  await keyboardPage.keyboard.press("Tab");
  await expect(keyboardPage.getByRole("link", { name: "Skip to content" })).toBeFocused();
  await keyboardPage.keyboard.press("Enter");
  await expect(keyboardPage.locator("main")).toBeFocused();
  await keyboardPage.close();
});
test("unauthenticated static deployment shows sign-in without calling a missing API", async ({
  page,
}) => {
  const apiRequests = [];
  page.on("request", (r) => {
    if (new URL(r.url()).pathname.startsWith("/api/"))
      apiRequests.push(r.url());
  });
  await page.goto("./#chat");
  await expect(
    page.getByRole("heading", { name: "Welcome back" }),
  ).toBeVisible();
  await expect(page.getByRole("button", { name: "Sign in" })).toBeVisible();
  expect(apiRequests).toEqual([]);
});
test("desktop and mobile landing layouts have no overflow and pass accessibility checks", async ({
  page,
}) => {
  await authenticateTestUser(page);
  for (const width of [1440, 768, 390]) {
    await page.setViewportSize({ width, height: width === 1440 ? 1000 : 844 });
    await page.goto("./");
    await page.evaluate(() => document.fonts.ready);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    ).toBeTruthy();
    const audit = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
      .analyze();
    expect(audit.violations).toEqual([]);
    if (width === 1440)
      await page.screenshot({
        path: "../docs/screenshots/desktop.png",
        fullPage: true,
      });
    if (width === 390) {
      await page.screenshot({
        path: "../docs/screenshots/mobile.png",
        fullPage: true,
      });
      await page.getByRole("button", { name: "Open navigation" }).click();
      await page
        .getByRole("button", { name: "My library", exact: true })
        .click();
      await expect(
        page.getByRole("heading", { name: "My library" }),
      ).toBeVisible();
    }
  }
});
test("dark mode and search result cards pass accessibility checks", async ({
  page,
}) => {
  await authenticateTestUser(page);
  await page.goto("./");
  await search(page);
  await page.getByRole("button", { name: "Switch to dark theme" }).click();
  const audit = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
    .analyze();
  expect(audit.violations).toEqual([]);
});

test("paper title offers a search independent of a broken DOI landing page", async ({ page }) => {
  await authenticateTestUser(page);
  await page.goto("./");
  await search(page);
  const card = page.locator(".paper-card").first();
  const title = card.locator("h3 a");
  const href = new URL(await title.getAttribute("href"));
  expect(href.origin).toBe("https://scholar.google.com");
  expect(href.searchParams.get("q")).toBe('"Evidence-based retrieval study 1"');
  await expect(title).toHaveAttribute("target", "_blank");
  const webSearch = new URL(await card.getByRole("link", { name: "Search web" }).getAttribute("href"));
  expect(webSearch.origin).toBe("https://www.google.com");
  expect(webSearch.searchParams.get("q")).toBe(href.searchParams.get("q"));
  await expect(card.getByRole("link", { name: "Publisher / DOI" })).toHaveAttribute("href", "https://doi.org/10.1000/test1");
  await card.getByText("Paper details", { exact: true }).click();
  await expect(card.getByRole("link", { name: "10.1000/test1" })).toHaveAttribute("href", "https://doi.org/10.1000/test1");
});
