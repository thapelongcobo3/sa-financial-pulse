# SA Financial Pulse: v1 fixes
 
This document records what was wrong with the first version of the pipeline, how each problem was found and fixed, and how I know the fix works. The original version is preserved at the `v1-local` tag. The hardened version is tagged `v1-hardened`. The next stage (v2) moves the pipeline to AWS and is tracked in the issues labelled `v2`.
 
**State at the end of v1:** 32 automated tests, GitHub Actions running `ruff` and `pytest` on every push, 10 GitHub issues and a series of reviewed pull requests, and a saved SQL consistency check for the moving averages.
 
## How the problems were found
 
I started with a code review of my v1 and listed seven problems. Four more turned up while fixing those, either because a check I wrote failed or because I ran the pipeline against live data during market hours. Where a fix turned out to be incomplete, that is recorded below too.
 
## Summary
 
| # | Problem | Fix | Evidence | Where |
|---|---|---|---|---|
| 1 | `ON CONFLICT DO NOTHING` meant corrected rows never updated, and the log said "committed" even when nothing changed | Upsert that only rewrites rows whose values changed, and logs inserted / updated / unchanged counts | Unchanged reload: 0 updated. One changed price: exactly 1 updated | Issue #8, PR #10 |
| 2 | The 30-day average used `min_periods=1`, so early rows held partial-window values | Full-window rolling average in a small testable function | 5 tests; 725 stored 30-day and 150 stored 7-day values corrected | Issue #5, PR #9 |
| 3 | Every stage swallowed exceptions, printed, and exited 0 | `logging`, errors raised with their cause, `main()` returns 0 or 1 | Missing `.env` and empty folders exit 1 | Issue #3, PR #6 |
| 4 | Stages handed over files by newest modification time | Explicit `--date`, one place that builds file names | Missing date exits 1, bad format exits 2, re-running a date keeps the row count | Issue #4, PR #7 |
| 5 | Aggregation recomputes all of `company_daily` every run | **Deferred to v2** (dbt models) | | v2 issue |
| 6 | q4 sector volatility pooled every company's returns | Uses the sector's own daily return series | Cross-checked against pandas | Issue #15, PR #16 |
| 7 | No tests or data-quality checks | 32 tests, a consistency check query, CI | `pytest`, CI badge | PRs #2 to #21 |
| 8 | *(found)* Database settings were never validated | Validated settings object | 7 tests; clear error with `.env` removed | Issue #1, PR #2 |
| 9 | *(found)* The loader crashed on a row with no prices | Skip with a warning, like the clean stage | Live run, KRO.JO | Issue #11, PR #12 |
| 10 | *(found)* Stale moving averages at the start of each loaded window, and a 74-day hole in the history | Gap-aware recompute and a saved consistency check | 724 mismatches down to 0 | Issue #13, PR #14 |
| 11 | *(found)* A typo meant `ma_7_day` was not protected from being overwritten with NULL | Typo fixed, and unknown protected columns are now rejected | PR #20 | Issue #19, PR #20 |
| 12 | *(found)* `fetch --date` mislabelled today's data as a past day | Fetch refuses any date but today | Test | Issue #17, PR #18 |
 
## 1. Upsert instead of `DO NOTHING` (problem 1)
 
**Problem.** Both load steps used `ON CONFLICT DO NOTHING`. If the source later corrected a value, the stored row was never updated. The log also reported "Loading N rows" and "committed" whether anything was inserted or not.
 
**Fix.** `loading/upsert.py` builds `INSERT ... ON CONFLICT (ticker, trade_date) DO UPDATE ... WHERE (old values) IS DISTINCT FROM (new values)`, so unchanged rows are left alone and re-running is a no-op. Derived columns (`daily_return_pct`, `ma_7_day`, `ma_30_day`) use `COALESCE(new, old)`, so a NULL from a short window can't erase a good value. `RETURNING (xmax = 0)` tells inserted rows from updated ones, which gives the three counts in the log. Duplicate keys inside one batch are rejected before they reach the database.
 
**Verification.**
- Unchanged reload: `0 inserted, 0 updated, 1575 unchanged` on both tables.
- I changed one raw price: `raw.daily_prices: 1 updated`, nothing else touched. Restoring it gave 1 updated, and a further reload gave 0.
- The aggregation, run twice, reported `0 updated` on all 750 sector rows (so the `NUMERIC(8,4)` comparison is clean).
- 7 unit tests cover the SQL builder, the protection of derived columns and the counting.
 
**What it taught me.** "Idempotent" has to be tested, not assumed. The test that matters is reloading the same file and seeing zero changes.
 
