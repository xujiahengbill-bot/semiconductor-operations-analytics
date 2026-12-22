-- The fiscal end year is a display group. Issuers have different cutoffs.
CREATE TABLE filings (
  ticker TEXT, cik INTEGER, company TEXT, period_start TEXT, period_end TEXT, filed TEXT,
  revenue_usd INTEGER CHECK(revenue_usd > 0), cost_usd INTEGER CHECK(cost_usd > 0),
  opening_usd INTEGER CHECK(opening_usd >= 0), closing_usd INTEGER CHECK(closing_usd >= 0),
  gross_check_usd INTEGER, revenue_tag TEXT, cost_tag TEXT, accession TEXT UNIQUE, filing TEXT,
  PRIMARY KEY(ticker,period_end),
  CHECK(gross_check_usd IS NULL OR gross_check_usd = revenue_usd - cost_usd)
);

CREATE VIEW inventory AS
WITH base AS (
  SELECT *, cast(substr(period_end,1,4) AS INTEGER) AS end_year,
         cast(julianday(period_end) - julianday(period_start) + 1 AS INTEGER) AS days,
         (opening_usd + closing_usd) / 2.0 AS avg_usd
  FROM filings
), ratio AS (
  SELECT *, avg_usd * days / cost_usd AS dio, 1.0 * cost_usd / days AS daily_cost
  FROM base
), annual AS (
  SELECT *, lag(dio) OVER w AS prior_dio, lag(daily_cost) OVER w AS prior_daily_cost,
         lag(avg_usd) OVER w AS prior_avg, lag(revenue_usd) OVER w AS prior_revenue,
         lag(period_end) OVER w AS prior_end
  FROM ratio WINDOW w AS (PARTITION BY ticker ORDER BY period_end)
)
SELECT ticker, end_year, period_end, days, revenue_usd, cost_usd, opening_usd, closing_usd,
       avg_usd, dio, dio - prior_dio AS change_days,
       100 * (avg_usd / prior_avg - 1) AS avg_inventory_growth,
       100 * (daily_cost / prior_daily_cost - 1) AS daily_cost_growth,
       100 * (1.0 * revenue_usd / prior_revenue - 1) AS sales_growth,
       -- Sequential decomposition. First change average inventory, then daily cost.
       (avg_usd - prior_avg) / prior_daily_cost AS inventory_effect,
       avg_usd * (1 / daily_cost - 1 / prior_daily_cost) AS cost_effect,
       prior_end, period_start, filing
FROM annual;

CREATE TABLE tests (
  sample_id INTEGER PRIMARY KEY, tested TEXT, failed INTEGER CHECK(failed IN (0,1)),
  missing INTEGER CHECK(missing BETWEEN 0 AND 590)
);
CREATE VIEW monthly AS
SELECT substr(tested,1,7) AS month, min(date(tested)) AS first_test,
       max(date(tested)) AS last_test, count(*) AS tests, sum(failed) AS fails,
       100.0 * sum(failed) / count(*) AS failure_pct,
       sum(missing) AS missing_cells, 100.0 * sum(missing) / (590 * count(*)) AS missing_pct
FROM tests GROUP BY substr(tested,1,7);

CREATE TABLE scenario (
  max_missing_pct INTEGER, signals INTEGER, sample_id INTEGER REFERENCES tests(sample_id),
  PRIMARY KEY(max_missing_pct, sample_id)
);
CREATE VIEW retention AS
SELECT max_missing_pct, signals, count(*) AS kept, sum(failed) AS kept_fails,
       100.0 * sum(failed) / count(*) AS failure_pct,
       100.0 * count(*) / (SELECT count(*) FROM tests) AS sample_retention_pct,
       100.0 * sum(failed) / (SELECT sum(failed) FROM tests) AS failure_retention_pct
FROM scenario JOIN tests USING(sample_id)
GROUP BY max_missing_pct, signals;

CREATE TABLE configurations (
  vendor TEXT, model TEXT, accelerator TEXT, cooling TEXT,
  source_url TEXT, evidence TEXT, question TEXT, PRIMARY KEY(vendor, model)
);
CREATE VIEW quote_review AS
WITH variants AS (
  SELECT accelerator, count(distinct cooling) AS cooling_options
  FROM configurations GROUP BY accelerator
)
SELECT c.accelerator, count(*) AS configurations,
       sum(CASE WHEN cooling='Air' THEN 1 ELSE 0 END) AS air_models,
       sum(CASE WHEN cooling='Liquid' THEN 1 ELSE 0 END) AS liquid_models,
       CASE WHEN cooling_options>1 THEN 'Multiple designs documented'
            ELSE 'Only one design observed in sample' END AS review
FROM configurations c JOIN variants USING(accelerator)
GROUP BY c.accelerator, cooling_options;
