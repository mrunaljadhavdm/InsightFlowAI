# InsightFlow AI

Inspect a spreadsheet, clean a copy, analyze either version and download Excel and offline HTML reports.

## Run on Windows

From the VS Code workspace containing both InsightFlowAI and the existing Python 3.14 .venv, use PowerShell. The install step is only needed when dependencies change.

```powershell
Set-Location InsightFlowAI
..\.venv\Scripts\python.exe -m pip install -r requirements-notebook.txt
..\.venv\Scripts\python.exe -m unittest discover -s tests -v
..\.venv\Scripts\python.exe -m streamlit run app.py
```

Open http://localhost:8501 if the browser does not open automatically. Press Ctrl+C in PowerShell to stop. For subsequent runs use just the last command from the same folder.

## Phase 8A.1 · Try the interactive workspace

On Home, select **Try Sample Dataset** to open the Sales dashboard with [synthetic retail orders](samples/retail_sales.csv). The sample contains 96 order lines across six months, including multi-item orders, a missing region and a bulk purchase. It runs through the same CSV reader, SQL queries, quality checks and chart functions as uploaded data. No dashboard result is stored in the sample. Replacing an active file with the sample requires confirmation.

### Using your own data

1. Select **Upload Dataset**. Drop a CSV, XLSX or XLS file onto the upload area. Check the file name, size and preview. Choose 10, 25 or 50 preview rows.
2. Check **Data Profiling**. Completeness is the share of filled cells. Duplicate counts exclude the first copy. Outlier counts represent flagged cells. Review column roles before treating identifiers as numbers.
3. In **Data Cleaning**, choose transformations, review duplicate removal and select **Apply Cleaning**. Compare the preview and change column. A change in completeness is measured in percentage points. The uploaded file stays intact.
4. In **Business Analysis**, open **Analysis settings** to choose original or cleaned data and General or Sales. Expand **Column mapping**. General compares a measure across categories. Map Region and Date for optional filters in either mode. Sales also supports Product.
5. Filter on either dashboard and select **Run Analysis**. Multiple selections within one field match any of those values. Different fields must all match. Both date endpoints are included in UTC. A blank date range includes undated rows. An unfinished range or empty result blocks exports. **Reset Filters** reruns the current mapping on all rows.
6. Use **Bars** for precise comparisons or **Donut** for shares of 2–8 nonnegative category totals with at least two positive values. Compare monthly revenue with a line or columns. Open **Chart display** to change heights and bar labels. Hover for full labels, drag to zoom on axes or use the camera to download a PNG. **Report Generation** exports the same filtered results and the offline HTML includes chart settings.

See [the filter notebook](notebooks/07_dashboard_filters.ipynb) for the Pandas and SQL cross-check. [Desktop](screenshots/dashboard-desktop.png) and [mobile](screenshots/visualizations-mobile.png) examples use the synthetic sample.

To replace the current file, open **Replace or reset dataset** in Data Upload and choose another file. Download your work first. A valid new file starts a new session analysis. An unreadable replacement keeps the previous dataset. To remove it explicitly, select **Reset dataset** and then **Confirm reset**. **Reset to Original Data** in Data Cleaning keeps the source file.

### How it works

| Business need | Input and function | Output |
|---|---|---|
| Demonstrate the product without customer data | `switch_source` loads the synthetic CSV in memory. The sample starts with Sales mappings. | Live KPIs and charts from the local workflow |
| Compare a segment fairly | `filter_rows` uses Pandas `isin` to select matching rows before SQLite runs. | KPIs, tables, chart values and report statistics for the same rows |
| Keep exported results understandable | `report_tables` records selections in Dataset Overview. Report quality and descriptive statistics use the selected rows. | Filter details, row count and matching totals in both formats |
| Explore a chart without changing totals | Plotly adjusts chart height and label visibility. Streamlit stores settings during navigation. | Interactive figures and a consistent offline HTML export |

Data Profiling, Data Cleaning and the cleaned CSV/XLSX downloads still describe the full dataset version. The cleaning history describes the operations applied before filtering. When an order spans multiple categories, filtered order value includes only matching lines. Filters are available on mapped category, product and region fields with at most 500 distinct labels. The session is temporary. The workflow indicator shows the current stage, not proof of a saved download.

