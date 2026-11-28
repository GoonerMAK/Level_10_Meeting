import { describe, expect, it } from "vitest";

import { isDoneOnTimeInClosedWeek } from "./todo-weeks";

const LAST_CLOSED_WEEK = "2026-11-02";
const CHICAGO = "America/Chicago";

describe("isDoneOnTimeInClosedWeek", () => {
  it("is true for a To-Do done within its due week once that week has closed", () => {
    expect(isDoneOnTimeInClosedWeek({ due_date: "2026-11-05", done_at: "2026-11-03T17:00:00Z" }, LAST_CLOSED_WEEK, CHICAGO)).toBe(true);
  });

  it("is false once it was done after its due week", () => {
    expect(isDoneOnTimeInClosedWeek({ due_date: "2026-11-05", done_at: "2026-11-11T16:33:00Z" }, LAST_CLOSED_WEEK, CHICAGO)).toBe(false);
  });

  it("is false for a To-Do that is not done", () => {
    expect(isDoneOnTimeInClosedWeek({ due_date: "2026-11-05", done_at: null }, LAST_CLOSED_WEEK, CHICAGO)).toBe(false);
  });

  it("is false while its due week is still the current week", () => {
    expect(isDoneOnTimeInClosedWeek({ due_date: "2026-11-12", done_at: "2026-11-10T15:00:00Z" }, LAST_CLOSED_WEEK, CHICAGO)).toBe(false);
  });

  it("reads the done time in company time at the week boundary", () => {
    const sundayEveningInChicago = "2026-11-09T03:00:00Z";
    expect(isDoneOnTimeInClosedWeek({ due_date: "2026-11-02", done_at: sundayEveningInChicago }, LAST_CLOSED_WEEK, CHICAGO)).toBe(true);
    expect(isDoneOnTimeInClosedWeek({ due_date: "2026-11-02", done_at: sundayEveningInChicago }, LAST_CLOSED_WEEK, "UTC")).toBe(false);
  });

  it("covers older closed weeks too", () => {
    expect(isDoneOnTimeInClosedWeek({ due_date: "2026-10-21", done_at: "2026-10-20T15:00:00Z" }, LAST_CLOSED_WEEK, CHICAGO)).toBe(true);
  });
});
