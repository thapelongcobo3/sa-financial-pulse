-- q4: Which sectors have been the most volatile over the last 30 days?
-- Volatility = standard deviation of the sector's own daily return series
-- (analytics.sector_daily.avg_daily_return_pct, an equal-weighted average of its companies).
-- Run aggregation first so sector_daily is current.
WITH latest AS (
    SELECT MAX(trade_date) AS max_date FROM analytics.sector_daily
),
sector_volatility AS (
    SELECT
        sd.sector,
        STDDEV_SAMP(sd.avg_daily_return_pct) AS volatility,
        COUNT(sd.avg_daily_return_pct)       AS trading_days,
        MAX(sd.company_count)                AS asset_count
    FROM analytics.sector_daily sd
    CROSS JOIN latest l
    WHERE sd.trade_date > l.max_date - INTERVAL '30 days'
    GROUP BY sd.sector
)
SELECT
    sector,
    ROUND(volatility::numeric, 4) AS return_volatility_stddev,
    trading_days,
    asset_count,
    RANK() OVER (ORDER BY volatility DESC NULLS LAST) AS volatility_rank
FROM sector_volatility
ORDER BY volatility_rank;
