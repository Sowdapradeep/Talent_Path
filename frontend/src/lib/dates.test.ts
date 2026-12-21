import { describe, expect, it } from "vitest";
import { formatCalendarDay, formatDate, formatDateTime, formatDayMonth } from "@/lib/dates";

// 13:40 UTC is 7:10 pm in India (UTC+5:30), whatever time zone runs the test.
const AT = "2026-12-18T13:40:00Z";

describe("Indian date style", () => {
  it("shows date and time in India time, day before month, lower-case am/pm", () => {
    expect(formatDateTime(AT)).toBe("18 Dec 2026, 7:10 pm");
  });
  it("reads server times without a zone as UTC", () => {
    expect(formatDateTime("2026-12-18T13:40:00")).toBe("18 Dec 2026, 7:10 pm");
  });
  it("moves to the next day when India has already passed midnight", () => {
    expect(formatDate("2026-12-18T19:00:00Z")).toBe("19 Dec 2026");
    expect(formatDayMonth("2026-12-18T19:00:00Z")).toBe("19 Dec");
  });
  it("never shifts a calendar day with no time", () => {
    expect(formatCalendarDay("2026-05-10")).toBe("10 May 2026");
  });
});
