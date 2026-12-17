# InsightFlow AI

**Automated Data Analytics & Business Reporting**

[![Live Demo](https://img.shields.io/badge/Live_Demo-Streamlit-2563EB)](https://insightflow-bi.streamlit.app/)
![Python](https://img.shields.io/badge/Python-3.14-3776AB)
![SQL](https://img.shields.io/badge/Database-SQLite-003B57)
![Tests](https://img.shields.io/badge/Tests-78_Passed-16A34A)

**[Launch Live Application](https://insightflow-bi.streamlit.app/)**

[Try the sample](#try-the-sample) · [Features](#key-features) · [Run locally](#run-locally) · [Learning guide](GUIDE.md)

## Project Overview

InsightFlow AI is an end-to-end data analytics application that transforms CSV and Excel datasets into interactive dashboards, statistical insights and downloadable business reports.

The application simplifies repetitive analytical tasks by combining data profiling, user-controlled cleaning, SQL-based business analysis, visualization and automated reporting in a single workspace.

## Business Problem

Businesses frequently spend time manually cleaning spreadsheets, calculating KPIs, identifying unusual values and preparing reports. This process can introduce inconsistencies and repetitive work.

InsightFlow AI provides a centralized analytics workspace that helps users review data quality, perform analysis and generate reports from consistent analytical results.

## Application Preview

![Business Analysis Dashboard](screenshots/dashboard-desktop.png)

![Interactive Visualizations](screenshots/visualizations-desktop.png)

[Mobile Dashboard](screenshots/dashboard-mobile.png) · [Mobile Visualizations](screenshots/visualizations-mobile.png)

## Key Features

| Feature | Description |
|---|---|
| Data Ingestion | Upload CSV, XLSX and XLS files up to 20 MB |
| Data Profiling | Identify missing values, duplicates, column types and completeness |
| Data Cleaning | Apply approved transformations while preserving original data |
| Statistical Analysis | Calculate descriptive statistics, quartiles and IQR outliers |
| SQL Analytics | Calculate business KPIs using in-memory SQLite |
| Interactive Filters | Explore mapped categories, regions, products and date ranges |
| Data Visualization | Interactive bar, line, donut, histogram and box plots |
| Automated Reporting | Download Excel workbooks and offline HTML reports |
| AI Insights | Optional Gemini integration, disabled in the public deployment |
| Sample Dataset | Explore the application without uploading personal data |

## Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.14 | Application development and automation |
| Pandas | Data cleaning and analysis |
| NumPy | Numerical and statistical operations |
| SQLite | SQL-based business analytics |
| Plotly | Interactive visualizations |
| Streamlit | Web application interface |
| Openpyxl | Excel processing and reporting |
| Jupyter Notebook | Analytical development and validation |
| unittest | Automated testing |
| Git and GitHub | Version control and source code management |
| Streamlit Community Cloud | Live website hosting |

## Architecture and Workflow

```mermaid
flowchart TD
    A[CSV, Excel or synthetic sample] --> B[Streamlit session]
    B --> C[Pandas and NumPy profiling]
    C --> D{Select data version}
    D --> E[Original data]
    D --> F[Approved cleaned copy]
    E --> G[Column mapping and filters]
    F --> G
    G --> H[SQLite queries and Pandas summaries]
    H --> I[Business KPIs and tables]
    I --> J[Interactive Plotly dashboards]
    J --> K[Excel and HTML reports]
    H -. Optional aggregate summary .-> L[Gemini - Disabled]
    L -. Successful insights only .-> K
```

## Try the Sample

1. Open the [live application](https://insightflow-bi.streamlit.app/).
2. Select **Try Sample Dataset** to load 96 synthetic retail order lines across six months.
3. Open **Data Profiling** to review data quality.
4. Open **Data Cleaning**, select the required operations and apply approved changes.
5. Open **Business Analysis**, select Sales or General analysis and review column mappings.
6. Apply available filters and click **Run Analysis**.
7. Explore interactive charts in **Visualizations**.
8. Download Excel and HTML reports from **Report Generation**.

No API key or paid account is required for the core analytics workflow.

### Sample Dataset Results

The following results are calculated using the original synthetic retail dataset without filters.

| Business KPI | Value |
|---|---:|
| Dataset rows | 96 |
| Total revenue | 282,356.20 |
| Distinct orders | 80 |
| Total quantity | 202 |
| Average order value | 3,529.45 |

These values are specific to the included demonstration dataset. Results change dynamically when users upload, clean or filter data.

## Project Structure

```text
InsightFlowAI/
├── .streamlit/
│   └── config.toml
├── notebooks/
├── samples/
├── screenshots/
├── tests/
├── app.py
├── reader.py
├── profiling.py
├── cleaning.py
├── business_analysis.py
├── visualization.py
├── ai_insights.py
├── reporting.py
├── styles.css
├── requirements.txt
├── requirements-notebook.txt
├── .gitignore
├── README.md
├── GUIDE.md
├── RELEASE.md
├── AGENTS.md
└── WINDOWS-VSCODE.txt
```

## Run Locally

### 1. Clone the repository

```bash
git clone https://github.com/mrunaljadhavdm/InsightFlowAI.git
cd InsightFlowAI
```

### 2. Create a virtual environment

Use Python 3.14.

**Windows PowerShell**

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

**Linux**

```bash
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open http://localhost:8501 in your browser.

For notebook development, install the separate notebook dependencies:

```bash
python -m pip install -r requirements-notebook.txt
```

## Testing and Validation

Run the automated test suite:

```bash
python -m unittest discover -s tests -v
```

The production preparation test run reported:

- 78 automated tests passed.
- 0 failed tests.
- Clean environment installation completed.
- Desktop and mobile viewport testing completed.
- Application startup without Gemini verified.

Live deployment checks also covered Excel ingestion, data profiling, statistical calculations, business KPIs, combined filters and Excel and HTML report consistency.

See [RELEASE.md](RELEASE.md) for release evidence and deployment instructions.

## Security and Privacy

- API credentials are retrieved through environment variables and are not intentionally stored in source code.
- Environment files, secret files and virtual environments are excluded through `.gitignore`.
- Uploaded datasets are held in Streamlit session state.
- SQLite analysis uses an in-memory database.
- Original datasets are preserved during approved cleaning operations.
- CSV and Excel exports include formula injection protections.
- HTML reports escape untrusted table content.
- Users should avoid uploading confidential or personal datasets to the public demonstration.

## Current Limitations

- Uploaded files are limited to 20 MB.
- Large Excel workbooks may require substantial memory.
- Session data may be lost when a browser session ends.
- Label filters support up to 500 distinct values.
- Legacy XLS support depends on xlrd.
- Outliers are identified for review rather than automatically removed.
- Gemini integration is implemented and mock-tested but intentionally disabled in the public deployment to avoid potential API costs and credential exposure. Live API verification remains pending.

The core analytics and reporting functionality operates independently of Gemini.

## Deployment

The application is published through GitHub and deployed using Streamlit Community Cloud.

- **Live Application:** https://insightflow-bi.streamlit.app/
- **GitHub Repository:** https://github.com/mrunaljadhavdm/InsightFlowAI
- **Deployment Guide:** [RELEASE.md](RELEASE.md)
- **Project Learning Guide:** [GUIDE.md](GUIDE.md)

## Developer

**Mrunal Jadhav**

Data Analytics | SQL | Python | Excel | Power BI

[GitHub Profile](https://github.com/mrunaljadhavdm)
