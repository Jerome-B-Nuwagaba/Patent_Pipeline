import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, 'patents.db')

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

print("=" * 60)
print("         PATENT DATABASE ANALYSIS")
print("=" * 60)

# ── Q1: TOP INVENTORS ────────────────────────────────────────────
print("\n📌 Q1: Top 10 Inventors by Patent Count")
print("-" * 60)
q1 = """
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
"""
results = cursor.execute(q1).fetchall()
for rank, (name, country, count) in enumerate(results, 1):
    print(f"  {rank:>2}. {name:<35} {country:<5} {count:>5} patents")

# ── Q2: TOP COMPANIES ────────────────────────────────────────────
print("\n📌 Q2: Top 10 Companies by Patent Count")
print("-" * 60)
q2 = """
    SELECT 
        c.name,
        COUNT(DISTINCT r.patent_id) AS patent_count
    FROM companies c
    JOIN relationships r ON c.company_id = r.company_id
    WHERE r.company_id IS NOT NULL
    GROUP BY c.company_id
    ORDER BY patent_count DESC
    LIMIT 10;
"""
results = cursor.execute(q2).fetchall()
for rank, (name, count) in enumerate(results, 1):
    print(f"  {rank:>2}. {name:<45} {count:>6} patents")

# ── Q3: TOP COUNTRIES ────────────────────────────────────────────
print("\n📌 Q3: Top 10 Countries by Patent Count")
print("-" * 60)
q3 = """
    SELECT 
        i.country,
        COUNT(DISTINCT r.patent_id) AS patent_count
    FROM inventors i
    JOIN relationships r ON i.inventor_id = r.inventor_id
    WHERE i.country IS NOT NULL 
      AND i.country != 'Unknown'
      AND r.inventor_id IS NOT NULL
    GROUP BY i.country
    ORDER BY patent_count DESC
    LIMIT 10;
"""
results = cursor.execute(q3).fetchall()
total = sum(r[1] for r in results)
for rank, (country, count) in enumerate(results, 1):
    share = (count / total) * 100
    print(f"  {rank:>2}. {country:<10} {count:>8,} patents  ({share:.1f}%)")

# ── Q4: PATENTS PER YEAR ─────────────────────────────────────────
print("\n📌 Q4: Patent Trends Over Time (2020-2023)")
print("-" * 60)
q4 = """
    SELECT 
        year,
        COUNT(*) AS patent_count
    FROM patents
    WHERE year BETWEEN 2020 AND 2023
    GROUP BY year
    ORDER BY year;
"""
results = cursor.execute(q4).fetchall()
for year, count in results:
    bar = "█" * (count // 10000)
    print(f"  {year}: {count:>8,}  {bar}")

# ── Q5: JOIN QUERY ───────────────────────────────────────────────
print("\n📌 Q5: JOIN — Patents with Inventors and Companies (sample 10)")
print("-" * 60)
q5 = """
    SELECT 
        p.patent_id,
        p.title,
        p.year,
        i.name      AS inventor_name,
        i.country   AS inventor_country,
        c.name      AS company_name
    FROM patents p
    JOIN relationships ri ON p.patent_id = ri.patent_id 
        AND ri.inventor_id IS NOT NULL
    JOIN inventors i      ON ri.inventor_id = i.inventor_id
    LEFT JOIN relationships rc ON p.patent_id = rc.patent_id 
        AND rc.company_id IS NOT NULL
    LEFT JOIN companies c ON rc.company_id = c.company_id
    LIMIT 10;
"""
results = cursor.execute(q5).fetchall()
for row in results:
    pid, title, year, inv, country, company = row
    title_short = (title[:35] + '...') if title and len(title) > 35 else title
    company_str = company if company else 'N/A'
    print(f"  [{pid}] {title_short}")
    print(f"         Inventor: {inv} ({country}) | Company: {company_str}")
    print()

# ── Q6: CTE QUERY ───────────────────────────────────────────────
print("\n📌 Q6: CTE — Inventors with 10+ Patents and their Avg Patents/Year")
print("-" * 60)
q6 = """
    WITH inventor_patent_counts AS (
        SELECT 
            i.inventor_id,
            i.name,
            i.country,
            COUNT(DISTINCT r.patent_id)             AS total_patents,
            COUNT(DISTINCT p.year)                  AS active_years
        FROM inventors i
        JOIN relationships r ON i.inventor_id = r.inventor_id
        JOIN patents p       ON r.patent_id   = p.patent_id
        WHERE r.inventor_id IS NOT NULL
        GROUP BY i.inventor_id
    ),
    prolific_inventors AS (
        SELECT *,
            ROUND(CAST(total_patents AS FLOAT) / active_years, 1) AS patents_per_year
        FROM inventor_patent_counts
        WHERE total_patents >= 10
    )
    SELECT 
        name,
        country,
        total_patents,
        active_years,
        patents_per_year
    FROM prolific_inventors
    ORDER BY total_patents DESC
    LIMIT 10;
"""
results = cursor.execute(q6).fetchall()
print(f"  {'Name':<35} {'Country':<8} {'Total':>6} {'Years':>6} {'Per Yr':>7}")
print(f"  {'-'*35} {'-'*8} {'-'*6} {'-'*6} {'-'*7}")
for name, country, total, years, per_year in results:
    print(f"  {name:<35} {country:<8} {total:>6} {years:>6} {per_year:>7}")

# ── Q7: RANKING WINDOW FUNCTION ──────────────────────────────────
print("\n📌 Q7: RANKING — Inventors Ranked by Patent Count (Top 10)")
print("-" * 60)
q7 = """
    SELECT 
        RANK() OVER (ORDER BY patent_count DESC)        AS rank,
        DENSE_RANK() OVER (ORDER BY patent_count DESC)  AS dense_rank,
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
"""
results = cursor.execute(q7).fetchall()
print(f"  {'Rank':<6} {'Dense Rank':<12} {'Name':<35} {'Country':<8} {'Patents':>7}")
print(f"  {'-'*6} {'-'*12} {'-'*35} {'-'*8} {'-'*7}")
for rank, dense_rank, name, country, count in results:
    print(f"  {rank:<6} {dense_rank:<12} {name:<35} {country:<8} {count:>7}")

conn.close()
print("\n" + "=" * 60)
print("  ANALYSIS COMPLETE")
print("=" * 60)