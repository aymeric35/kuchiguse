import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

async function expectNoA11yViolations(page: Page, contextLabel: string) {
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  expect(
    results.violations,
    `WCAG 2.1 AA violations on ${contextLabel}: ${JSON.stringify(results.violations, null, 2)}`
  ).toEqual([]);
}

test.describe("Kuchiguse E2E + WCAG 2.1 AA Accessibility", () => {
  test("complete Oral 4-step loop in Demo Mode with strict blind Take 2 and comparison", async ({
    page,
  }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { name: /Step 1/i })).toBeVisible();
    await expectNoA11yViolations(page, "Step 1 initial");

    // Step 1: Generate Drill and test Space keyboard shortcut
    await page.getByRole("button", { name: /Generate Drill/i }).click();
    await expect(page.getByText("1 / 6")).toBeVisible();
    await page.keyboard.press("Space");
    await expect(page.getByText(/Answer revealed/i)).toBeVisible();
    await expectNoA11yViolations(page, "Step 1 Drill revealed");

    // Kanji reading hover lookup + Furigana toggle + WCAG 2.1 AA check
    const firstKanji = page.getByTestId("kanji-token").first();
    await expect(firstKanji).toBeVisible();
    await firstKanji.hover();
    await expect(page.getByTestId("kanji-tooltip")).toBeVisible();
    await expect(page.getByTestId("kanji-tooltip")).toContainText("あめ");
    await expectNoA11yViolations(page, "Step 1 Drill kanji hover tooltip");

    await page.getByTestId("furigana-toggle-btn").click();
    await expect(page.locator("ruby rt").first()).toBeVisible();
    await expectNoA11yViolations(page, "Step 1 Drill with Furigana enabled");
    await page.getByTestId("furigana-toggle-btn").click();

    // Jump to Step 2 Oral
    await page.getByRole("button", { name: /End drill/i }).click();
    await expect(page.getByRole("heading", { name: /Take 1/i })).toBeVisible();
    await page.getByRole("button", { name: /Simulate Demo Recording/i }).click();
    await expect(page.getByLabel(/Take 1 Transcript/i)).not.toHaveValue("");
    await page.getByLabel(/My Self-Audit/i).fill("Hesitated between そう and らしい.");
    await expectNoA11yViolations(page, "Step 2 Oral ready");

    // Analyze with AI -> Step 3
    await page.getByRole("button", { name: /Analyze with AI/i }).click();
    await expect(page.getByTestId("feedback-consult-view")).toBeVisible();
    await expectNoA11yViolations(page, "Step 3 Oral feedback");

    // Launch Blind Take 2: correction must be completely hidden from DOM
    await page.getByTestId("start-blind-recall-btn").click();
    await expect(page.getByTestId("blind-recall-view")).toBeVisible();
    await expect(page.getByTestId("native-version-text")).toHaveCount(0);
    await expectNoA11yViolations(page, "Step 3 Blind Take 2");

    await page.getByRole("button", { name: /Simulate Demo Recording/i }).click();
    await expect(page.getByLabel(/Take 2 Transcript/i)).not.toHaveValue("");

    // Open side-by-side comparison
    await page.getByTestId("open-comparison-btn").click();
    await expect(page.getByTestId("comparison-view")).toBeVisible();
    await expectNoA11yViolations(page, "Step 3 Comparison");

    // Step 4: Save to Obsidian (Demo Vault) & preview Markdown
    await page.getByRole("button", { name: /Continue to Step 4/i }).click();
    await expect(page.getByRole("heading", { name: /Step 4/i })).toBeVisible();
    await page.getByTestId("save-obsidian-btn").click();
    await expect(page.getByTestId("export-success-panel")).toBeVisible();
    await expectNoA11yViolations(page, "Step 4 Export success");
  });

  test("complete Written Mode flow (Business Email + Register + Blind Rewrite 2)", async ({
    page,
  }) => {
    await page.goto("/");

    // Switch to Written Mode and go to Step 2
    await page.getByRole("radio", { name: /Written Mode/i }).click();
    await page.getByRole("button", { name: /Skip to Draft 1/i }).click();
    await expect(page.getByRole("heading", { name: /Written Draft 1/i })).toBeVisible();

    await page.getByRole("radio", { name: /Short Pro Email/i }).click();
    await page.getByRole("button", { name: /Load sample Japanese draft/i }).click();
    await expectNoA11yViolations(page, "Step 2 Written");

    await page.getByRole("button", { name: /Analyze with AI/i }).click();
    await expect(page.getByText(/Register & Style Analysis/i)).toBeVisible();

    await page.getByTestId("start-blind-recall-btn").click();
    await expect(page.getByTestId("native-version-text")).toHaveCount(0);
    await page
      .getByLabel(/Rewrite 2/i)
      .fill("本日の打ち合わせの件ですが、早めに開始できればと思います。");
    await page.getByTestId("open-comparison-btn").click();
    await expect(page.getByTestId("comparison-view")).toBeVisible();

    await page.getByRole("button", { name: /Continue to Step 4/i }).click();
    await page.getByTestId("save-obsidian-btn").click();
    await expect(page.getByTestId("export-success-panel")).toBeVisible();
  });

  test("Dashboard, EN/FR switcher, and Cluster Manager pass WCAG 2.1 AA", async ({ page }) => {
    await page.goto("/");

    // Switch language EN -> FR -> EN
    await page.getByRole("button", { name: "FR", exact: true }).click();
    await expect(page.getByRole("heading", { name: /Étape 1/i })).toBeVisible();
    await page.getByRole("button", { name: "EN", exact: true }).click();
    await expect(page.getByRole("heading", { name: /Step 1/i })).toBeVisible();

    // Dashboard view + interactive 24h mission checkbox
    await page.getByRole("button", { name: "Dashboard" }).click();
    await expect(page.getByRole("heading", { name: /Progress Dashboard/i })).toBeVisible();
    const checkboxes = page.getByRole("checkbox");
    await expect(checkboxes.first()).toBeVisible();
    await checkboxes.first().click();
    await expectNoA11yViolations(page, "Dashboard view");

    // Cluster Manager view + open form
    await page.getByRole("button", { name: "Clusters" }).click();
    await expect(page.getByRole("heading", { name: /Grammar Cluster Manager/i })).toBeVisible();
    await page.getByTestId("new-cluster-btn").click();
    await expect(page.getByTestId("cluster-form")).toBeVisible();
    await expectNoA11yViolations(page, "Cluster Manager form");

    // Settings & Local Whisper Model Manager + Updates view
    await page.getByRole("button", { name: "Settings" }).click();
    await expect(page.getByRole("heading", { name: /Settings & Local Model Setup/i })).toBeVisible();
    await page.getByTestId("save-settings-btn").click();
    await expect(page.getByTestId("settings-saved-badge")).toBeVisible();
    await page.getByTestId("check-updates-btn").click();
    await expect(page.getByTestId("updates-up-to-date-badge")).toBeVisible();
    await expectNoA11yViolations(page, "Settings view");
  });
});
