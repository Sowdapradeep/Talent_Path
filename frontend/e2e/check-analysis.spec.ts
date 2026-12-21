import { test, expect } from "@playwright/test";

test("topic-check analysis renders Markdown safely", async ({ page }) => {
    await page.goto("/login");
    await page.getByTestId("demo-student").click();
    await expect(page.getByText("Welcome,")).toBeVisible();
    await page.route("**/api/checks/987654", route => route.fulfill({
        json: {
            id: 987654, status: "finished", title: "Test topic", item_id: 1, pass_mark: 0.7,
            questions: [], answered: [], doubts: [], given: {},
            result: {
                title: "Test topic", score: 1, passed: true, counted: true, pass_mark: 0.7,
                help_used: 0, unaided_correct: 1, strengths: [], weaknesses: [],
                analysis: "**Strengths**: solid work\n\n<b>literal</b>",
                by_concept: [], review: [], doubts: [], reteach: [],

            }
        }
    }))
    await page.goto("/check/987654");
    const analysis = page.getByTestId("check-analysis");
    await expect(analysis.locator("strong")).toHaveText("Strengths");
    await expect(analysis).toContainText("<b>literal</b>");
    await expect(analysis.locator("b")).toHaveCount(0);

})