The Streamlit theme lives in `.streamlit/config.toml` and the small layout overrides live in `styles.css`. Native controls are used throughout. Gemini remains optional and live verification is on hold.

### Five interview questions

1. **Why offer a sample dataset?** It lets someone verify the complete workflow using realistic, synthetic orders without sharing private data.
2. **Why filter before aggregation?** It ensures the SQL totals, distinct counts and charts describe the same records.
3. **What happens when I select two regions and one category?** Records from either selected region qualify only if they also match the category.
4. **How do you avoid stale results?** A change to the dataset, mappings or filters clears the old analysis and downloads until the next run.
5. **How do you verify an interactive report?** I compare the selected Pandas rows with SQL results, plotted values and the downloaded workbook and HTML.

## Phase 8A · Workspace guide

The sidebar keeps upload, analysis and reporting tasks separate so an analyst can review a chart and return to the same figures without uploading the file again. On a narrow screen, use the control at the top left to open the sidebar.

| Section | What to do | What you get |
|---|---|---|
| Home | Select **Upload Dataset** or **Try Sample Dataset** | Live navigation, workflow progress and the technology stack |
| Data Upload | Choose a CSV or Excel file and an Excel worksheet when applicable | Original dimensions, preview and inferred data types |
| Data Profiling | Check completeness, duplicates, column roles and outliers | A quality review of the original data |
| Data Cleaning | Choose treatments and approve any duplicate removal | An optional cleaned copy, comparison, history and row-level downloads |
| Business Analysis | Choose Original or Cleaned, select General or Sales, map fields and run | KPI cards, tables and the SQL query viewer |
| Visualizations | Explore charts supported by the mappings | Comparisons, trends and distributions |
| AI Insights | Review availability and optionally expand the JSON summary | Optional explanations with the existing approval controls |
| Report Generation | Select the Excel or HTML download card | A report for the active analysis |

### How the interface keeps results current

- Streamlit's sidebar radio controls the active tab. The `navigate` function changes the section while the widgets stay mounted. The sidebar shows the file, sheet when applicable, dimensions and data version for the current view.
- `st.session_state` holds the parsed original, applied copy and last SQL results for the current browser session. Navigation reuses these results. Reloading the page or disconnecting the session can clear them. Download your work before leaving.
- `clear_analysis` discards results and insights when the selection changes. Replacing a file, changing a sheet or resetting cleaning clears dependent state. Run analysis again after changes. The report buttons appear only for a current result.
- `style_chart` gives Plotly figures a shared palette. Streamlit columns stack on narrow screens. Very wide data tables can scroll horizontally. The pinned Streamlit version supports the tab controls and sidebar styling.
- The AI section is optional. Live Gemini verification remains on hold. Upload, cleaning, analysis, charts and reports work without a key. No notebook changes or new packages are needed for this interface.

## Requirements and architecture

Use one file at a time, up to 20 MB. Accept comma-separated UTF-8 CSV, XLSX and XLS. Let the user choose an Excel worksheet. Reject unreadable input with a message. Show total data rows, total columns, up to ten preview rows and the inferred type of each column.

- `app.py` builds the Streamlit page. It passes the uploaded file and the choose_sheet function to the reader. Streamlit reruns the page when the selection changes.
- `reader.py` contains read_dataset. It checks for empty input, rewinds the file and selects a parser by extension. Pandas reads CSV directly. For Excel, openpyxl reads XLSX and xlrd reads XLS. The reader calls choose_sheet with the worksheet names and loads only the selected sheet.
- The returned DataFrame is a table in memory. Its shape gives both counts, head(10) takes the preview and dtypes reports the column types. No database, shared cache, API key or AI service is required. The app does not save uploaded files.
- `.streamlit/config.toml` sets the upload limit and accent color and disables built-in table exports so downloads use the protected writers. Start Streamlit from the folder containing app.py so it loads these settings.
- `requirements.txt` pins direct dependencies. `tests/test_reader.py` checks sample values, worksheet selection, duplicate rows, missing cells and invalid inputs.

## Verify with the samples

Upload samples/sales.csv. Expect three rows and three columns. West has 75.25 in Revenue. The Sales worksheet in samples/sales.xlsx should match. Switch to Inventory for two rows and two columns named Product and Stock.

## Interpretation and limits

