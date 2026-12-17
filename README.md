# InsightFlow AI

**Automated Data Analytics & Business Reporting**

[Try the sample](#try-the-sample) · [Run locally](#run-locally) · [Deployment checklist](RELEASE.md) · [Learning guide](GUIDE.md)

A sales manager wants to know which products drive revenue and whether a change in sales reflects incomplete data. Manually cleaning spreadsheets, rebuilding charts and copying totals into reports makes it easy to compare different sets of rows. InsightFlow AI lets an analyst review data quality, approve changes and generate a dashboard and two reports from one selection.

![Business Analysis with the synthetic retail sample](screenshots/dashboard-desktop.png)

## Try the sample

1. Launch the application and select **Try Sample Dataset**. The synthetic [retail CSV](samples/retail_sales.csv) contains 96 order lines across six months. The app calculates KPIs from those rows.
2. Open **Data Profiling** to find the missing region. In **Data Cleaning**, review the options and select **Apply Cleaning** to create a separate copy. You can reset or download that copy.
3. In **Business Analysis**, expand **Analysis settings** to choose Original or Cleaned. Use **Sales** for order metrics or **General** for a numeric measure and category. Check the field mapping.
4. Choose **Office** in the category filter and click **Run Analysis**. Compare the KPI with the category table. **Reset Filters** returns to the full selection. UTC date filters include both endpoints.
5. In **Visualizations**, switch between bars and a donut for suitable category totals, or a line and columns for the monthly trend. Scroll to the histogram and box plot to review unusual values.
6. In **Report Generation**, download the Excel workbook or self-contained HTML report. No upload, API key or paid account is needed for this walkthrough.

[Desktop visualizations](screenshots/visualizations-desktop.png) · [Mobile dashboard](screenshots/dashboard-mobile.png) · [Mobile visualizations](screenshots/visualizations-mobile.png)

## Architecture and workflow

```mermaid
flowchart TD
    A[CSV, Excel or synthetic sample] --> B[Streamlit session]
    B --> C[Pandas and NumPy profiling]
    C --> D{User selects version}
    D --> E[Original]
    D --> F[Approved cleaned copy]
    E --> G[Map columns and filter rows]
    F --> G
    G --> H[In-memory SQLite queries and Pandas summaries]
    H --> I[KPIs, tables and Plotly charts]
    H -. Optional approved aggregate summary .-> J[Gemini]
    J -. Only successful insights .-> K[Excel and offline HTML]
    I --> K
```

| Business task | How the app handles it |
|---|---|
| Check reliability | Pandas and NumPy calculate missing cells, duplicate rows, completeness and IQR outlier candidates. |
| Prepare a copy | Users control filling, deduplication, whitespace, names, data types and identifier roles. |
| Compare performance | SQLite groups mapped fields, counts distinct orders and totals revenue. Pandas calculates monthly changes and handles missing or zero baselines. |
| Explore and share | Streamlit keeps selections in session state. Plotly renders interactive charts. Openpyxl formats workbooks and the HTML export embeds charts for offline use. |

## Project structure

```text
InsightFlowAI/
├── app.py, styles.css                 Streamlit UI and session workflow
├── reader.py, profiling.py, cleaning.py
├── business_analysis.py, visualization.py
├── ai_insights.py, reporting.py
├── .streamlit/config.toml
├── samples/                           Two CSV files and one Excel workbook
├── notebooks/                         Seven learning and validation notebooks
├── tests/                             Automated unittest suite
├── screenshots/                       Desktop and mobile sample views
├── requirements.txt, requirements-notebook.txt
└── README.md, GUIDE.md, RELEASE.md, AGENTS.md, WINDOWS-VSCODE.txt, .gitignore
```

## Run locally

Use Python 3.14. Start in the folder containing `app.py` so Streamlit loads the project configuration. For a fresh checkout on Windows PowerShell run

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

On Linux with Python 3.14 installed run

```bash
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open [localhost](http://localhost:8501) and stop the server with Ctrl+C. In the existing VS Code workspace reuse the parent environment as shown in [Windows instructions](WINDOWS-VSCODE.txt). Only notebook users need `python -m pip install -r requirements-notebook.txt` in their active environment.

## Testing and validation

In an activated environment run `python -m unittest discover -s tests -v`. **78 passed, 0 failed** in the clean Python 3.14 environment. Tests use synthetic fixtures, Streamlit AppTest, Pandas cross-checks and mocked API calls. See [release evidence](RELEASE.md) for measured results and deployment steps.

## Security, privacy and limits

- Upload UTF-8 CSV, XLSX or XLS files up to 20 MB. Large workbooks can expand significantly in memory. Use small, trusted files. Legacy XLS depends on xlrd, which Pandas has marked for future removal.
- The app holds visitor data in Streamlit session state and uses an in-memory database. It has no permanent upload store or shared dataset cache. A disconnected session may remain in memory temporarily. Download work before refreshing. Reports and cleaned files can contain sensitive values.
- Fixed SQL queries run against internal field names. CSV exports guard formula-like strings, Excel exports store text literally and HTML escapes table content and embedded chart data.
- Filters operate on mapped fields. Label filters support up to 500 distinct values. Reports describe the selected rows. Profiling and cleaned file downloads cover the full chosen dataset. Outliers are review candidates.
- **Live Gemini API verification remains pending.** AI is optional and mock-tested. Leave the key unset. Enabling AI later requires configuration and user approval before sending a summary externally. Never commit secrets or private notebook outputs.

## Developer

**Mrunal Jadhav** · [GitHub](https://github.com/mrunaljadhavdm)

