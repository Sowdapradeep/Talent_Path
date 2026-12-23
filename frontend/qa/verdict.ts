import type { Reporter, TestCase, TestResult } from "@playwright/test/reporter";

/** Defer failure until every serial group has had a chance to save its evidence. */
export default class ChecklistVerdict implements Reporter {
  private seen = new Set<string>();
  private issues: string[] = [];

  onTestEnd(test: TestCase, result: TestResult) {
    if (result.status !== "passed") return;
    const records = result.annotations.filter(a => a.type === "qa-results");
    if (!records.length) this.issues.push(`Missing results for ${test.title}`);
    for (const record of records) {
      const rows = JSON.parse(record.description ?? "[]");
      if (!rows.length) this.issues.push(`Empty results for ${test.title}`);
      for (const { id, status } of rows) {
        if (this.seen.has(id)) this.issues.push(`Duplicate case ID ${id}`);
        this.seen.add(id);
        if (status !== "Pass" && status !== "N/A") this.issues.push(`${id} reported ${status}`);
      }
    }
  }

  onEnd() {
    if (this.issues.length) {
      console.error("QA checklist failed", ...this.issues);
      return { status: "failed" as const };
    }
  }
}