## 2. Moving averages over full windows (problem 2)
 
**Problem.** `rolling(window=30, min_periods=1)` gave the first 29 rows of every ticker an average of fewer than 30 days, under a column named `ma_30_day`.
 
**Fix.** `add_moving_averages` in `transformation/clean_prices.py` requires a full window and sorts by date within each ticker. 5 tests cover the window edge, the exact value of the 30th average, the 7-day window, per-ticker independence and out-of-order input.
 
**Verification.** Before the correction, 725 stored 30-day and 150 stored 7-day values were partial-window (25 tickers × 29 and × 6). After a one-off SQL correction, both counts were 0 and there were no NaN values.
 
See fix 10 for why this was not the end of the moving-average story.
 
## 3. Logging and exit codes (problem 3)
 
**Problem.** Stages caught exceptions and printed a message, so a failed run looked like a successful one. For example, with no input files the loader printed "No CSV files found" and exited 0. A scheduler or CI job would have treated that as success.
 
**Fix.** `config/logging_setup.py` gives each stage a named logger (`pipeline.fetch`, `.clean`, `.load`, `.aggregate`). Methods raise errors with their original cause attached. Each `main()` catches once, logs the full traceback, and returns 1 (or 0 on success), and `sys.exit(main())` turns that into the process exit code. Missing input, empty results and failed database writes are errors. Rows dropped on purpose are warnings.
 
**Verification.** A missing `.env` and empty data folders both log the error and exit 1. A test checks that a failed download makes `fetch`'s `main()` return 1.
 
**Design note.** `main(argv=None)` exists because a function that reads the real command line can't be tested: pytest's own `-v` flag made my first version fail.
 
## 4. Explicit run date (problem 4)
 
**Problem.** The clean and load stages processed whichever file was newest. A stale file could be loaded without warning, and a specific day couldn't be re-run.
 
**Fix.** `config/paths.py` is the one place that builds file names from a date. `config/run_args.py` adds `--date YYYY-MM-DD` (default today). Each stage reads exactly that day's file, and the loader has explicit `read_raw` and `read_clean` methods instead of guessing the file type from its name.
 
**Verification.** A missing date exits 1, a malformed date exits 2, and loading the same date twice left `raw.daily_prices` at 3125 rows. A test shows the loader reads the requested date even when a newer file exists.
 
