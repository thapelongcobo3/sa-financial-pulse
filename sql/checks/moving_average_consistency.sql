-- Consistency check: do stored moving averages match the average of the previous
-- 7 / 30 stored closes (full, gap-free windows only)? Expected: 0 mismatches.
WITH base AS (
  SELECT ticker, trade_date, close_rands, ma_7_day, ma_30_day,
         trade_date - lag(trade_date) OVER (PARTITION BY ticker ORDER BY trade_date) AS gap_before
  FROM analytics.company_daily
),
calc AS (
  SELECT ticker, trade_date, ma_7_day AS stored7, ma_30_day AS stored30,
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
SELECT count(*) FILTER (WHERE (stored30 IS NULL) <> (exp30 IS NULL) OR abs(stored30 - exp30) > 0.011) AS ma30_mismatches,
       count(*) FILTER (WHERE (stored7  IS NULL) <> (exp7  IS NULL) OR abs(stored7  - exp7)  > 0.011) AS ma7_mismatches
FROM calc;
