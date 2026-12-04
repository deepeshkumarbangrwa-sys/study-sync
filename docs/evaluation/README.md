# PadhSang evaluation records

These records accompany the December 2026 evaluation of PadhSang. Each database trial used a fresh extension request and synthetic application accounts. The service and browser checks also used fixtures.

From this directory, run `python3 scripts/verify-records.py` (on Windows, `py -3 scripts/verify-records.py`). The check uses the Python standard library, verifies the file checksums and recalculates the totals from the archived records.

| Decision trials | PostgreSQL | SQLite |
|---|---:|---:|
| Two callers, trials satisfying the full rule | 1,000 / 1,000 | 1,000 / 1,000 |
| Five, ten or twenty callers, requests with a consistent saved decision | 300 / 300 | 275 / 300 |
| Five, ten or twenty callers, trials satisfying the full rule | 300 / 300 | 160 / 300 |
| Five, ten or twenty callers, requests still pending | 0 | 25 |

The full rule requires one successful caller whose decision agrees with the stored deadline and every other caller to receive “already decided”. SQLite recorded 115 high-contention trials with a consistent saved decision and an unexpected reply to at least one other caller. Each database contributed 1,300 requests and 5,500 calls. These are observations at the recorded database settings.

- `records/` contains the native per-request JSONL files and database settings. Each request includes the individual caller outcomes and the agreement flag recorded when the harness read the database back. The collection code in `scripts/decision-trials.ts.txt` is the original TypeScript listing saved as text. The measurement harness ran it alongside the application’s Prisma and project services in a disposable environment.
- `quality/service-c8.log` records the 25 passed service tests. `interface/browser-matrix.json` and `interface/browser-runs.csv` record 30 passes across five workflows, three browser engines and two starting viewports. These browser checks use local test sessions. They do not establish a live institutional sign-in.
- The remaining `interface/` files contain the before and after accessibility records, keyboard checks and Lighthouse metrics. These automated observations cover the routes and conditions in the records.
