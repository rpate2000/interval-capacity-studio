-- Run with audit.py on the generated interval CSV.gz. No future rows enter the baseline.
WITH aligned AS (
    SELECT curr.cohort, curr.arrivals, lag.arrivals AS prior_week
    FROM intervals curr
    JOIN intervals lag ON curr.site = lag.site
        AND curr.interval = lag.interval
        AND lag.observed_date = date(curr.observed_date, '-7 days')
    WHERE curr.observed_date BETWEEN '2025-10-27' AND '2025-11-23'
)
SELECT cohort, count(*) AS holdout_site_intervals, sum(arrivals) AS arrivals,
    sum(abs(prior_week - arrivals)) AS absolute_error,
    sum(prior_week - arrivals) AS signed_error,
    round(100.0 * sum(abs(prior_week - arrivals)) / nullif(sum(arrivals), 0), 2) AS wape_pct
FROM aligned
GROUP BY cohort
ORDER BY cohort;
