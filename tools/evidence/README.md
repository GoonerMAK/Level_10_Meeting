# Decision evidence

Regenerates the screenshots linked from [DECISIONS.md](../../DECISIONS.md) into `docs/evidence/`.

```bash
tools/evidence/run.sh
```

- Starts its own compose stack (`level10-evidence`, web on 3010, API on 8010) from a fresh seed, then removes it. Other stacks and their data are untouched.
- `capture_text.sh` runs the chosen tests against their own test database on the dev Postgres (`tools/db-up.sh` first) and reads the indexes from the evidence stack.
- `make_cards.cjs` sends the requests, drives the two-browser meeting on Operations, and writes every card to `out/` (raw requests and responses in `raw/`, both gitignored).
- With no arguments it then copies the images DECISIONS.md links into `docs/evidence/`. To add one: link `docs/evidence/<card>.png` from a row, then rerun. Card names are the first argument of each `apiCard`, `textCard` and `pictureCard` call.
- One part only: `tools/evidence/run.sh text|server|server-late|pages|meeting` (writes to `out/`, publishes nothing).
