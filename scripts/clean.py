import pandas as pd
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE_DIR, 'data', 'raw')
CLEAN = os.path.join(BASE_DIR, 'data', 'clean')
os.makedirs(CLEAN, exist_ok=True)

print("Loading data in chunks - filtering to 2020-2023 only...\n")

# ── RELOAD ALL DATA (same as ingest.py) ──────────────────────────────────────
print("Loading patents...")
patent_chunks = []
for chunk in pd.read_csv(os.path.join(RAW, 'g_patent.tsv'), sep='\t',
                          low_memory=False, chunksize=100_000):
    filtered = chunk[chunk['patent_date'].str[:4].isin(['2020','2021','2022','2023'])]
    patent_chunks.append(filtered)
patents = pd.concat(patent_chunks, ignore_index=True)
print(f"  {patents.shape[0]:,} rows")

valid_patent_ids = set(patents['patent_id'].astype(str))

print("Loading abstracts...")
abstract_chunks = []
for chunk in pd.read_csv(os.path.join(RAW, 'g_patent_abstract.tsv'), sep='\t',
                          low_memory=False, chunksize=100_000, encoding='latin-1'):
    filtered = chunk[chunk['patent_id'].astype(str).isin(valid_patent_ids)]
    abstract_chunks.append(filtered)
patents_abstract = pd.concat(abstract_chunks, ignore_index=True)
print(f"  {patents_abstract.shape[0]:,} rows")

print("Loading applications...")
app_chunks = []
for chunk in pd.read_csv(os.path.join(RAW, 'g_application.tsv'), sep='\t',
                          low_memory=False, chunksize=100_000):
    # Convert both to string before comparing so types match
    filtered = chunk[chunk['patent_id'].astype(str).isin(valid_patent_ids)]
    app_chunks.append(filtered)
application = pd.concat(app_chunks, ignore_index=True)

# Fix corrupted years (1074 → 1974, 1075 → 1975 etc.)
application['filing_date'] = application['filing_date'].astype(str).str.replace(
    r'^1(\d{3})-', r'19\1-', regex=True
)
application['filing_date'] = pd.to_datetime(application['filing_date'], errors='coerce')
print(f"  {application.shape[0]:,} rows")
print(f"  Sample filing dates: {application['filing_date'].dropna().head(3).tolist()}")

print("Loading inventors...")
inv_chunks = []
for chunk in pd.read_csv(os.path.join(RAW, 'g_inventor_disambiguated.tsv'), sep='\t',
                          low_memory=False, chunksize=100_000):
    filtered = chunk[chunk['patent_id'].astype(str).isin(valid_patent_ids)]
    inv_chunks.append(filtered)
inventors = pd.concat(inv_chunks, ignore_index=True)
print(f"  {inventors.shape[0]:,} rows")

print("Loading assignees...")
asgn_chunks = []
for chunk in pd.read_csv(os.path.join(RAW, 'g_assignee_disambiguated.tsv'), sep='\t',
                          low_memory=False, chunksize=100_000):
    filtered = chunk[chunk['patent_id'].astype(str).isin(valid_patent_ids)]
    asgn_chunks.append(filtered)
assignees = pd.concat(asgn_chunks, ignore_index=True)
print(f"  {assignees.shape[0]:,} rows")

print("Loading locations...")
location = pd.read_csv(os.path.join(RAW, 'g_location_disambiguated.tsv'),
                        sep='\t', low_memory=False)
print(f"  {location.shape[0]:,} rows\n")


# ── CLEAN 1: PATENTS ─────────────────────────────────────────────────────────
print("=" * 50)
print("CLEANING PATENTS")
print("=" * 50)

# Merge abstracts into patents
patents = patents.merge(
    patents_abstract[['patent_id', 'patent_abstract']],
    on='patent_id', how='left'
)

# Merge filing date from application — align types first
patents['patent_id'] = patents['patent_id'].astype(str)
application['patent_id'] = application['patent_id'].astype(str)

patents = patents.merge(
    application[['patent_id', 'filing_date']],
    on='patent_id', how='left'
)

print(f"Before cleaning: {patents.shape[0]:,} rows")

# Convert dates
patents['patent_date'] = pd.to_datetime(patents['patent_date'], errors='coerce')
patents['filing_date'] = pd.to_datetime(patents['filing_date'], errors='coerce')

# Extract year from grant date
patents['year'] = patents['patent_date'].dt.year

# Keep only utility patents (exclude design/reissue)
before = len(patents)
patents = patents[patents['patent_type'] == 'utility']
print(f"Dropped {before - len(patents):,} non-utility patents")

