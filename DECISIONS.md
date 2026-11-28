# Decision record

Brief 2.8, one section per point. Only the calls the brief left open; each links the PR, and the issue where one exists, with the full reasoning.

## 1. Data model

- **Meetings find their Issues and To-Dos by time window**, whatever the team solved or created between start and end, not stored links; the seeded meetings have none, so one rule covers both. Cost: later edits reach old summaries (see 5) ([#1](https://github.com/GoonerMAK/Level_10_Meeting/pull/1), [#11](https://github.com/GoonerMAK/Level_10_Meeting/issues/11)).
- **An Issue's source is a Measurable and week pair**, both or neither, the week always a Monday; a To-Do keeps its source Issue's id and outlives it ([#1](https://github.com/GoonerMAK/Level_10_Meeting/pull/1), [#7](https://github.com/GoonerMAK/Level_10_Meeting/issues/7)).
- **Nothing computed is stored:** statuses, progress and rates come from shared plain functions, so the Team page, meeting summary and rules report can't disagree ([#3](https://github.com/GoonerMAK/Level_10_Meeting/pull/3), [#12](https://github.com/GoonerMAK/Level_10_Meeting/issues/12)).
- **Two clocks:** "today" stays on `APP_NOW` while timestamps tick, so timers run and rows sort; the clock pauses while the server is stopped rather than jumping back to `APP_NOW` ([#3](https://github.com/GoonerMAK/Level_10_Meeting/pull/3), [#29](https://github.com/GoonerMAK/Level_10_Meeting/pull/29), [#32](https://github.com/GoonerMAK/Level_10_Meeting/pull/32)).
- **Audit trail:** every change saves who, when and each field's before and after, in the same transaction as the change. Cost: one more write per change ([#47](https://github.com/GoonerMAK/Level_10_Meeting/pull/47)).

## 2. API design

- **Another team's data is 404, not 403**, so a guessed id looks like a missing one ([#2](https://github.com/GoonerMAK/Level_10_Meeting/pull/2), [#13](https://github.com/GoonerMAK/Level_10_Meeting/issues/13)).
- **Role checks live in the services**, not the routes, so REST and the live connection share them ([#2](https://github.com/GoonerMAK/Level_10_Meeting/pull/2), [#13](https://github.com/GoonerMAK/Level_10_Meeting/issues/13)).
- **Actions are named endpoints** in the brief's words (`/solve`, `/done`, `/undo`, `/next`, `/end`), not a generic status update, so each has its own rule and error ([#6](https://github.com/GoonerMAK/Level_10_Meeting/pull/6), [#30](https://github.com/GoonerMAK/Level_10_Meeting/pull/30), [#9](https://github.com/GoonerMAK/Level_10_Meeting/issues/9)).
- **422 when the request is wrong, 409 when it clashes with current data**, such as solving a solved Issue, each with a plain message ([#37](https://github.com/GoonerMAK/Level_10_Meeting/pull/37), [#19](https://github.com/GoonerMAK/Level_10_Meeting/issues/19)).
- **Every error a route returns is listed in its API docs**; the test run fails on an unlisted one ([#41](https://github.com/GoonerMAK/Level_10_Meeting/pull/41), [#20](https://github.com/GoonerMAK/Level_10_Meeting/issues/20)).
- **Signed cookie, no session table, and the web app forwards `/api`**, so no CORS and the WebSocket gets the cookie for free. Cost: sign-out can't revoke a copied cookie ([#27](https://github.com/GoonerMAK/Level_10_Meeting/pull/27), [#8](https://github.com/GoonerMAK/Level_10_Meeting/issues/8)).
- **New Issue and Add To-Do take an `Idempotency-Key`**, so a double submit or a retry returns the first result; keys are kept in Postgres for one day ([#53](https://github.com/GoonerMAK/Level_10_Meeting/pull/53)).
- **Write limit:** 20 changes per 10 seconds per user, then 429 with `Retry-After`. Cost: counted in memory, per server process ([#53](https://github.com/GoonerMAK/Level_10_Meeting/pull/53)).

## 3. Real-time, meeting state and recovery

- **One WebSocket per open team page:** meeting changes push the full state, list changes push only "changed" and the page refetches, so there's one way to load data. Cost: connections live in memory, so one server process ([#31](https://github.com/GoonerMAK/Level_10_Meeting/pull/31), [#10](https://github.com/GoonerMAK/Level_10_Meeting/issues/10)).
- **Postgres owns the meeting:** a reconnect, refresh or late join gets the full state; opening the Meeting page joins, and joining twice is harmless ([#30](https://github.com/GoonerMAK/Level_10_Meeting/pull/30), [#32](https://github.com/GoonerMAK/Level_10_Meeting/pull/32), [#42](https://github.com/GoonerMAK/Level_10_Meeting/pull/42)).
- **No server ticks:** the state carries the section's end time and the server's now, and each browser counts down from its gap to the server, so throttled tabs and wrong clocks agree ([#30](https://github.com/GoonerMAK/Level_10_Meeting/pull/30), [#52](https://github.com/GoonerMAK/Level_10_Meeting/pull/52)).
- **Next names the section it leaves**, so a double click or an old tab can't skip one ([#30](https://github.com/GoonerMAK/Level_10_Meeting/pull/30), [#9](https://github.com/GoonerMAK/Level_10_Meeting/issues/9)).
- **A meeting nobody has open for 30 minutes ends itself**, so a lost facilitator can't block the team; no takeover, as the brief rules out handoff ([#36](https://github.com/GoonerMAK/Level_10_Meeting/pull/36), [#28](https://github.com/GoonerMAK/Level_10_Meeting/issues/28)).

## 4. Make it an Issue without duplicates

- **The database decides, not a lock:** a partial unique index allows one unsolved Issue per Measurable and week, since there's no row to lock before the Issue exists ([#1](https://github.com/GoonerMAK/Level_10_Meeting/pull/1), [#7](https://github.com/GoonerMAK/Level_10_Meeting/issues/7)).
- **Insert, and on conflict return the existing one:** 201 for a new Issue, 200 for the existing one, and no error for the slower click ([#26](https://github.com/GoonerMAK/Level_10_Meeting/pull/26)).
- **Solved mid-click:** retries up to 3 times, then 409 ([#26](https://github.com/GoonerMAK/Level_10_Meeting/pull/26)).
- **Same pattern keeps one running meeting per team** ([#1](https://github.com/GoonerMAK/Level_10_Meeting/pull/1), [#30](https://github.com/GoonerMAK/Level_10_Meeting/pull/30)). Proof: 10 clicks from 4 users make one Issue ([#26](https://github.com/GoonerMAK/Level_10_Meeting/pull/26), [#13](https://github.com/GoonerMAK/Level_10_Meeting/issues/13)).

## 5. Keeping past summaries unchanged (described, not built)

- **Today** the summary is worked out when read, so editing a score or an Issue changes an old summary ([#33](https://github.com/GoonerMAK/Level_10_Meeting/pull/33), [#11](https://github.com/GoonerMAK/Level_10_Meeting/issues/11)).
- **Plan:** at End, in the same transaction, save the finished summary as one fixed copy on the meeting, with a version number; ended meetings read the copy, and seeded meetings get theirs when seeded.
- **Cost:** names and statuses stored twice, on purpose. Rejected: summary tables (more to keep in step) and replaying the audit trail (complex, and the seeded data has no history).

## Supporting 1,000 companies

- **Admins limited to their company:** today an Admin can open every team in every company, though the To-Do owner list already checks it; add tests across two companies ([#35](https://github.com/GoonerMAK/Level_10_Meeting/pull/35), [#21](https://github.com/GoonerMAK/Level_10_Meeting/issues/21)).
- **Shared state across server processes:** move live connections and presence to Postgres LISTEN/NOTIFY or Redis, and the write limit to Redis or a proxy ([#31](https://github.com/GoonerMAK/Level_10_Meeting/pull/31), [#53](https://github.com/GoonerMAK/Level_10_Meeting/pull/53)).
- **Old meetings stay cheap** once summaries are saved copies (see 5).