The first row is the header and is excluded from counts. Counts describe the parsed table. Pandas skips blank CSV lines, may rename duplicate headers and may interpret leading zeros as numeric formatting. Empty cells count as missing and literal NA stays text. Types such as int64, float64 and str indicate whole numbers, decimal numbers and text. They are estimates, especially for identifiers. Excel formulas use saved results. Large compressed worksheets may need considerable RAM. Use trusted files locally.

## Explore Phase 2

Open notebooks/01_data_profiling.ipynb in VS Code with the Python and Jupyter extensions. Select the workspace .venv kernel and choose Run All. The final cell compares the worked example with profiling.py. tests/test_profiling.py checks the calculations and Streamlit uploads.

Completeness divides filled cells by total cells. Missing percentages use the row count. Unique counts skip missing cells. Duplicate rows match across all columns, including missing cells in the same positions. Only later copies are listed. Row numbers start at one in the parsed table.

Empty columns have unknown roles. Text dates require at least 80% of filled entries to parse as numeric calendar dates with slash or dash separators and a four-digit year. Native dates also qualify. Ambiguous dates and numeric identifiers need human review.

Numerical summaries include repeated records and skip missing cells. The interquartile range (IQR) spans the middle half of the values. Fences extend 1.5 IQR below Q1 and above Q3. Values outside are flagged, never removed. Small samples and skewed data can give misleading flags. Sample standard deviation is undefined for one observation.

Legacy XLS works with the pinned versions. Pandas has deprecated the xlrd engine. Recheck XLS support before upgrading Pandas.

## Phase 3 walkthrough

Open `notebooks/02_data_cleaning.ipynb` with the same workspace kernel. Run All compares a worked synthetic example with the functions in `cleaning.py`. The checks cover values, types, original data, completeness, roles and outlier flags.

1. Upload a table. Under **Review column roles**, check the suggestions in the column profile. Leave them in place to confirm them on application or choose columns to reclassify. Headers ending in a separate ID or identifier token and common names such as ProductID are read as text. Identifiers skip statistics, trimming, conversion and filling. You can explicitly remove rows with missing identifiers. Change a mistaken role to unlock other edits.
2. Under **Data Cleaning**, review affected positions. Select columns for individual changes. Standardizing names lowercases headers and replaces separators with underscores. Empty results and collisions block the plan.
3. **Remove rows** drops a row from the copy if any selected removal column is missing. Remaining values can be trimmed at both ends and converted to text, number or date. Conversion errors block application. Use unambiguous dates such as 2026-01-31. Conversion updates the cleaned role.
4. Fill missing values after conversion. Mean and median require numerical data. Mode uses the most frequent value and requires a unique winner. A custom value must fit the column type. Select Text first for a text label in a numeric column.
5. Review duplicates after these edits. The optional checkbox removes later copies only. Changing the plan requires reviewing duplicates again. Outliers are flagged for inspection.
6. Choose **Apply Cleaning** to confirm roles and create a result. Compare both profiles and review the history. Every application starts from the original, so keep earlier selections enabled if they should remain in the next result. **Reset to Original Data**, a different upload or a worksheet change clears the session history and result.

### Export and limits

Download CSV or Excel from the cleaned preview. The CSV writer quotes fields and prefixes formula-like text with an apostrophe, including headers. The apostrophe can be visible in other readers. Excel writes text as literal string cells. Prefer Excel for text IDs because spreadsheet programs can reinterpret CSV digits. Original workbook formatting, formulas and other sheets are omitted.

Header detection is a heuristic. Leading zeros lost during parsing of an unrecognized column or present only in Excel display formatting cannot be recovered by changing roles later. Whitespace-only text can become an empty string on trimming. Pandas distinguishes empty strings from nulls in memory. Very large exports may be slow or exceed Excel limits. The Excel writer can use temporary worksheet files during export.

`tests/test_cleaning.py` covers the transformations, protected exports and Streamlit interactions with synthetic inputs.

## Phase 4 walkthrough

Open [03_business_analysis.ipynb](notebooks/03_business_analysis.ipynb) in VS Code. Use the workspace Python kernel and choose **Run All**. The worked example calculates sales metrics in SQLite, checks them independently in Pandas, then compares them with the functions Streamlit calls.