**Follow-up (PR #18).** `fetch` always downloads the latest three months, so `--date` only names the output file. Run for a past date, it would have saved today's data under the wrong label. It now refuses.
 
## 5. Config validation (problem 8, found)
 
**Problem.** Database settings came from `os.getenv` with no checks. `psycopg2` ignores `None` arguments and falls back to defaults, so a missing `DB_HOST` could connect to the wrong database or fail with a confusing message.
 
**Fix.** `config/settings.py` reads all five variables at startup, reports every missing one in a single error, validates the port, and returns a frozen settings object whose `repr` hides the password.
 
**Verification.** 7 tests (missing, blank, unset, only the missing ones named, invalid port, password hidden). Running a stage with `.env` removed fails immediately with a clear message and exit 1.
 
## 6. Rows with no prices (found on the first live run)
 
I ran the pipeline mid-session. KRO.JO had not traded yet, so Yahoo returned a row for today with every price empty. The clean stage dropped it with a warning, but the loader tried to insert it into columns that are `NOT NULL`. The load failed with exit 1 and, because of the rollback, left nothing half-loaded.
 
**Fix.** The loader now skips such rows with a warning naming the ticker and date, matching the clean stage. The raw file is not modified. After the fix the live load completed, logged the skipped row and exited 0.
 
## 7. Wrong sector volatility (problem 6)
 
**Problem.** q4 took one standard deviation of every company's return in a sector over 30 days. That mixes two things: how the sector moves over time, and how its companies differ from each other on the same day. Two banks moving +3% and −3% on the same day gave a sector volatility of about 3, when the sector's own return was 0.
 
**Fix.** q4 now takes the standard deviation of the sector's daily return series from `analytics.sector_daily`. While reviewing the reports I also found that q2 ranked NULL returns first (PostgreSQL sorts NULLs first when descending), so a ticker with a NULL return would appear as the top mover. It now excludes them.
 
**Verification.** I compared q4's output with an independent calculation in pandas.
 
## 8. The moving averages, second round (found)
 
This is the fix I'm least proud of and learned most from.
 
**What happened.**
1. After fix 2, I corrected old rows by setting the first 29 rows of each ticker to NULL, and a diagnostic reported 0 partial rows.
2. After a live load, I wrote a stricter check: does every stored 30-day average match the average of the previous 30 stored closes? It found **724 mismatches across all 25 tickers**, from 18 Sep to 29 Oct, averaging 20 rands off and up to 266 (KRO.JO: stored 1080.22, expected 814.15).
3. The cause: moving averages were calculated one file at a time, and each loaded file's first 29 rows had no earlier days to look back on. My first correction assumed there was only one such region per ticker, at the very start of the table. In fact every run that loaded a window into an empty stretch of history created another one.
4. I then ran a repair over the full history, but a gap check showed the table had a **74-day hole** (6 Jul to 18 Sep, because each run only downloads about three months and nothing ran in between). My first repair counted rows, not days, so for rows just after the gap it averaged across the missing months. That is not a 30-day average either.
5. Final fix: a window only counts if it has all its rows and no gap of more than 5 days between them. Everything else is NULL.
 
**Verification.** The saved consistency check (`sql/checks/moving_average_consistency.sql`) reports 0 mismatches for both averages. The 30-day NULL count went from 725 to 1450 (29 rows after each of two window starts × 25 tickers). Re-running the repair script (`sql/maintenance/2026-12-23_recompute_moving_averages.sql`) updates 0 rows.
 
**Lessons.**
- A check that only looks at the case you just fixed will say you're done.
- Independent verification means recomputing the answer a different way and comparing.
- Derived metrics can't be calculated correctly one file at a time. They need the full, contiguous history. In v2 they are computed in the warehouse (dbt).
- A pipeline should notice when days are missing.
 
## 9. Protecting derived columns (Issue #19, PR #20)

A leading space in `keep_existing_columns` (`" ma_7_day"`) in `loading/load_to_postgres.py` prevented the `COALESCE(EXCLUDED.c, t.c)` guard from matching `ma_7_day`. During the `2026-12-23` evening load, that overwrote 75 valid rows across all 25 tickers (`2026-09-29` to `2026-10-01`) with `NULL`.

- **Fix:** Removed the leading space from `" ma_7_day"` in `loading/load_to_postgres.py`, and added validation in `loading/upsert.py` (`build_upsert_query`) so any unknown column in `keep_existing_columns` raises a `ValueError` instead of silently disabling protection.
- **Verification:** The post-load `sql/checks/moving_average_consistency.sql` check showed `ma30_mismatches = 0` and `ma7_mismatches = 75` (all `NULL` in `ma_7_day`). Re-running `sql/maintenance/2026-12-23_recompute_moving_averages.sql` (`UPDATE 75`) restored `0` and `0`, and re-running the loader, aggregator, and consistency check kept both counts at `0`.
 
## 10. CI
 
A GitHub Actions workflow installs the dependencies and runs `ruff check` and `pytest` on every push to `main` and every pull request. The tests use no database and no network, so CI needs no secrets.
 
## Known limitations, deliberately deferred to v2
 
| Item | Why it waits |
|---|---|
| Aggregation recomputes all of `company_daily` each run (problem 5) | Replaced by dbt models, not patched |
| The 74-day history gap (July to September) | Needs a one-off longer download into the S3 raw layer |
| No check for missing trading days. 22 Dec 2026 was absent from the source and nothing noticed | v2 data-quality check: expected days against days present |
| Moving averages and returns computed over contiguous history | dbt models |
| Prices are unadjusted (`auto_adjust=False`), so an ex-dividend drop shows up as a loss. The "daily" return after a missing day spans two days | Documented; v2 decision on adjusted prices |
| q1's "weekly return" is the average of daily returns over 7 calendar days; q3's baseline includes the day being tested | Rebuilt as dbt models |
| Unit tests don't touch a real database | v2 adds integration tests against a throwaway Postgres |
| `pd.read_sql` warns about using a raw psycopg2 connection | Disappears with the dbt move |
| The upsert helper lives in `loading/` but the aggregator imports it | Move to a shared `common/` module |
 
## Lessons I'd apply to any pipeline
 
1. **Fail loudly.** A failed run must exit non-zero, and half-loaded data must roll back.
2. **Make inputs explicit.** A run date and a file name, never "the newest file".
3. **Idempotent loads.** Prove it by running twice and expecting zero changes.
4. **Derived data needs full history.** Compute it where the history lives.
5. **Verify independently.** Recompute the answer another way and compare.
6. **Make a test fail first.** A test you have never seen fail proves nothing.
7. **Run it on real, messy data early.** The partial bar, the empty ticker and the missing day all came from live runs, not from tests.
 
