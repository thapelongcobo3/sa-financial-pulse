-- One-off repair for stale moving averages.
-- Moving averages were computed one file at a time, so rows at the start of each loaded
-- window kept partial-window values. The history also has a 74-day gap
-- (2026-07-06 to 2026-09-18), so a window must not span a gap of more than 5 days.
-- Recomputes ma_7_day and ma_30_day from the full stored history. Safe to re-run.
BEGIN;
WITH base AS (
  SELECT ticker, trade_date, close_rands,
         trade_date - lag(trade_date) OVER (PARTITION BY ticker ORDER BY trade_date) AS gap_before
  FROM analytics.company_daily
),
calc AS (
  SELECT ticker, trade_date,
         CASE WHEN count(*) OVER w7 = 7  AND max(gap_before) OVER g7  <= 5
              THEN avg(close_rands) OVER w7  END AS exp7,
         CASE WHEN count(*) OVER w30 = 30 AND max(gap_before) OVER g30 <= 5
              THEN avg(close_rands) OVER w30 END AS exp30
  FROM base
  WINDOW w7  AS (PARTITION BY ticker ORDER BY trade_date ROWS BETWEEN 6  PRECEDING AND CURRENT ROW),
         g7  AS (PARTITION BY ticker ORDER BY trade_date ROWS BETWEEN 5  PRECEDING AND CURRENT ROW),
         w30 AS (PARTITION BY ticker ORDER BY trade_date ROWS BETWEEN 29 PRECEDING AND CURRENT ROW),
         g30 AS (PARTITION BY ticker ORDER BY trade_date ROWS BETWEEN 28 PRECEDING AND CURRENT ROW)
)
UPDATE analytics.company_daily c
SET ma_7_day  = round(calc.exp7, 2),
    ma_30_day = round(calc.exp30, 2)
FROM calc
WHERE c.ticker = calc.ticker AND c.trade_date = calc.trade_date
  AND ( (c.ma_7_day  IS NULL) <> (calc.exp7  IS NULL) OR abs(c.ma_7_day  - calc.exp7)  > 0.011
     OR (c.ma_30_day IS NULL) <> (calc.exp30 IS NULL) OR abs(c.ma_30_day - calc.exp30) > 0.011 );
COMMIT;