1. Upload a file. For a quick example, use `samples/sales.csv`. Cleaning is optional.
2. Under **Business Analysis**, turn on **Show analysis options**. Choose **Original** or, after applying a cleaning plan, **Cleaned**. Changed plans must be applied again before using the cleaned copy.
3. For **General**, map Measure to Units and Category to Region. This also works for questions such as average delivery time by branch. Map only Category to count records per group.
4. For **Sales**, map Revenue to Revenue, Quantity to Units and Region to Region. Leave the other fields blank. **Run Analysis** should return 150.75 revenue, 10 units and three regional totals. The sample has no order IDs, so it cannot tell you how many orders were placed.
5. Open **SQL query viewer** to see the exact queries used. Run again after changing the source, mode or mappings.

### How the features work

| Business question | Input and calculation | Output | Interview prompt |
|---|---|---|---|
| Which version should I report on? | Streamlit selects the original or applied copy. Pandas copies only mapped columns into fixed field names. | A temporary table for the selected version | How could duplicates affect revenue? |
| How much did we sell? | SQLite SUM adds line revenue or quantity. COUNT DISTINCT counts nonblank order IDs. | Up to three KPI cards | Why can a row count overstate orders? |
| How much does an order bring in? | WHERE keeps lines with both a valid amount and ID. CASE WHEN divides their revenue by their distinct order count only if positive. | Average order value or N/A | Why does averaging line amounts give a different answer? |
| Which categories and regions contribute most? | GROUP BY combines lines with the same label. SUM totals their revenue. | Separate tables sorted by revenue | Why group before sorting? |
| Which five products lead sales? | Group by product, order by total revenue descending and product name ascending, then LIMIT 5. | Up to five named products | How do you handle ties? |
| Is monthly revenue growing? | Pandas creates year-month labels. SQLite sums revenue per month. Pandas shift brings the previous total beside the current one. | Monthly totals and percentage change | What happens when the previous month was zero? |
| How do teams compare on a non-sales measure? | SQL COUNT, SUM, AVG, MIN and MAX summarize valid numbers. A category adds counts, totals and averages per group. | Overall cards and comparison tables | Which fields should be excluded from averages? |
| How can another analyst check the calculation? | Streamlit shows the predefined SELECT statements executed for this run. The notebook checks SQL against Pandas. | Read-only SQL and repeatable checks | Why keep user headers out of SQL? |

### Reading the results

- Use one currency and one row per order line. A repeated whole-order total inflates revenue. Review duplicates first. Protected identifiers cannot be selected as measures.
- The notebook has eight lines and seven distinct orders. Revenue is 325, total quantity is 19 and average order value is 325 / 7, approximately 46.43. The two lines for order A count as one order. An invalid date leaves 15 in overall revenue but outside the monthly table.
- Month-over-month change is (current revenue / previous revenue − 1) × 100. January 100 to February 120 gives 20% growth. The first month, a gap in calendar months or a zero previous total leaves the change blank. Dates with time zones use UTC. Prefer unambiguous dates such as 2026-02-28.
- Invalid numbers and infinite values are excluded from numerical calculations. Use plain numbers without currency symbols or thousands separators. Blank labels can appear as a separate category or region. Unnamed products are excluded from ranking. Missing IDs do not count as orders. A line missing an ID can still contribute to total revenue.
- The analysis uses floating-point arithmetic and rounds monetary cards to two decimal places. It does not convert currencies or determine whether a measure makes business sense. Check the mappings and units before interpreting results.

### SQLite and MySQL

SQLite runs inside Python through its built-in `sqlite3` module. Here, `business_analysis.py` opens an in-memory database, loads mapped columns with Pandas, runs fixed queries and closes the connection. Closing it discards the table. A large upload and its analysis copy both use local memory.

MySQL runs as a separate database server. It is useful when several applications or people need shared, persistent tables, user accounts and access controls. This single-file workflow needs no MySQL installation, server credentials or extra packages.

### Five interview questions

1. **How do you count orders when an order has several products?** I use COUNT(DISTINCT order_id). Each nonblank ID counts once.
2. **How do you calculate average order value?** I divide revenue by distinct orders using lines with both fields. For example, two orders worth 40 and 60 average 50.
3. **How did you validate SQL with Pandas?** I grouped the same rows in Pandas, summed the values and compared the sorted results with SQL using assertions.
4. **Why did you choose SQLite?** Python includes it. I can query one uploaded dataset in memory and discard the table when the analysis finishes.
5. **Why can the monthly report sum to less than total revenue?** A sale with a missing or invalid date still has revenue, but I cannot assign it to a month.

