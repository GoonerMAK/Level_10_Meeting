import type { Todo } from "./api/client";

const DAY_MS = 86_400_000;

const toDay = (isoDate: string): number => Date.parse(`${isoDate}T00:00:00Z`) / DAY_MS;

const weekStartDay = (isoDate: string): number => {
  const day = toDay(isoDate);
  const daysSinceMonday = (new Date(day * DAY_MS).getUTCDay() + 6) % 7;
  return day - daysSinceMonday;
};

const localDay = (iso: string, timeZone: string): number =>
  toDay(new Intl.DateTimeFormat("en-CA", { timeZone, year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date(iso)));

export function isDoneOnTimeInClosedWeek(
  todo: Pick<Todo, "due_date" | "done_at">,
  completionWeek: string,
  timeZone: string,
): boolean {
  if (todo.done_at === null) {
    return false;
  }
  const dueWeekStart = weekStartDay(todo.due_date);
  const currentWeekStart = toDay(completionWeek) + 7;
  return dueWeekStart < currentWeekStart && localDay(todo.done_at, timeZone) <= dueWeekStart + 6;
}
