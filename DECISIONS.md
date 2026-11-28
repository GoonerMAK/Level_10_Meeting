# Decision record

## 1. Data model

| Decision | Why | Cost | Refs |
|---|---|---|---|
| Meetings find their Issues and To-Dos by time window, not stored links | The seeded meetings have no links, so one rule covers seeded and new meetings | Later edits reach old summaries (see 5) | [#1](https://github.com/GoonerMAK/Level_10_Meeting/pull/1), [#11](https://github.com/GoonerMAK/Level_10_Meeting/issues/11), [summary page](docs/evidence/meeting-summary.png) |
| An Issue's source is a Measurable and week pair, both or neither, the week always a Monday | The database rejects half a source or a week that is not a Monday | — | [#1](https://github.com/GoonerMAK/Level_10_Meeting/pull/1), [#7](https://github.com/GoonerMAK/Level_10_Meeting/issues/7) |
| A To-Do keeps its source Issue's id and outlives it | Solving or deleting an Issue never loses its To-Dos | — | [#1](https://github.com/GoonerMAK/Level_10_Meeting/pull/1) |
| Nothing computed is stored | Team page, meeting summary and rules report share plain functions, so they can't disagree | Recomputed on every read | [#3](https://github.com/GoonerMAK/Level_10_Meeting/pull/3), [#12](https://github.com/GoonerMAK/Level_10_Meeting/issues/12) |
| Two clocks: "today" stays on `APP_NOW` while timestamps tick | Timers run and new rows sort, while the rules stay on the brief's date | — | [#3](https://github.com/GoonerMAK/Level_10_Meeting/pull/3) |
| The clock pauses while the server is stopped | Restarting at `APP_NOW` would send time backwards | — | [#29](https://github.com/GoonerMAK/Level_10_Meeting/pull/29), [#32](https://github.com/GoonerMAK/Level_10_Meeting/pull/32) |
| Audit trail: who, when and each field's before and after, in the change's transaction | A change and its record can't drift apart | One more write per change | [#47](https://github.com/GoonerMAK/Level_10_Meeting/pull/47), [audit trail](docs/evidence/audit-trail.png) |
| A deleted To-Do keeps its row with a deleted time | Lists, completion, summaries and the rules report skip it, while the audit trail still names it | One more filter on every To-Do query | [#60](https://github.com/GoonerMAK/Level_10_Meeting/issues/60) |

## 2. API design

| Decision | Why | Cost | Refs |
|---|---|---|---|
| Another team's data is 404, not 403 | A guessed id looks like a missing one | — | [#2](https://github.com/GoonerMAK/Level_10_Meeting/pull/2), [#13](https://github.com/GoonerMAK/Level_10_Meeting/issues/13), [404s](docs/evidence/not-found-not-forbidden.png) |
| Role checks live in the services, not the routes | REST and the live connection share them | — | [#2](https://github.com/GoonerMAK/Level_10_Meeting/pull/2), [#13](https://github.com/GoonerMAK/Level_10_Meeting/issues/13), [Observer 403](docs/evidence/observer-refused.png) |
| Actions are named endpoints (`/solve`, `/done`, `/undo`, `/next`, `/back`, `/end`) | Each action has its own rule and error, in the brief's words | More routes than one generic status update | [#6](https://github.com/GoonerMAK/Level_10_Meeting/pull/6), [#30](https://github.com/GoonerMAK/Level_10_Meeting/pull/30), [#9](https://github.com/GoonerMAK/Level_10_Meeting/issues/9) |
| 422 when the request is wrong, 409 when it clashes with current data | The caller knows whether to fix the request or reload, with a plain message either way | — | [#37](https://github.com/GoonerMAK/Level_10_Meeting/pull/37), [#19](https://github.com/GoonerMAK/Level_10_Meeting/issues/19), [422 and 409](docs/evidence/errors-422-409.png) |
| Every error a route returns is listed in its API docs | The test run fails on an unlisted one, so the docs can't drift | — | [#41](https://github.com/GoonerMAK/Level_10_Meeting/pull/41), [#20](https://github.com/GoonerMAK/Level_10_Meeting/issues/20), [API docs](docs/evidence/api-docs-solve-errors.png) |
| Signed cookie, no session table, and the web app forwards `/api` | No CORS, and the WebSocket gets the cookie for free | Sign-out can't revoke a copied cookie | [#27](https://github.com/GoonerMAK/Level_10_Meeting/pull/27), [#8](https://github.com/GoonerMAK/Level_10_Meeting/issues/8) |
| New Issue and Add To-Do take an `Idempotency-Key` | A double submit or a retry returns the first result | Keys kept in Postgres for one day | [#53](https://github.com/GoonerMAK/Level_10_Meeting/pull/53), [same key](docs/evidence/idempotency-key.png) |
| Write limit: 20 changes per 10 seconds per user, then 429 with `Retry-After` | One user or script can't flood the team | Counted in memory, per server process | [#53](https://github.com/GoonerMAK/Level_10_Meeting/pull/53), [429](docs/evidence/write-limit.png) |

## 3. Real-time, meeting state and recovery

| Decision | Why | Cost | Refs |
|---|---|---|---|
| One WebSocket per open team page: meeting changes push the full state, list changes push only "changed" | The page refetches lists, so there's one way to load data | Connections live in memory, so one server process | [#31](https://github.com/GoonerMAK/Level_10_Meeting/pull/31), [#10](https://github.com/GoonerMAK/Level_10_Meeting/issues/10), [two browsers](docs/evidence/two-browsers-in-sync.png) |
| Postgres owns the meeting | A reconnect, refresh or late join gets the full state; opening the Meeting page joins, and joining twice is harmless | — | [#30](https://github.com/GoonerMAK/Level_10_Meeting/pull/30), [#32](https://github.com/GoonerMAK/Level_10_Meeting/pull/32), [#42](https://github.com/GoonerMAK/Level_10_Meeting/pull/42), [refresh](docs/evidence/refresh-keeps-state.png) |
| No server ticks: the state carries the section's end time and the server's now | Each browser counts down from its gap to the server, so throttled tabs and wrong clocks agree | — | [#30](https://github.com/GoonerMAK/Level_10_Meeting/pull/30), [#52](https://github.com/GoonerMAK/Level_10_Meeting/pull/52) |
| Next names the section it leaves | A double click or an old tab can't skip a section | That old tab's Next gets a 409 | [#30](https://github.com/GoonerMAK/Level_10_Meeting/pull/30), [#9](https://github.com/GoonerMAK/Level_10_Meeting/issues/9), [old tab 409](docs/evidence/next-names-section.png) |
| A meeting nobody has open for 30 minutes ends itself; no takeover | A lost facilitator can't block the team, and the brief rules out handoff | — | [#36](https://github.com/GoonerMAK/Level_10_Meeting/pull/36), [#28](https://github.com/GoonerMAK/Level_10_Meeting/issues/28) |

## 4. One Issue per off-track score, even with simultaneous clicks

| Decision | Why | Cost | Refs |
|---|---|---|---|
| The database decides: a partial unique index allows one unsolved Issue per Measurable and week | There's no row to lock before the Issue exists | — | [#1](https://github.com/GoonerMAK/Level_10_Meeting/pull/1), [#7](https://github.com/GoonerMAK/Level_10_Meeting/issues/7), [indexes](docs/evidence/db-unique-indexes.png) |
| Insert, and on conflict return the existing one: 201 new, 200 existing | The slower click gets the same Issue, not an error | — | [#26](https://github.com/GoonerMAK/Level_10_Meeting/pull/26), [201 then 200](docs/evidence/make-issue-201-200.png) |
| Issue solved mid-click: retry up to 3 times | The click still ends with one unsolved Issue | 409 after the third try | [#26](https://github.com/GoonerMAK/Level_10_Meeting/pull/26) |
| The same pattern keeps one running meeting per team | One rule for both races | — | [#1](https://github.com/GoonerMAK/Level_10_Meeting/pull/1), [#30](https://github.com/GoonerMAK/Level_10_Meeting/pull/30), [index](docs/evidence/db-unique-indexes.png) |

Proof: 10 clicks from 4 users make one Issue ([#26](https://github.com/GoonerMAK/Level_10_Meeting/pull/26), [#13](https://github.com/GoonerMAK/Level_10_Meeting/issues/13)).

## 5. Keeping past summaries unchanged (described, not built)

| | What | Why | Refs |
|---|---|---|---|
| **Today** | The summary is worked out when read | Simplest, but editing a score or an Issue changes an old summary | [#33](https://github.com/GoonerMAK/Level_10_Meeting/pull/33), [#11](https://github.com/GoonerMAK/Level_10_Meeting/issues/11), [summary page](docs/evidence/meeting-summary.png) |
| **Plan** | At End, in the same transaction, save the summary in a JSONB `summary` column with a `summary_version` on the meeting row; a check keeps it empty until the meeting ends, and no extra flag (a saved copy is the flag). Seeded ended meetings get theirs when seeded | Ended meetings read a copy nobody edits, and "ended" and "saved" can't disagree. Cost: names and statuses stored twice, on purpose; the column is loaded only for the summary | — |
| **Rejected** | A separate summary table, summary tables per list, or replaying the audit trail | A separate table allows an ended meeting with no copy; per-list tables only pay off when querying across summaries; replaying is complex, and the seeded data has no history | — |

## Supporting 1,000 companies

| Change | Why | Refs |
|---|---|---|
| Limit Admins to their company, with tests across two companies | Today an Admin can open every team in every company, though the To-Do owner list already checks it | [#35](https://github.com/GoonerMAK/Level_10_Meeting/pull/35), [#21](https://github.com/GoonerMAK/Level_10_Meeting/issues/21) |
| Move live connections and presence to Postgres LISTEN/NOTIFY or Redis, and the write limit to Redis or a proxy | Both are held in one process's memory today | [#31](https://github.com/GoonerMAK/Level_10_Meeting/pull/31), [#53](https://github.com/GoonerMAK/Level_10_Meeting/pull/53) |
| Save summaries as fixed copies (see 5) | Old meetings stay cheap to read | — |