## Phase 5 · Basic data visualization

Open [04_data_visualization.ipynb](notebooks/04_data_visualization.ipynb) with the existing workspace kernel and select **Run All**. The synthetic example includes dates, products, regions, categories and an unusually large sale. It demonstrates all five chart types. Use a notebook viewer that supports interactive Plotly output.

In Streamlit, open **Business Analysis**, choose **Original** or **Cleaned**, select your mappings and click **Run Analysis**. Open **Visualizations** from the sidebar. Hover for values and return to the analysis tables to check exact totals.

For a quick check, upload `samples/sales.csv` and map Revenue and Region in Sales mode. The West bar should be highest at 75.25. The file has only three records and no dates or product names, so it cannot produce every chart.

### Choosing and explaining a chart

| Chart and business question | Input and Python code | How to read the result |
|---|---|---|
| Bar chart · Which category or region contributes most? | Map Revenue and Category or Region. `px.bar` puts each SQL group on the x-axis and its revenue sum on the y-axis. | Compare bar heights from zero. A higher total could reflect more units, higher prices or both. |
| Line chart · When did sales rise or fall? | Map Date and Revenue. Pandas inserts empty months between observed dates. `px.line` connects the monthly totals with markers. | A rising segment means higher revenue. A break indicates missing data. Check whether the latest month is complete. |
| Horizontal bars · Which products lead sales? | Map Product and Revenue. `px.bar` uses horizontal bars and reverses the product axis to put the highest SQL total first. | Compare lengths. The chart ranks up to five products by revenue. Profit would require costs too. |
| Histogram · Which transaction sizes are common? | `px.histogram` takes individual valid numbers and groups them into ranges in the browser. | Height counts rows within a range. A tall bar means many observations in that interval. |
| Box plot · Which transactions deserve review? | `px.box` takes the same numbers and shows the median, middle half, whiskers and potential outliers. | A wider box means a larger spread in the middle half. Investigate isolated points before deciding whether they are errors. |

### Data flow and limits

- `business_analysis.py` returns the Phase 4 result tables and the validated rows used by SQL. `visualization.py` creates figures from them. `app.py` displays the figures using Streamlit. Changing the dataset or mappings requires another **Run Analysis**.
- In General mode, Category alone gives row counts. With a Measure, bars compare totals. The histogram and box plot use the Measure. In Sales mode they use Revenue first, falling back to Quantity if Revenue cannot produce a distribution.
- The line needs at least two observed months. The histogram needs two distinct valid numbers. The box plot also requires at least four valid rows. These are display choices. Small samples still need careful interpretation.
- Missing groups appear as **(Missing)**. Groups without usable totals are omitted from total charts. Many categories can crowd the labels. Use the table or hover for detail.
- Plotly calculates histogram intervals and box statistics in the browser. Quartile conventions can differ on small samples. Use the Phase 2 Pandas profile for exact IQR flags. Charts do not remove or change records.
- `tests/test_visualization.py` checks plotted data against SQL and Pandas, gaps, invalid inputs and original versus cleaned Streamlit results.

### Five visualization interview questions

1. **When would you use a bar chart instead of a line chart?** I use bars for separate groups like regions and lines for ordered observations like monthly sales.
2. **Why use horizontal bars for product rankings?** Long product names are easier to read, and sorting puts the best performers first.
3. **How does a histogram differ from a bar chart?** A histogram counts numbers in ranges. A bar chart compares values across named groups.
4. **What does a box plot tell you?** It shows the median, the spread of the middle half and possible outliers. I check unusual records before taking action.
5. **How did you verify chart accuracy?** I compared plotted labels and values with SQL totals and independent Pandas calculations. For distributions, I checked the individual observations passed to Plotly.

## Phase 6 · Optional AI business insights

The goal is to turn existing results into a brief a manager can review. Start with [05_ai_insights.ipynb](notebooks/05_ai_insights.ipynb). Run All uses synthetic examples and simulated responses. It makes no external calls and needs no API key. The app has no simulated fallback.

### How it works

