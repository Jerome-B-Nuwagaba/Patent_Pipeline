-- ============================================================
-- Global Patent Intelligence Pipeline
-- SQL Analytical Queries
-- Data: USPTO PatentsView 2020-2023
-- ============================================================


-- Q1: TOP INVENTORS
-- Who has the most patents?
-- ============================================================
SELECT
    i.name,
    i.country,
    COUNT(DISTINCT r.patent_id) AS patent_count
FROM inventors i
JOIN relationships r ON i.inventor_id = r.inventor_id
WHERE r.inventor_id IS NOT NULL
GROUP BY i.inventor_id
ORDER BY patent_count DESC
LIMIT 10;


-- Q2: TOP COMPANIES
-- Which companies own the most patents?
-- ============================================================
SELECT
    c.name,
    COUNT(DISTINCT r.patent_id) AS patent_count
FROM companies c
JOIN relationships r ON c.company_id = r.company_id
WHERE r.company_id IS NOT NULL
GROUP BY c.company_id
ORDER BY patent_count DESC
LIMIT 10;


-- Q3: TOP COUNTRIES
-- Which countries produce the most patents?
-- ============================================================
SELECT
    i.country,
    COUNT(DISTINCT r.patent_id)                    AS patent_count,
    ROUND(
        COUNT(DISTINCT r.patent_id) * 100.0 /
        (SELECT COUNT(DISTINCT r2.patent_id)
         FROM relationships r2
         JOIN inventors i2 ON r2.inventor_id = i2.inventor_id
         WHERE i2.country IS NOT NULL
           AND i2.country != 'Unknown'),
    2)                                             AS share_pct
FROM inventors i
JOIN relationships r ON i.inventor_id = r.inventor_id
WHERE i.country IS NOT NULL
  AND i.country != 'Unknown'
  AND r.inventor_id IS NOT NULL
GROUP BY i.country
ORDER BY patent_count DESC
LIMIT 10;


-- Q4: PATENT TRENDS OVER TIME
-- How many patents are granted each year?
-- ============================================================
SELECT
    year,
    COUNT(*)                                       AS patent_count,
    COUNT(*) - LAG(COUNT(*)) OVER (ORDER BY year) AS yoy_change
FROM patents
WHERE year BETWEEN 2020 AND 2023
GROUP BY year
ORDER BY year;


-- Q5: JOIN QUERY
-- Combine patents with their inventors and companies
-- ============================================================
SELECT
    p.patent_id,
    p.title,
    p.year,
    p.grant_date,
    i.name          AS inventor_name,
    i.country       AS inventor_country,
    c.name          AS company_name
FROM patents p
JOIN relationships ri  ON p.patent_id   = ri.patent_id
                      AND ri.inventor_id IS NOT NULL
JOIN inventors i       ON ri.inventor_id = i.inventor_id
LEFT JOIN relationships rc ON p.patent_id  = rc.patent_id
                          AND rc.company_id IS NOT NULL
LEFT JOIN companies c  ON rc.company_id  = c.company_id
LIMIT 20;


-- Q6: CTE QUERY
-- Prolific inventors: those with 10+ patents,
-- broken into steps using WITH
-- ============================================================
WITH inventor_totals AS (
    -- Step 1: count patents and active years per inventor
    SELECT
        i.inventor_id,
        i.name,
        i.country,
        COUNT(DISTINCT r.patent_id)    AS total_patents,
        COUNT(DISTINCT p.year)         AS active_years
    FROM inventors i
    JOIN relationships r ON i.inventor_id = r.inventor_id
    JOIN patents p       ON r.patent_id   = p.patent_id
    WHERE r.inventor_id IS NOT NULL
    GROUP BY i.inventor_id
),
prolific AS (
    -- Step 2: filter to inventors with 10+ patents
    SELECT *,
        ROUND(
            CAST(total_patents AS FLOAT) / active_years,
        1) AS patents_per_year
    FROM inventor_totals
    WHERE total_patents >= 10
)
-- Step 3: return final result
SELECT
    name,
    country,
    total_patents,
    active_years,
    patents_per_year
FROM prolific
ORDER BY total_patents DESC
LIMIT 10;


-- Q7: RANKING QUERY
-- Rank inventors by patent count using window functions
-- ============================================================
SELECT
    RANK()       OVER (ORDER BY patent_count DESC) AS rank,
    DENSE_RANK() OVER (ORDER BY patent_count DESC) AS dense_rank,
    name,
    country,
    patent_count
FROM (
    SELECT
        i.name,
        i.country,
        COUNT(DISTINCT r.patent_id) AS patent_count
    FROM inventors i
    JOIN relationships r ON i.inventor_id = r.inventor_id
    WHERE r.inventor_id IS NOT NULL
    GROUP BY i.inventor_id
)
ORDER BY rank
LIMIT 10;