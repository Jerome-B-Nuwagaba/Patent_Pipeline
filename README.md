---

## Data Source

**USPTO PatentsView Granted Patent Disambiguated Data**  
https://data.uspto.gov/bulkdata/datasets/pvgpatdis

Download these files and place them in `data/raw/`:

| File | Description |
|------|-------------|
| `g_patent.tsv` | Core patent records |
| `g_patent_abstract.tsv` | Patent abstract text |
| `g_inventor_disambiguated.tsv` | Disambiguated inventor data |
| `g_assignee_disambiguated.tsv` | Company/assignee data |
| `g_location_disambiguated.tsv` | Location data for inventors |
| `g_application.tsv` | Patent application and filing dates |

---

## How to Run

### 1. Clone the repository
```bash
git clone https://github.com/Jerome-B-Nuwagaba/Patent_Pipeline.git
cd Patent_Pipeline
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Download the raw data
Download the 6 files listed above from the USPTO link and place them 
in a folder called `data/raw/` in the project root.

### 4. Run the pipeline in order
```bash
# Step 1 - Clean raw data and export CSVs to data/clean/
python scripts/clean.py

# Step 2 - Build the SQLite database
python scripts/load_db.py

# Step 3 - Run all 7 SQL queries
python scripts/analyze.py

# Step 4 - Generate all reports
python scripts/reports.py

# Step 5 - Launch the interactive dashboard
streamlit run scripts/dashboard.py
```

---

## Database Schema

| Table | Key Columns |
|-------|-------------|
| `patents` | patent_id, title, abstract, filing_date, grant_date, year |
| `inventors` | inventor_id, name, country |
| `companies` | company_id, name |
| `relationships` | patent_id, inventor_id, company_id |

---

## SQL Queries

| Query | Description |
|-------|-------------|
| Q1 | Top inventors by patent count |
| Q2 | Top companies by patent count |
| Q3 | Countries ranked by patent output |
| Q4 | Patent grants per year (trend analysis) |
| Q5 | JOIN across patents, inventors and companies |
| Q6 | CTE — prolific inventors with patents per year rate |
| Q7 | Window function ranking of inventors |

---

## Key Findings (2020–2023)

- **Total Patents Analysed:** 1,314,348
- **Top Inventor:** Tao Luo (US) — 2,179 patents
- **Top Company:** Samsung Display Co., Ltd. — 39,126 patents
- **Leading Country:** United States — 49.5% of all patents
- **Patent trend:** Gradual decline from 351,997 (2020) to 312,067 (2023)

---

## Tech Stack

| Tool | Purpose |
|------|---------|
| Python 3.13 | Pipeline scripting |
| pandas | Data cleaning and transformation |
| SQLite | Relational database storage |
| SQL | Analytical queries |
| Streamlit | Interactive dashboard |
| Plotly | Data visualizations |
| GitHub | Version control |

---

## Reports Generated

| File | Description |
|------|-------------|
| `reports/top_inventors.csv` | Top 10 inventors by patent count |
| `reports/top_companies.csv` | Top 10 companies by patent count |
| `reports/country_trends.csv` | Top 10 countries by patent share |
| `reports/yearly_trends.csv` | Patent grants per year |
| `reports/report.json` | Full summary in JSON format |