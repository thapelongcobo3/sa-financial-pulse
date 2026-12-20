-- One-off correction for issue #5.
-- Earlier loads stored moving averages computed with min_periods=1, so each ticker's
-- first 29 rows (30-day) and first 6 rows (7-day) held partial-window values.
-- Rows with fewer than a full window of history are set to NULL.
BEGIN;
WITH ranked AS (
  SELECT ticker, trade_date,
         row_number() OVER (PARTITION BY ticker ORDER BY trade_date) AS rn
  FROM analytics.company_daily
)
UPDATE analytics.company_daily c
SET ma_7_day  = CASE WHEN r.rn < 7  THEN NULL ELSE c.ma_7_day  END,
    ma_30_day = CASE WHEN r.rn < 30 THEN NULL ELSE c.ma_30_day END
FROM ranked r
WHERE c.ticker = r.ticker AND c.trade_date = r.trade_date AND r.rn < 30;
COMMIT;
