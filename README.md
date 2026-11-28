# Level_10_Meeting

![Level 10 Meeting: the weekly team meeting, live in every browser](docs/banner.svg)

- **Walkthrough video (4 min):** https://youtu.be/tSrO8ymgYy8

## Run it

```bash
docker compose up --build
```

- App: http://localhost:3000, then pick a seeded user.
- API docs: http://localhost:8000/docs
- Live connection messages: [docs/live-connection.md](docs/live-connection.md)
- No setup needed: every setting has a default. A `.env` (see `.env.example`) overrides any of them; `WEB_PORT` and `API_PORT` change the ports.
- Start order:
  1. Postgres
  2. `migrate`: migrations and seed, then exits
  3. API
  4. Web app
- Rerunning keeps your changes (the seed only adds missing rows); `docker compose down -v` resets to the seed.
- The session secret default is for local demos only.
- `tools/compose-check.sh` starts a separate copy of the stack, checks a sign-in end to end, then removes it; CI runs it on every PR.

## Tests

```bash
tools/test.sh
```

- Runs server tests (pytest), then web unit tests (Vitest), then the two-browser test (Playwright).
- The two-browser test uses its own `<db>_e2e` database and ports 8001 and 3001; dev data is untouched.
- CI ([ci.yml](.github/workflows/ci.yml)) runs it on every PR, plus lint, type check, build, rules report and compose check.

**Fixture and clock strategy**
- **Fixtures:** a fresh seeded database per checkout; each test undoes its changes, and the run fails if a seeded row changed ([conftest.py](server/tests/conftest.py#L129)).
- **Clock:** fixed at `APP_NOW` and moved forward by hand; nothing waits for real time ([conftest.py](server/tests/conftest.py#L174)).

**Two-browser test** (Blake facilitates, Ellis is an Observer)

Blake starts → Ellis joins → IDS → new Issue → Conclude → Blake rates 8 → End → summary

- Ellis's browser follows each step within 2 seconds and never shows Next, End or the rating buttons.

**Failure artifact**
- With the next-section broadcast removed, Blake moved to IDS and Ellis stayed on Scorecard ([facilitator](web/e2e/failure/facilitator.png), [second browser](web/e2e/failure/follower.png)).
- Full trace: `web/e2e/failure/trace.zip`, opened at [trace.playwright.dev](https://trace.playwright.dev).

**Tracing problems**
- Every response carries an `X-Request-ID`; `docker compose logs server` shows it on each refused, failed or slow request.
- Successful requests log nothing; `SLOW_REQUEST_MS` (default 500) sets what counts as slow, and `LOG_LEVEL=WARNING` hides refusals.
- Audit trail: every change is saved with who, when and each field's before and after, at `GET /api/teams/{team_id}/activity`.

## Rules report

```bash
tools/report.sh > rules_report.json
APP_NOW=2026-11-18T15:00:00Z tools/report.sh
```

- Prints every value from brief 2.6 as JSON, in the format in `assessment/README.md`; logs go to stderr.
- Builds and drops its own `<db>_report` database, so it needs Postgres and a role that can create databases.

## Assumptions

- **Rules report:** every seeded Rock is included, not only the current quarter's. Another `APP_NOW` moves only the clock; the data stays as seeded.
- **Done To-Dos:** ones done before the last closed week started are hidden from the list ([todos/service.py#L33-L37](server/app/modules/todos/service.py#L33-L37)).
- **"During the meeting"** is a time window: what the team solved or created between start and end, both ends included.
- **Admins work on every team, member or not:** change data, own Issues and To-Dos, start, facilitate and rate.
- **Time:** timestamps tick from `APP_NOW` while "today" stays on `APP_NOW`, so timers run and new rows sort.

## Known limitations

- **One server process:** live connections and who's online are held in memory.
- **Sign-out** clears only the browser's cookie; a copied cookie works until it expires (7 days at most).
- **Past summaries** are worked out when read, so later edits change them ([fix described](DECISIONS.md#5-keeping-past-summaries-unchanged-described-not-built)).
- **Admins can open every team in every company**; fine for the one seeded company.
- **Not built (bonus):** lost-update protection (last save wins), and Make it an Issue from a Rock or an overdue To-Do.

## AI tools

- **Harness:** Claude Code in local and cloud sessions, with my [mak-kit](https://github.com/GoonerMAK/mak-kit) plugin and the [caveman](https://github.com/JuliusBrussee/caveman) plugin ([settings.json](.claude/settings.json)).
- **Where:** GitHub issue planning, competitive stack analysis, reading the brief and library docs, then code, tests, browser checks and PR descriptions. I made the calls in [DECISIONS.md](DECISIONS.md) and reviewed every diff before it was committed.
