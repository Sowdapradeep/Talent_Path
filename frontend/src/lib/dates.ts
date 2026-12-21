/**
 * Indian date and time style everywhere: India Standard Time, day before month,
 * 12-hour clock with am/pm, e.g. "18 Dec 2026, 7:10 pm".
 */
import { utcDate } from "@/lib/utils";

const TZ = "Asia/Kolkata";
const dateTime = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", year: "numeric",
  hour: "numeric", minute: "2-digit", hour12: true, timeZone: TZ });
const date = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", year: "numeric", timeZone: TZ });
const dayMonth = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", timeZone: TZ });

type When = string | Date;
const asDate = (v: When) => (v instanceof Date ? v : utcDate(v));

/** "18 Dec 2026, 7:10 pm" (India time). Server times without a zone are read as UTC. */
export const formatDateTime = (v: When) => dateTime.format(asDate(v)).replace(/\b(am|pm)\b/i, (m) => m.toLowerCase());
/** "18 Dec 2026" (India time). */
export const formatDate = (v: When) => date.format(asDate(v));
/** "18 Dec" (India time). */
export const formatDayMonth = (v: When) => dayMonth.format(asDate(v));
/** A calendar date with no time ("2026-05-10") shown as "10 May 2026", never shifted by time zone. */
export const formatCalendarDay = (day: string) =>
  new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" })
    .format(new Date(`${day.slice(0, 10)}T00:00:00Z`));