| Step | Input and code | Result | Interview prompt |
|---|---|---|---|
| Prepare evidence | Pandas and SQLite supply existing General or Sales tables. `quality` counts missing cells, duplicate rows and potential outlier cells for the selected original or cleaned data. | Local business and quality facts | Who calculates revenue? |
| Build JSON | `build_summary` selects known aggregates. JSON is a text format of named values, such as `{"rows": 12}`. | A preview with up to six observed months and five rows per ranked table | Why omit the spreadsheet? |
| Request an explanation | A prompt tells Gemini which facts it may discuss. After approval, Python sends the prompt and JSON in an HTTPS POST request. The API key travels in a separate header. | A JSON response containing five short sections | What does a prompt control? |
| Check the response | `validate_report` checks the section names and references. Python replaces placeholders such as `[[total_revenue]]` with local figures. It rejects unknown facts, typed digits and common unsupported claims. | Executive summary, findings, performance, quality and recommendations | Why verify a model response? |

The model receives ranks instead of names. For example, `category_1_revenue` refers to the first row of the SQL revenue table in its original order. `category_by_count_1_records` uses the separate count ranking. Missing groups can have a rank. Monthly fields follow chronological order. A missing or zero previous month leaves the latest growth comparison unavailable. General analysis does not assume sales or a time trend.

### Optional setup on Windows