# Drop withdrawn patents
before = len(patents)
patents = patents[patents['withdrawn'] == 0]
print(f"Dropped {before - len(patents):,} withdrawn patents")

# Drop duplicates
before = len(patents)
patents = patents.drop_duplicates(subset='patent_id')
print(f"Dropped {before - len(patents):,} duplicate patent IDs")

# Drop rows with no title
before = len(patents)
patents = patents.dropna(subset=['patent_title'])
print(f"Dropped {before - len(patents):,} rows with missing title")

# Fill missing abstracts
patents['patent_abstract'] = patents['patent_abstract'].fillna('No abstract available')

# Select and rename final columns
clean_patents = patents[[
    'patent_id', 'patent_title', 'patent_abstract',
    'filing_date', 'patent_date', 'year'
]].rename(columns={
    'patent_title': 'title',
    'patent_abstract': 'abstract',
    'patent_date': 'grant_date'
})

print(f"After cleaning: {clean_patents.shape[0]:,} rows")
print(f"Missing values:\n{clean_patents.isnull().sum()}\n")


# ── CLEAN 2: INVENTORS ───────────────────────────────────────────────────────
print("=" * 50)
print("CLEANING INVENTORS")
print("=" * 50)

print(f"Before cleaning: {inventors.shape[0]:,} rows")

# Merge location to get country
inventors = inventors.merge(
    location[['location_id', 'disambig_country']],
    on='location_id', how='left'
)

# Combine first and last name
inventors['name'] = (
    inventors['disambig_inventor_name_first'].fillna('') + ' ' +
    inventors['disambig_inventor_name_last'].fillna('')
).str.strip()

# Drop rows with no name and no inventor_id
before = len(inventors)
inventors = inventors.dropna(subset=['inventor_id'])
print(f"Dropped {before - len(inventors):,} rows with missing inventor_id")

# Fill missing country
inventors['disambig_country'] = inventors['disambig_country'].fillna('Unknown')

# Select final columns
clean_inventors = inventors[[
    'inventor_id', 'name', 'disambig_country', 'patent_id'
]].rename(columns={'disambig_country': 'country'})

# Drop duplicates (same inventor on same patent)
before = len(clean_inventors)
clean_inventors = clean_inventors.drop_duplicates(subset=['inventor_id', 'patent_id'])
print(f"Dropped {before - len(clean_inventors):,} duplicate inventor-patent pairs")

print(f"After cleaning: {clean_inventors.shape[0]:,} rows")
print(f"Missing values:\n{clean_inventors.isnull().sum()}\n")


# ── CLEAN 3: COMPANIES (ASSIGNEES) ───────────────────────────────────────────
print("=" * 50)
print("CLEANING COMPANIES")
print("=" * 50)

print(f"Before cleaning: {assignees.shape[0]:,} rows")

# Keep only organization assignees (not individuals)
# assignee_type 2 = US Company, 3 = Foreign Company
before = len(assignees)
companies = assignees[assignees['disambig_assignee_organization'].notna()].copy()
print(f"Dropped {before - len(companies):,} rows with no organization name")

# Drop rows with no assignee_id
before = len(companies)
companies = companies.dropna(subset=['assignee_id'])
print(f"Dropped {before - len(companies):,} rows with missing assignee_id")

# Select final columns
clean_companies = companies[[
    'assignee_id', 'disambig_assignee_organization', 'patent_id'
]].rename(columns={
    'assignee_id': 'company_id',
    'disambig_assignee_organization': 'name'
})

# Drop duplicates
before = len(clean_companies)
clean_companies = clean_companies.drop_duplicates(subset=['company_id', 'patent_id'])
print(f"Dropped {before - len(clean_companies):,} duplicate company-patent pairs")

print(f"After cleaning: {clean_companies.shape[0]:,} rows")
print(f"Missing values:\n{clean_companies.isnull().sum()}\n")


# ── EXPORT CLEAN CSVs ────────────────────────────────────────────────────────
print("=" * 50)
print("EXPORTING CLEAN FILES")
print("=" * 50)

clean_patents.to_csv(os.path.join(CLEAN, 'clean_patents.csv'), index=False)
print(f"  Saved clean_patents.csv ({clean_patents.shape[0]:,} rows)")

clean_inventors.to_csv(os.path.join(CLEAN, 'clean_inventors.csv'), index=False)
print(f"  Saved clean_inventors.csv ({clean_inventors.shape[0]:,} rows)")

clean_companies.to_csv(os.path.join(CLEAN, 'clean_companies.csv'), index=False)
print(f"  Saved clean_companies.csv ({clean_companies.shape[0]:,} rows)")

print("\n" + "=" * 50)
print("  CLEANING COMPLETE")
print("=" * 50)