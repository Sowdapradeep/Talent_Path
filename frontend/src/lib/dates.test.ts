import { describe, expect, it } from "vitest";
import { formatCalendarDay, formatDate, formatDateTime, formatDayMonth } from "@/lib/dates";
import { utcDate } from "@/lib/utils";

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

describe("utcDate reads every server date in a form Safari accepts", () => {
  it("turns a plain day into midnight UTC (Safari rejects '2026-12-21Z')", () => {
    expect(utcDate("2026-12-21").toISOString()).toBe("2026-12-21T00:00:00.000Z");
    expect(formatDayMonth("2026-12-21")).toBe("21 Dec");
  });
  it("accepts a space between date and time, microseconds and an explicit zone", () => {
    expect(utcDate("2026-12-18 13:40:00").toISOString()).toBe("2026-12-18T13:40:00.000Z");
    expect(utcDate("2026-12-22T16:02:36.215027").getTime()).not.toBeNaN();
    expect(utcDate("2026-12-18T19:10:00+05:30").toISOString()).toBe("2026-12-18T13:40:00.000Z");
  });
});