The app uses Gemini 3.1 Flash-Lite through the [Gemini REST API](https://ai.google.dev/api/generate-content). No extra libraries are needed. Consult [Google's key setup guide](https://ai.google.dev/gemini-api/docs/api-key) and [pricing and data use](https://ai.google.dev/gemini-api/docs/pricing) before enabling access. Free quotas depend on eligibility. A paid project may incur charges. Keep billing disabled if you want free access only.

1. For local analysis only, skip setup. For optional AI access, use a key from an eligible [Google AI Studio project](https://aistudio.google.com/apikey). Never paste a key into the notebook, project, chat or a command that stores the literal key in history.
2. From the workspace root, run the following in PowerShell. The credential prompt masks input. The key is available to this shell and the app it starts. Use a private machine and close the shell when finished.

```powershell
Set-Location InsightFlowAI
$env:GEMINI_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host 'Gemini API key' -AsSecureString)).Password
try {
    ..\.venv\Scripts\python.exe -m streamlit run app.py
} finally {
    Remove-Item Env:GEMINI_API_KEY -ErrorAction SilentlyContinue
}
```

3. Choose **Original** or **Cleaned**, map fields and click **Run Analysis**. Open **AI Insights** and expand **Review analytical summary (JSON)**. Only approve if you have permission to share every value. Tick the confirmation box and select **Generate AI Insights**. Each new request requires approval. No automatic retries are made.

### Privacy and verification

The summary excludes file and column names, raw rows, group labels, order IDs and free-text warnings. Numeric aggregates are rounded to two decimal places where applicable. Small groups and sensitive measures can still reveal information. Never map personal identifiers to measures. Use synthetic data for demonstrations. Free-tier submissions may be used to improve Google products.

The API connection has a 20-second socket timeout. Missing keys, connection errors, throttling, blocked content or invalid responses leave the local tables and charts available. A timed-out request may already have reached the provider. Review the interpretation against the tables before acting. Automated checks cannot prove that every sentence is correct or that a recommendation is appropriate.

`tests/test_ai_insights.py` checks summary accuracy, redaction, consent, reset on changed mappings and simulated HTTP responses. A passing mock test verifies local behavior only. It does not establish that a key, quota, network or live model works.

### Five interview questions

1. **What does the LLM do?** It explains selected results. SQL and Pandas calculate the business figures.
2. **Why use JSON?** It lets the app send a small, predictable set of named facts that a user can review.
3. **How do you protect customer data?** I exclude rows and labels, use ranked groups, keep credentials outside the project and ask before sending anything.
4. **How do you reduce invented figures?** I require fact references and insert their values locally. I check the interpretation against the source tables.
5. **Why mock the API?** I can test success, errors and timeouts without sending data, spending quota or depending on a live service.

## Phase 7 · Automated reports

An analyst often copies the same figures into a worksheet and a presentation for a manager. Copying by hand takes time and can mix results from different versions of the data. InsightFlow builds both reports from the same analysis. Excel is for checking numbers. HTML is for reviewing findings and exploring charts offline.

### Try it locally

1. Follow **Run on Windows** above. Use the existing virtual environment. This phase adds no packages and needs no API key.
2. Upload `samples/sales.csv`. Under **Business Analysis**, turn on **Show analysis options** and choose **Original**. For **Sales**, select Revenue, Units and Region as the revenue, quantity and region fields. For **General**, try Revenue as the measure and Region as the category.
3. Select **Run Analysis**. Review the tables and explore **Visualizations**. Open **Report Generation** in the sidebar and choose **Download Excel report** or **Download HTML report**. No AI action is required.
4. Open the workbook in Excel or double-click the HTML file in a browser. For the Sales example, check that total revenue is 150.75 and quantity is 10. A monthly table needs a usable date mapping.
5. To report on edits, apply cleaning first, select **Cleaned** in Business Analysis and run the desired mapping again. The existing cleaned CSV and Excel buttons export row data separately. Changing the analysis selection hides the previous report buttons until the new analysis runs.

For a worked example, open [06_report_generation.ipynb](notebooks/06_report_generation.ipynb) in VS Code, select the existing workspace kernel and choose **Run All**. It checks SQL against Pandas, reads the workbook back with openpyxl and verifies the HTML output without saving the uploaded dataset.

### Inputs, functions and outputs

| Step | Python code and purpose | Result |
|---|---|---|
| Collect | Streamlit passes the active dataset version, file and worksheet names, mappings, quality checks, KPI cards, SQL tables, descriptive statistics and existing chart objects. | One consistent selection for the report |
| Organize | `report_tables()` creates an ordered dictionary. Each key is a heading and each value is a Pandas DataFrame. Empty or unavailable sections are skipped. | Shared tables for both formats |
| Export Excel | `excel_report()` uses `pd.ExcelWriter` and `to_excel` to write the tables to `BytesIO`, an in-memory file. Openpyxl freezes headings, sets widths, styles rows and marks text as literal strings. | A formatted XLSX workbook with numeric cells and no executable formulas |
| Export HTML | `html_report()` escapes text, uses `to_html` for the tables and embeds Plotly and the existing figures in the same file. | A standalone HTML page with the report date, version, KPI cards, tables and available charts |
| Download | `st.download_button` calls the selected writer on demand. | The selected file goes to the browser without a permanent report on the application server |

Both formats include the dataset overview and quality checks. Cleaning Summary includes only the latest applied operations for a cleaned analysis because each cleaning plan starts from the original. Business KPIs, Category Analysis, Regional Analysis, Monthly Performance and Descriptive Statistics appear when available. Top Products, Category Counts and Numerical Summary keep additional Phase 4 tables separate where relevant. AI Insights includes only available text from a successful current result. Report generation never calls Gemini.

### Security and limits

Excel treats formula-like labels as text. HTML escapes untrusted labels and uses a browser policy that prevents network access. Embedded charts require JavaScript. The report tables remain readable with JavaScript disabled. The HTML file contains the values behind its charts, including individual numerical observations for distribution charts. Review it before sharing. Offline charts add several megabytes and large tables require more memory. Excel's worksheet and text length limits still apply.

### Five report generation interview questions

1. **What business problem did you automate?** I removed the need to copy KPIs and tables manually into separate reports, reducing version and transcription errors.
2. **How did you keep Excel and HTML consistent?** I built both from the same dictionary of DataFrames and used the current analysis selection.
3. **Why use BytesIO?** It lets Python build a downloadable workbook in memory without saving a permanent copy on the server.
4. **How can interactive charts work offline?** I embedded the Plotly JavaScript library and chart data inside the HTML file.
5. **How did you verify the exported values?** I reopened the workbook, compared the values with SQL and Pandas, and checked chart rendering and totals in an offline browser.

### Phase 8A interview questions

1. **Why separate analysis from visualization?** Users can review exact results in tables and switch to charts to explore patterns without changing the calculation.
2. **How do you retain a dataset during navigation?** Streamlit session state holds the parsed table for the current session.
3. **How do you prevent stale reports?** I compare the current selection with the last analysis and clear outdated results before offering downloads.
4. **How does the dashboard adapt to smaller screens?** Streamlit stacks columns, charts resize with their containers and long KPI values have room to wrap.
5. **How did you verify the redesign?** I tested navigation, changes to source files and mappings, KPI accuracy, chart rendering and report downloads with synthetic data.
