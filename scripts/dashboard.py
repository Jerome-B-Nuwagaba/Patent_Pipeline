import os
import sqlite3

import pandas as pd
import plotly.express as px
import streamlit as st


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "patents.db")
MIN_YEAR = 2020
MAX_YEAR = 2023
RELATIONSHIP_SCAN_LIMIT = 500_000


st.set_page_config(
    page_title="Patent Intelligence Dashboard",
    layout="wide",
)


def get_connection():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.execute("PRAGMA busy_timeout = 30000")
    return conn


@st.cache_data(show_spinner=False)
def initialize_database():
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE INDEX IF NOT EXISTS idx_rel_inventor
                ON relationships(inventor_id);
            CREATE INDEX IF NOT EXISTS idx_rel_company
                ON relationships(company_id);
            CREATE INDEX IF NOT EXISTS idx_rel_patent
                ON relationships(patent_id);
            CREATE INDEX IF NOT EXISTS idx_patents_year
                ON patents(year);
            CREATE INDEX IF NOT EXISTS idx_inv_country
                ON inventors(country);
            """
        )


def build_country_condition(column_name, selected_countries):
    if not selected_countries:
        return "", []

    placeholders = ",".join(["?"] * len(selected_countries))
    return f"AND {column_name} IN ({placeholders})", list(selected_countries)


def build_selected_patents_cte(selected_countries):
    country_clause, country_params = build_country_condition("i.country", selected_countries)

    if selected_countries:
        cte = f"""
            WITH selected_patents AS (
                SELECT DISTINCT p.patent_id
                FROM inventors i
                JOIN relationships r ON r.inventor_id = i.inventor_id
                JOIN patents p ON p.patent_id = r.patent_id
                WHERE p.year BETWEEN ? AND ?
                {country_clause}
            )
        """
        return cte, [MIN_YEAR, MAX_YEAR] + country_params

    cte = """
        WITH selected_patents AS (
            SELECT patent_id
            FROM patents
            WHERE year BETWEEN ? AND ?
        )
    """
    return cte, [MIN_YEAR, MAX_YEAR]


def use_full_database(start_year, end_year, selected_countries):
    return (
        start_year == MIN_YEAR
        and end_year == MAX_YEAR
        and not selected_countries
    )


@st.cache_data(show_spinner=False)
def load_countries():
    query = """
        SELECT DISTINCT country
        FROM inventors
        WHERE country IS NOT NULL AND TRIM(country) <> ''
        ORDER BY country
    """
    with get_connection() as conn:
        return pd.read_sql_query(query, conn)["country"].tolist()


@st.cache_data(show_spinner=False)
def load_kpis(start_year, end_year, selected_countries):
    country_clause, country_params = build_country_condition("i.country", selected_countries)

    if use_full_database(start_year, end_year, selected_countries):
        queries = {
            "total_patents": """
                SELECT COUNT(*)
                FROM patents
            """,
            "total_inventors": """
                SELECT COUNT(*)
                FROM inventors
            """,
            "total_companies": """
                SELECT COUNT(*)
                FROM companies
            """,
        }
        top_country_query = f"""
            WITH rel_sample AS (
                SELECT patent_id, inventor_id
                FROM relationships
                LIMIT {RELATIONSHIP_SCAN_LIMIT}
            )
            SELECT i.country, COUNT(DISTINCT r.patent_id) AS patent_count
            FROM rel_sample r
            JOIN inventors i ON i.inventor_id = r.inventor_id
            WHERE i.country IS NOT NULL
              AND TRIM(i.country) <> ''
            GROUP BY i.country
            ORDER BY patent_count DESC, i.country ASC
            LIMIT 1
        """
        with get_connection() as conn:
            values = {
                key: int(
                    pd.read_sql_query(query, conn).iloc[0, 0] or 0
                )
                for key, query in queries.items()
            }
            top_country = pd.read_sql_query(top_country_query, conn)
    else:
        selected_patents_cte, cte_params = build_selected_patents_cte(selected_countries)
        year_params = [start_year, end_year]

        patents_query = f"""
            {selected_patents_cte}
            SELECT COUNT(*) FROM selected_patents
        """
        inventors_query = f"""
            {selected_patents_cte}
            SELECT COUNT(DISTINCT i.inventor_id)
            FROM selected_patents sp
            JOIN relationships r ON r.patent_id = sp.patent_id
            JOIN inventors i ON i.inventor_id = r.inventor_id
            WHERE 1 = 1
            {country_clause}
        """
        companies_query = f"""
            {selected_patents_cte}
            SELECT COUNT(DISTINCT r.company_id)
            FROM selected_patents sp
            JOIN relationships r ON r.patent_id = sp.patent_id
            WHERE r.company_id IS NOT NULL
        """
        top_country_query = f"""
            {selected_patents_cte}
            SELECT i.country, COUNT(DISTINCT sp.patent_id) AS patent_count
            FROM selected_patents sp
            JOIN relationships r ON r.patent_id = sp.patent_id
            JOIN inventors i ON i.inventor_id = r.inventor_id
            WHERE i.country IS NOT NULL
              AND TRIM(i.country) <> ''
              {country_clause}
            GROUP BY i.country
            ORDER BY patent_count DESC, i.country ASC
            LIMIT 1
        """
        with get_connection() as conn:
            values = {
                "total_patents": int(
                    pd.read_sql_query(patents_query, conn, params=year_params + cte_params[2:]).iloc[0, 0] or 0
                ),
                "total_inventors": int(
                    pd.read_sql_query(
                        inventors_query,
                        conn,
                        params=year_params + cte_params[2:] + country_params,
                    ).iloc[0, 0]
                    or 0
                ),
                "total_companies": int(
                    pd.read_sql_query(companies_query, conn, params=year_params + cte_params[2:]).iloc[0, 0]
                    or 0
                ),
            }
            top_country = pd.read_sql_query(
                top_country_query,
                conn,
                params=year_params + cte_params[2:] + country_params,
            )

    values["top_country"] = "N/A" if top_country.empty else top_country.loc[0, "country"]
    return values


@st.cache_data(show_spinner=False)
def load_yearly_grants(start_year, end_year, selected_countries):
    if selected_countries:
        country_clause, country_params = build_country_condition("i.country", selected_countries)
        query = f"""
            SELECT p.year, COUNT(DISTINCT p.patent_id) AS patent_count
            FROM inventors i
            JOIN relationships r ON r.inventor_id = i.inventor_id
            JOIN patents p ON p.patent_id = r.patent_id
            WHERE p.year BETWEEN ? AND ?
            {country_clause}
            GROUP BY p.year
            ORDER BY p.year
        """
        params = [start_year, end_year] + country_params
    else:
        query = """
            SELECT year, COUNT(*) AS patent_count
            FROM patents
            WHERE year BETWEEN ? AND ?
            GROUP BY year
            ORDER BY year
        """
        params = [start_year, end_year]

    with get_connection() as conn:
        return pd.read_sql_query(query, conn, params=params)


@st.cache_data(show_spinner=False)
def load_top_companies(start_year, end_year, selected_countries):
    if use_full_database(start_year, end_year, selected_countries):
        query = f"""
            WITH rel_sample AS (
                SELECT patent_id, company_id
                FROM relationships
                WHERE company_id IS NOT NULL
                LIMIT {RELATIONSHIP_SCAN_LIMIT}
            )
            SELECT c.name AS company, COUNT(DISTINCT r.patent_id) AS patent_count
            FROM rel_sample r
            JOIN companies c ON c.company_id = r.company_id
            WHERE c.name IS NOT NULL
              AND TRIM(c.name) <> ''
            GROUP BY c.company_id, c.name
            ORDER BY patent_count DESC, c.name ASC
            LIMIT 10
        """
        params = []
    else:
        selected_patents_cte, cte_params = build_selected_patents_cte(selected_countries)
        query = f"""
            {selected_patents_cte}
            SELECT c.name AS company, COUNT(DISTINCT sp.patent_id) AS patent_count
            FROM selected_patents sp
            JOIN relationships r ON r.patent_id = sp.patent_id
            JOIN companies c ON c.company_id = r.company_id
            WHERE c.name IS NOT NULL AND TRIM(c.name) <> ''
            GROUP BY c.company_id, c.name
            ORDER BY patent_count DESC, c.name ASC
            LIMIT 10
        """
        params = [start_year, end_year] + cte_params[2:]

    with get_connection() as conn:
        return pd.read_sql_query(query, conn, params=params)


@st.cache_data(show_spinner=False)
def load_top_inventors(start_year, end_year, selected_countries):
    country_clause, country_params = build_country_condition("i.country", selected_countries)

    if use_full_database(start_year, end_year, selected_countries):
        query = f"""
            WITH rel_sample AS (
                SELECT patent_id, inventor_id
                FROM relationships
                LIMIT {RELATIONSHIP_SCAN_LIMIT}
            )
            SELECT i.name AS inventor, COUNT(DISTINCT r.patent_id) AS patent_count
            FROM rel_sample r
            JOIN inventors i ON i.inventor_id = r.inventor_id
            WHERE i.name IS NOT NULL
              AND TRIM(i.name) <> ''
            GROUP BY i.inventor_id, i.name
            ORDER BY patent_count DESC, i.name ASC
            LIMIT 10
        """
        params = []
    else:
        query = f"""
            SELECT i.name AS inventor, COUNT(DISTINCT p.patent_id) AS patent_count
            FROM patents p
            JOIN relationships r ON r.patent_id = p.patent_id
            JOIN inventors i ON i.inventor_id = r.inventor_id
            WHERE p.year BETWEEN ? AND ?
              AND i.name IS NOT NULL
              AND TRIM(i.name) <> ''
              {country_clause}
            GROUP BY i.inventor_id, i.name
            ORDER BY patent_count DESC, i.name ASC
            LIMIT 10
        """
        params = [start_year, end_year] + country_params

    with get_connection() as conn:
        return pd.read_sql_query(query, conn, params=params)


@st.cache_data(show_spinner=False)
def load_top_countries(start_year, end_year, selected_countries):
    country_clause, country_params = build_country_condition("i.country", selected_countries)

    if use_full_database(start_year, end_year, selected_countries):
        query = f"""
            WITH rel_sample AS (
                SELECT patent_id, inventor_id
                FROM relationships
                LIMIT {RELATIONSHIP_SCAN_LIMIT}
            )
            SELECT i.country, COUNT(DISTINCT r.patent_id) AS patent_count
            FROM rel_sample r
            JOIN inventors i ON i.inventor_id = r.inventor_id
            WHERE i.country IS NOT NULL
              AND TRIM(i.country) <> ''
            GROUP BY i.country
            ORDER BY patent_count DESC, i.country ASC
            LIMIT 10
        """
        params = []
    else:
        query = f"""
            SELECT i.country, COUNT(DISTINCT p.patent_id) AS patent_count
            FROM patents p
            JOIN relationships r ON r.patent_id = p.patent_id
            JOIN inventors i ON i.inventor_id = r.inventor_id
            WHERE p.year BETWEEN ? AND ?
              AND i.country IS NOT NULL
              AND TRIM(i.country) <> ''
              {country_clause}
            GROUP BY i.country
            ORDER BY patent_count DESC, i.country ASC
            LIMIT 10
        """
        params = [start_year, end_year] + country_params

    with get_connection() as conn:
        return pd.read_sql_query(query, conn, params=params)


@st.cache_data(show_spinner=False)
def load_patent_sample(start_year, end_year, selected_countries, search_text):
    search_clause = ""
    search_params = []

    if search_text:
        search_clause = "AND (p.patent_id LIKE ? OR p.title LIKE ?)"
        search_pattern = f"%{search_text}%"
        search_params = [search_pattern, search_pattern]

    if selected_countries:
        country_clause, country_params = build_country_condition("i.country", selected_countries)
        query = f"""
            SELECT DISTINCT p.patent_id, p.title, p.year, p.grant_date
            FROM inventors i
            JOIN relationships r ON r.inventor_id = i.inventor_id
            JOIN patents p ON p.patent_id = r.patent_id
            WHERE p.year BETWEEN ? AND ?
            {country_clause}
            {search_clause}
            ORDER BY p.year DESC, p.grant_date DESC, p.patent_id ASC
            LIMIT 50
        """
        params = [start_year, end_year] + country_params + search_params
    else:
        query = f"""
            SELECT p.patent_id, p.title, p.year, p.grant_date
            FROM patents p
            WHERE p.year BETWEEN ? AND ?
            {search_clause}
            ORDER BY p.year DESC, p.grant_date DESC, p.patent_id ASC
            LIMIT 50
        """
        params = [start_year, end_year] + search_params

    with get_connection() as conn:
        return pd.read_sql_query(query, conn, params=params)


def apply_clean_layout(fig):
    fig.update_layout(
        template="plotly_white",
        title_x=0.02,
        margin=dict(l=20, r=20, t=70, b=40),
        hovermode="closest",
    )
    return fig


st.title("Patent Intelligence Dashboard")
st.write(
    "Explore patent grants, leading companies, prolific inventors, and country-level activity "
    "from the SQLite patent database."
)

if not os.path.exists(DB_PATH):
    st.error(f"Database not found at {DB_PATH}")
    st.stop()

initialize_database()
countries = load_countries()

with st.sidebar:
    st.header("Filters")
    year_range = st.slider(
        "Year range",
        min_value=MIN_YEAR,
        max_value=MAX_YEAR,
        value=(MIN_YEAR, MAX_YEAR),
        step=1,
    )
    selected_countries = st.multiselect(
        "Country",
        options=countries,
        default=[],
        help="Leave empty to include all countries.",
    )

start_year, end_year = year_range
selected_countries = tuple(selected_countries)
search_text = st.text_input("Search patents", placeholder="Search by patent ID or title")

with st.spinner("Loading dashboard data..."):
    kpis = load_kpis(start_year, end_year, selected_countries)
    yearly_grants = load_yearly_grants(start_year, end_year, selected_countries)
    top_companies = load_top_companies(start_year, end_year, selected_countries)
    top_inventors = load_top_inventors(start_year, end_year, selected_countries)
    top_countries = load_top_countries(start_year, end_year, selected_countries)
    patent_sample = load_patent_sample(
        start_year,
        end_year,
        selected_countries,
        search_text.strip(),
    )

    kpi_cols = st.columns(4)
    kpi_cols[0].metric("Total patents", f"{kpis['total_patents']:,}")
    kpi_cols[1].metric("Total unique inventors", f"{kpis['total_inventors']:,}")
    kpi_cols[2].metric("Total unique companies", f"{kpis['total_companies']:,}")
    kpi_cols[3].metric("Top country", kpis["top_country"])

    st.divider()

    if yearly_grants.empty:
        st.info("No patent records match the selected filters.")
    else:
        yearly_fig = px.bar(
            yearly_grants,
            x="year",
            y="patent_count",
            title="Patent Grants per Year",
            labels={"year": "Grant Year", "patent_count": "Number of Patents"},
            text_auto=".2s",
        )
        yearly_fig.update_xaxes(dtick=1)
        st.plotly_chart(apply_clean_layout(yearly_fig), width="stretch")

    chart_col_1, chart_col_2 = st.columns(2)

    with chart_col_1:
        if top_companies.empty:
            st.info("No company data matches the selected filters.")
        else:
            company_fig = px.bar(
                top_companies.sort_values("patent_count"),
                x="patent_count",
                y="company",
                orientation="h",
                title="Top 10 Companies by Patent Count",
                labels={"company": "Company", "patent_count": "Number of Patents"},
                text="patent_count",
            )
            st.plotly_chart(apply_clean_layout(company_fig), width="stretch")

    with chart_col_2:
        if top_inventors.empty:
            st.info("No inventor data matches the selected filters.")
        else:
            inventor_fig = px.bar(
                top_inventors.sort_values("patent_count"),
                x="patent_count",
                y="inventor",
                orientation="h",
                title="Top 10 Inventors by Patent Count",
                labels={"inventor": "Inventor", "patent_count": "Number of Patents"},
                text="patent_count",
            )
            st.plotly_chart(apply_clean_layout(inventor_fig), width="stretch")

    if top_countries.empty:
        st.info("No country data matches the selected filters.")
    else:
        country_fig = px.pie(
            top_countries,
            names="country",
            values="patent_count",
            title="Top 10 Countries by Patent Share",
            labels={"country": "Country", "patent_count": "Number of Patents"},
            hole=0.35,
        )
        country_fig.update_traces(textposition="inside", textinfo="percent+label")
        st.plotly_chart(apply_clean_layout(country_fig), width="stretch")

    st.divider()
    st.subheader("Patent Sample")
    st.dataframe(
        patent_sample,
        width="stretch",
        hide_index=True,
        column_config={
            "patent_id": "Patent ID",
            "title": "Title",
            "year": "Year",
            "grant_date": "Grant Date",
        },
    )
