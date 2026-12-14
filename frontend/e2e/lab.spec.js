import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test.skip(!process.env.E2E_LAB, "Requires isolated API/worker on port 5011 and the corresponding build.");

test("real corpus import, freeze, index, retrieval, measured run and private download", async ({ page }) => {
  if (process.env.E2E_LAB_RESEARCH || process.env.E2E_LAB_LIVE_INFERENCE) test.setTimeout(240000);
  const errors = [];
  page.on("pageerror", (err) => errors.push(err.message));
  await page.goto("./#lab");
  await page.getByRole("button", { name: /Create an account/ }).click();
  await page.getByLabel("Email").fill(`lab-${Date.now()}@example.test`);
  await page.getByLabel("Password").fill("local-test-password-12345");
  await page.getByRole("button", { name: "Create account", exact: true }).click();
  await page.getByRole("button", { name: "Research Lab", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Corpus Studio" })).toBeVisible();
  await expect(page.getByText("No measured results yet.", { exact: false })).toBeVisible();
  await page.getByLabel("New corpus name").fill("Browser synthetic fixture");
  await page.getByRole("button", { name: "Create corpus", exact: true }).click();
  await page.getByLabel("Record file").setInputFiles("../research/fixtures/records.jsonl");
  await page.getByLabel("Source URL or attribution").fill("authored-synthetic-fixture");
  await page.getByLabel("Source revision or checksum").fill("1");
  await page.getByLabel("Source license", { exact: true }).selectOption("synthetic");
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Queue import", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Job: succeeded" })).toBeVisible({ timeout: 15000 });
  await expect(page.getByText(/3 accepted · 0 excluded/)).toBeVisible();
  await page.getByRole("button", { name: "Freeze version", exact: true }).click();
  await expect(page.getByRole("button", { name: "Build lexical index", exact: true })).toBeEnabled();
  await page.getByRole("button", { name: "Build lexical index", exact: true }).click();
  await expect(page.getByText("State: frozen · Index: ready")).toBeVisible({ timeout: 15000 });
  await page.getByLabel("Search frozen corpus").fill("BM25 scientific evidence retrieval");
  await page.getByRole("button", { name: "Retrieve evidence", exact: true }).click();
  await expect(page.getByRole("heading", { name: "1. Lexical evidence retrieval" })).toBeVisible();
  await page.getByLabel("Retrieval policy", { exact: true }).selectOption("adaptive");
  await page.getByRole("button", { name: "Retrieve evidence", exact: true }).click();
  await expect(page.getByText(/Adaptive selected bm25/)).toBeVisible();
  await expect(page.getByRole("heading", { name: "1. Lexical evidence retrieval" })).toBeVisible();
  if (process.env.E2E_LAB_LIVE_INFERENCE) {
    await expect.poll(async () => {
      const response = page.waitForResponse((result) =>
        result.url().endsWith("/retrieve/experimental") && result.request().method() === "POST");
      await page.getByRole("button", { name: "Try experimental retrieval" }).click();
      return (await (await response).json()).mode;
    }, { timeout: 60_000 }).toBe("experimental_dense");
    await expect(page.getByText(/Experimental model minilm-gpu step2/)).toBeVisible();
    await expect(page.locator(".lab-hit").first()).toContainText("Unverified evidence");
  }
  await page.getByRole("button", { name: "Extract an answer", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Extractive answer", exact: true })).toBeVisible();
  await page.getByLabel("Research question or hypothesis").fill("Validate browser plumbing; synthetic data only.");
  await page.getByLabel("Labeled queries", { exact: true }).setInputFiles("../research/fixtures/queries.json");
  await page.getByLabel("Data category").selectOption("fixture");
  await page.getByRole("button", { name: "Queue baseline evaluation" }).click();
  await expect(page.getByRole("table", { name: "Measured retrieval metrics" })).toBeVisible({ timeout: 15000 });
  await expect(page.getByRole("heading", { name: "legacy_bm25 · fixture · dev" })).toBeVisible();
  const downloaded = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download run JSON" }).click();
  expect((await downloaded).suggestedFilename()).toMatch(/^run-.+\.json$/);
  if (process.env.E2E_LAB_RESEARCH) {
    await page.getByRole("checkbox", { name: /Compare dense/ }).check();
    await page.getByRole("button", { name: "Queue baseline evaluation", exact: true }).click();
    await expect(page.getByRole("table", { name: "Actual model comparison", exact: true })).toBeVisible({ timeout: 180000 });
    await expect(page.getByText("rrf_rerank", { exact: true })).toBeVisible();
  }
  await page.reload();
  await expect(page.getByRole("table", { name: "Measured retrieval metrics" })).toBeVisible();
  for (const width of [1440, 768, 390]) {
    await page.setViewportSize({ width, height: 1000 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
    const audit = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
    expect(audit.violations).toEqual([]);
  }
  expect(errors).toEqual([]);
});

test("extracts, searches and reopens captions from a real uploaded PDF", async ({ page }) => {
  await page.goto("./#documents");
  await page.getByRole("button", { name: /Create an account/ }).click();
  await page.getByLabel("Email").fill(`figures-${Date.now()}@example.test`);
  await page.getByLabel("Password").fill("local-test-password-12345");
  await page.getByRole("button", { name: "Create account", exact: true }).click();
  await expect(page.getByRole("button", { name: "Upload PDF", exact: true })).toBeEnabled();
  await page.locator("input[type=file]").setInputFiles("../.codex-test/workflow-fixture.pdf");
  await expect(page.getByRole("heading", { name: "workflow-fixture.pdf", exact: true })).toBeVisible({ timeout: 30_000 });

  await page.getByRole("button", { name: "Research Lab", exact: true }).click();
  await page.getByLabel("Uploaded PDF for figures").selectOption({ label: "workflow-fixture.pdf" });
  await page.getByRole("button", { name: "Extract figure regions" }).click();
  const search = page.getByRole("searchbox", { name: "Search figure captions" });
  await expect(page.getByRole("img", { name: /Blue validation region/ })).toBeVisible();
  await expect(page.getByRole("img", { name: /Green training region/ })).toBeVisible();
  await search.fill("VALIDATION blue");
  await expect(page.getByRole("img", { name: /Blue validation region/ })).toBeVisible();
  await expect(page.getByRole("img", { name: /Green training region/ })).toHaveCount(0);
  await search.fill("missing caption");
  await expect(page.getByText("No captions match.")).toBeVisible();
  await search.clear();
  await expect(page.getByRole("img", { name: /Green training region/ })).toBeVisible();

  await page.reload();
  await page.getByLabel("Uploaded PDF for figures").selectOption({ label: "workflow-fixture.pdf" });
  await expect(page.getByRole("img", { name: /Blue validation region/ })).toBeVisible();
  await expect(page.getByRole("img", { name: /Green training region/ })).toBeVisible();
});
