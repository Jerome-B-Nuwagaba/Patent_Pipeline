import pandas as pd
import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLEAN = os.path.join(BASE_DIR, 'data', 'clean')
DB_PATH = os.path.join(BASE_DIR, 'patents.db')

# ── LOAD CLEAN CSVs ──────────────────────────────────────────────────────────
print("Reading clean CSV files...")
clean_patents   = pd.read_csv(os.path.join(CLEAN, 'clean_patents.csv'))
clean_inventors = pd.read_csv(os.path.join(CLEAN, 'clean_inventors.csv'))
clean_companies = pd.read_csv(os.path.join(CLEAN, 'clean_companies.csv'))

print(f"  Patents:   {clean_patents.shape[0]:,} rows")
print(f"  Inventors: {clean_inventors.shape[0]:,} rows")
print(f"  Companies: {clean_companies.shape[0]:,} rows")

# ── CONNECT TO DATABASE ──────────────────────────────────────────────────────
print(f"\nConnecting to database at: {DB_PATH}")
conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

# ── CREATE SCHEMA ────────────────────────────────────────────────────────────
print("Creating tables...")
cursor.executescript("""
    DROP TABLE IF EXISTS relationships;
    DROP TABLE IF EXISTS inventors;
    DROP TABLE IF EXISTS companies;
    DROP TABLE IF EXISTS patents;

    CREATE TABLE patents (
        patent_id   TEXT PRIMARY KEY,
        title       TEXT,
        abstract    TEXT,
        filing_date TEXT,
        grant_date  TEXT,
        year        INTEGER
    );

    CREATE TABLE inventors (
        inventor_id TEXT,
        name        TEXT,
        country     TEXT,
        PRIMARY KEY (inventor_id)
    );

    CREATE TABLE companies (
        company_id  TEXT,
        name        TEXT,
        PRIMARY KEY (company_id)
    );

    CREATE TABLE relationships (
        patent_id   TEXT,
        inventor_id TEXT,
        company_id  TEXT,
        FOREIGN KEY (patent_id)   REFERENCES patents(patent_id),
        FOREIGN KEY (inventor_id) REFERENCES inventors(inventor_id),
        FOREIGN KEY (company_id)  REFERENCES companies(company_id)
    );
""")
print("  Tables created.")

# ── INSERT PATENTS ───────────────────────────────────────────────────────────
print("\nInserting patents...")
clean_patents.to_sql('patents', conn, if_exists='append', index=False, chunksize=10_000)
print(f"  Inserted {clean_patents.shape[0]:,} patents.")

# ── INSERT INVENTORS (unique only) ───────────────────────────────────────────
print("\nInserting inventors...")
unique_inventors = (
    clean_inventors[['inventor_id', 'name', 'country']]
    .drop_duplicates(subset='inventor_id')
)
unique_inventors.to_sql('inventors', conn, if_exists='append', index=False, chunksize=10_000)
print(f"  Inserted {unique_inventors.shape[0]:,} unique inventors.")

# ── INSERT COMPANIES (unique only) ───────────────────────────────────────────
print("\nInserting companies...")
unique_companies = (
    clean_companies[['company_id', 'name']]
    .drop_duplicates(subset='company_id')
)
unique_companies.to_sql('companies', conn, if_exists='append', index=False, chunksize=10_000)
print(f"  Inserted {unique_companies.shape[0]:,} unique companies.")

# ── BUILD RELATIONSHIPS TABLE ────────────────────────────────────────────────
print("\nBuilding relationships table...")

# Inventor relationships
inv_rel = clean_inventors[['patent_id', 'inventor_id']].copy()
inv_rel['company_id'] = None

# Company relationships
comp_rel = clean_companies[['patent_id', 'company_id']].copy()
comp_rel['inventor_id'] = None

# Combine both into one relationships table
relationships = pd.concat([inv_rel, comp_rel], ignore_index=True)
relationships = relationships[['patent_id', 'inventor_id', 'company_id']]

relationships.to_sql('relationships', conn, if_exists='append', index=False, chunksize=10_000)
print(f"  Inserted {relationships.shape[0]:,} relationship records.")

# ── VERIFY ───────────────────────────────────────────────────────────────────
print("\n" + "=" * 50)
print("DATABASE VERIFICATION")
print("=" * 50)
for table in ['patents', 'inventors', 'companies', 'relationships']:
    count = cursor.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    print(f"  {table:<15} {count:>12,} rows")

conn.commit()
conn.close()

print("=" * 50)
print("  DATABASE READY → patents.db")
print("=" * 50)