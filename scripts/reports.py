import sqlite3
import json
import os
import csv

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH  = os.path.join(BASE_DIR, 'patents.db')
REPORTS  = os.path.join(BASE_DIR, 'reports')
os.makedirs(REPORTS, exist_ok=True)

conn   = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

# ── FETCH DATA FOR REPORTS ───────────────────────────────────────────────────

total_patents = cursor.execute("SELECT COUNT(*) FROM patents").fetchone()[0]

top_inventors = cursor.execute("""
    SELECT i.name, i.country, COUNT(DISTINCT r.patent_id) AS patent_count
    FROM inventors i
    JOIN relationships r ON i.inventor_id = r.inventor_id
    WHERE r.inventor_id IS NOT NULL
    GROUP BY i.inventor_id
    ORDER BY patent_count DESC
    LIMIT 10
""").fetchall()

top_companies = cursor.execute("""
    SELECT c.name, COUNT(DISTINCT r.patent_id) AS patent_count
    FROM companies c
    JOIN relationships r ON c.company_id = r.company_id
    WHERE r.company_id IS NOT NULL
    GROUP BY c.company_id
    ORDER BY patent_count DESC
    LIMIT 10
""").fetchall()

top_countries = cursor.execute("""
    SELECT i.country, COUNT(DISTINCT r.patent_id) AS patent_count
    FROM inventors i
    JOIN relationships r ON i.inventor_id = r.inventor_id
    WHERE i.country IS NOT NULL
      AND i.country != 'Unknown'
      AND r.inventor_id IS NOT NULL
    GROUP BY i.country
    ORDER BY patent_count DESC
    LIMIT 10
""").fetchall()

yearly_trends = cursor.execute("""
    SELECT year, COUNT(*) AS patent_count
    FROM patents
    WHERE year BETWEEN 2020 AND 2023
    GROUP BY year
    ORDER BY year
""").fetchall()

conn.close()

total_country_patents = sum(r[1] for r in top_countries)


# ── REPORT A: CONSOLE REPORT ─────────────────────────────────────────────────
print()
print("=" * 55)
print("           PATENT INTELLIGENCE REPORT")
print("              2020 - 2023 | USPTO Data")
print("=" * 55)

print(f"\n  Total Patents Analysed: {total_patents:,}")

print("\n  Patent Grants by Year:")
for year, count in yearly_trends:
    bar = "█" * (count // 15000)
    print(f"    {year}: {count:>8,}  {bar}")

print("\n  Top 10 Inventors:")
for rank, (name, country, count) in enumerate(top_inventors, 1):
    print(f"    {rank:>2}. {name:<35} {country:<4}  {count:>5} patents")

print("\n  Top 10 Companies:")
for rank, (name, count) in enumerate(top_companies, 1):
    name_short = (name[:42] + '...') if len(name) > 42 else name
    print(f"    {rank:>2}. {name_short:<45}  {count:>6} patents")

print("\n  Top 10 Countries:")
for rank, (country, count) in enumerate(top_countries, 1):
    share = (count / total_country_patents) * 100
    print(f"    {rank:>2}. {country:<6}  {count:>8,} patents  ({share:.1f}%)")

print()
print("=" * 55)


# ── REPORT B: CSV EXPORTS ────────────────────────────────────────────────────
print("\nExporting CSV reports...")

# top_inventors.csv
path = os.path.join(REPORTS, 'top_inventors.csv')
with open(path, 'w', newline='', encoding='utf-8') as f:
    writer = csv.writer(f)
    writer.writerow(['rank', 'name', 'country', 'patent_count'])
    for rank, (name, country, count) in enumerate(top_inventors, 1):
        writer.writerow([rank, name, country, count])
print(f"  Saved top_inventors.csv")

# top_companies.csv
path = os.path.join(REPORTS, 'top_companies.csv')
with open(path, 'w', newline='', encoding='utf-8') as f:
    writer = csv.writer(f)
    writer.writerow(['rank', 'company_name', 'patent_count'])
    for rank, (name, count) in enumerate(top_companies, 1):
        writer.writerow([rank, name, count])
print(f"  Saved top_companies.csv")

# country_trends.csv
path = os.path.join(REPORTS, 'country_trends.csv')
with open(path, 'w', newline='', encoding='utf-8') as f:
    writer = csv.writer(f)
    writer.writerow(['rank', 'country', 'patent_count', 'share_pct'])
    for rank, (country, count) in enumerate(top_countries, 1):
        share = round((count / total_country_patents) * 100, 2)
        writer.writerow([rank, country, count, share])
print(f"  Saved country_trends.csv")

# yearly_trends.csv (bonus - useful for visualizations)
path = os.path.join(REPORTS, 'yearly_trends.csv')
with open(path, 'w', newline='', encoding='utf-8') as f:
    writer = csv.writer(f)
    writer.writerow(['year', 'patent_count'])
    for year, count in yearly_trends:
        writer.writerow([year, count])
print(f"  Saved yearly_trends.csv")


# ── REPORT C: JSON REPORT ────────────────────────────────────────────────────
print("\nGenerating JSON report...")

report = {
    "generated": "2020-2023 USPTO Patent Data",
    "total_patents": total_patents,
    "yearly_trends": [
        {"year": year, "patent_count": count}
        for year, count in yearly_trends
    ],
    "top_inventors": [
        {"rank": rank, "name": name, "country": country, "patents": count}
        for rank, (name, country, count) in enumerate(top_inventors, 1)
    ],
    "top_companies": [
        {"rank": rank, "name": name, "patents": count}
        for rank, (name, count) in enumerate(top_companies, 1)
    ],
    "top_countries": [
        {
            "rank": rank,
            "country": country,
            "patents": count,
            "share": round((count / total_country_patents) * 100, 2)
        }
        for rank, (country, count) in enumerate(top_countries, 1)
    ]
}

json_path = os.path.join(REPORTS, 'report.json')
with open(json_path, 'w', encoding='utf-8') as f:
    json.dump(report, f, indent=2)
print(f"  Saved report.json")

print()
print("=" * 55)
print("  ALL REPORTS EXPORTED TO /reports/")
print("=" * 55)