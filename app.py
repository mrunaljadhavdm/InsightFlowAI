import os
from io import BytesIO
from pathlib import Path
from hashlib import sha256

import numpy as np
import pandas as pd
import streamlit as st

from ai_insights import SECTIONS, build_summary, generate_insights
from business_analysis import KPI_NAMES, QUERIES, analyze_with_records, measure_options
from cleaning import csv_bytes, excel_bytes, finish, prepare, standard_names
from profiling import column_profile, completeness_percent, duplicate_rows, numerical_profile, quality
from reader import read_dataset
from reporting import excel_report, html_report, report_tables
from visualization import can_donut, category_colors, category_donut, comparison_chart, distribution_charts


PAGES = ["Home", "Data Upload", "Data Profiling", "Data Cleaning",
         "Business Analysis", "Visualizations", "AI Insights", "Report Generation"]
ICONS = ["home", "upload_file", "fact_check", "cleaning_services",
         "query_stats", "bar_chart", "auto_awesome", "description"]


def navigate(destination=None):
    if destination:
        st.session_state.navigation = destination
    st.session_state.section = st.session_state.navigation


def sidebar_label(page):
    return f":material/{ICONS[PAGES.index(page)]}:  {page}"


def switch_source(sample=False):
    """Start a new upload slot so the old uploader cannot overwrite the selected file."""
    state = st.session_state
    state.upload_slot = state.get("upload_slot", 0) + 1
    state.pop("active_upload", None)
    state.pop("source", None)
    state.pop("original", None)
    state.pop("sheet_names", None)
    state.pop("worksheet", None)
    state.pop("confirm_sample", None)
    state.demo = sample
    state.run_demo = sample
    reset_cleaning()
    if sample:
        path = Path(__file__).parent / "samples" / "retail_sales.csv"
        demo = BytesIO(path.read_bytes())
        demo.name = path.name
        state.active_upload = demo
    navigate("Business Analysis" if sample else "Data Upload")


def request_sample():
    if "active_upload" in st.session_state:
        st.session_state.confirm_sample = True
    else:
        switch_source(sample=True)


def show_home():
    with st.container(key="hero"):
        st.title("InsightFlow AI")
        st.html('<div class="headline">Turn your data into <span>business insights.</span></div>')
        st.write("Upload, clean, analyze, visualize and report in one intelligent analytics workspace.")
        with st.container(horizontal=True):
            st.button("Upload Dataset", icon=":material/upload:", type="primary",
                      on_click=navigate, args=("Data Upload",))
            st.button("Try Sample Dataset", icon=":material/play_circle:", on_click=request_sample)
        if st.session_state.get("confirm_sample"):
            st.warning("Loading the sample replaces your file, cleaning history and analysis in this session.")
            with st.container(horizontal=True):
                st.button("Replace with sample", on_click=switch_source, args=(True,))
                st.button("Cancel", on_click=st.session_state.pop, args=("confirm_sample", None))
        else:
            st.caption("CSV, XLSX or XLS up to 20 MB  ·  The sample uses six months of synthetic retail sales.")

    st.subheader("Explore the workspace")
    features = [
        ("fact_check", "Profile data", "Spot gaps, repeated records and unusual values.", "Data Profiling"),
        ("tune", "Clean data", "Review and apply changes to a separate copy.", "Data Cleaning"),
        ("monitoring", "Analyze results", "Map your fields and compare business metrics.", "Business Analysis"),
        ("description", "Build reports", "Export Excel tables or interactive offline HTML.", "Report Generation"),
    ]
    with st.container(key="features"):
        for card, (icon, title, detail, target) in zip(st.columns(4, border=True), features):
            with card:
                st.markdown(f":blue[:material/{icon}:]")
                st.markdown(f"**{title}**")
                st.caption(detail)
                st.button(f"Open {target}", key=f"goto_{icon}", icon=":material/arrow_forward:",
                          type="tertiary", on_click=navigate, args=(target,))

    loaded = "original" in st.session_state
    analyzed = "analysis_results" in st.session_state and bool(st.session_state.analysis_results[0])
    with st.container(border=True, key="workflow"):
        st.markdown("**Workflow progress**")
        steps = ["Upload", "Review quality", "Analyze", "Explore & export"]
        reached = int(loaded) + int(loaded and st.session_state.get("reviewed", False))
        if analyzed:
            reached = 4 if st.session_state.get("explored") else 3
        st.progress(reached / len(steps), text=f"Step {min(reached + 1, len(steps))} of {len(steps)}")
        st.caption("  →  ".join(steps))
        st.write(["Upload a file or try the sample to start.",
                  "Review data quality before deciding what to clean.",
                  "Open Business Analysis to choose fields and run your analysis.",
                  "Explore your results in Visualizations.",
                  "Reports are ready. Open Report Generation to choose a format."][reached])
    st.caption("Technology stack  ·  Python  /  Streamlit  /  Pandas  /  NumPy  /  SQLite  /  Plotly  /  Openpyxl")


def dataset_status(name, frame, version):
    with status.container(border=True):
        st.caption("CURRENT DATASET")
        st.text(name)
        if sheet is not None:
            st.text(f"Sheet · {sheet}")
        st.caption(f"{len(frame):,} rows  ·  {len(frame.columns):,} columns")
        st.caption(f"●  {version} data" + ("  ·  Sample" if st.session_state.get("demo") else ""))


def chart_grid(figures):
    for start in range(0, len(figures), 2):
        pair = figures[start:start + 2]
        columns = st.columns(len(pair), gap="small", border=True)
        for column, (name, figure) in zip(columns, pair):
            with column:
                st.plotly_chart(figure, width="stretch", theme=None, key=f"chart-{name}",
                                config={"displaylogo": False, "responsive": True,
                                        "toImageButtonOptions": {"format": "png", "scale": 2}})


def show_charts(charts, distributions):
    if not charts and not distributions:
        st.info("Map a category or choose a measure with different values to see charts.")
        return
    with st.container(key="dashboard_grid"):
        order = ["Revenue by category", "Monthly performance", "Top five products",
                 "Revenue by region", "Category comparison"]
        comparisons = [(name, charts[name]) for name in order if name in charts]
        extra_counts = "Category counts" in charts and "Revenue by category" in charts
        if "Category counts" in charts and not extra_counts:
            comparisons.append(("Category counts", charts["Category counts"]))
        chart_grid(comparisons)
        if extra_counts:
            with st.expander("Additional comparison · row count by category"):
                chart_grid([("Category counts", charts["Category counts"])])
        if distributions:
            st.subheader("Distribution and outliers")
            st.caption("Histogram bars count rows. Points beyond the box plot whiskers are candidates for review.")
            chart_grid(list(zip(["Histogram", "Box plot"], distributions)))


def chart_settings(results):
    primary = next((name for name in ("Revenue by category", "Category comparison", "Category counts")
                    if name in results), None)
    category_view = "Bars"
    trend_view = "Line"
    with st.container(horizontal=True, vertical_alignment="center", key="dashboard_view"):
        if primary:
            values = results[primary][{"Revenue by category": "revenue", "Category comparison": "total",
                                       "Category counts": "records"}[primary]].dropna()
            if can_donut(values):
                category_view = st.segmented_control("Category view", ["Bars", "Donut"], default="Bars",
                                                     label_visibility="collapsed", key="category_view")
        if "Monthly performance" in results and len(results["Monthly performance"]) >= 2:
            trend_view = st.segmented_control("Monthly view", ["Line", "Columns"], default="Line",
                                              label_visibility="collapsed", key="monthly_view")
        with st.popover("Chart display", icon=":material/tune:"):
            size = st.segmented_control("Chart height", ["Compact", "Standard", "Large"], default="Standard")
            labels = st.toggle("Show bar values", value=True)
            st.caption("Hover to inspect, drag to zoom and use the camera to save a PNG. "
                       "Donuts require 2–8 nonnegative category totals with at least two positive values.")
    return primary, category_view, trend_view, size, labels


def clear_analysis():
    st.session_state.pop("analysis_selection", None)
    st.session_state.pop("analysis_results", None)
    st.session_state.pop("insights", None)
    st.session_state.explored = False


def choose_sheet(names):
    if not names:
        raise ValueError("No worksheets found.")
    st.session_state.pending_sheets = names
    return st.selectbox("Worksheet", names, key="worksheet")


def reset_cleaning():
    clear_analysis()
    st.session_state.pop("applied", None)
    st.session_state.history = []
    st.session_state.generation = st.session_state.get("generation", 0) + 1


def clear_upload():
    if st.session_state.pop("source", None) is not None:
        reset_cleaning()
    st.session_state.pop("original", None)
    st.session_state.pop("sheet_names", None)
    status.caption("No dataset uploaded")
    if page not in ("Home", "Data Upload"):
        panel = panels[page]
        panel.info("Open Data Upload and choose a valid CSV or Excel file to start.")
        panel.button("Go to Data Upload", type="primary", on_click=navigate, args=("Data Upload",))


def consume_approval(key):
    st.session_state.approved_once = st.session_state[key]
    st.session_state[key] = False


def show_insights(summary):
    with st.expander("Review analytical summary (JSON)"):
        st.caption("Only these values and fixed instructions go to Google Gemini. "
                   "Group numbers follow the displayed table order. No original labels are sent.")
        st.json(summary, expanded=True)
    configured = bool(os.getenv("GEMINI_API_KEY", "").strip())
    if configured:
        st.caption("Free-tier content may be used to improve Google products. Paid keys can incur charges. "
                   "Do not send sensitive totals or personal data.")
    approval = st.session_state.get("approval_number", 0)
    key = f"confirm_{approval}"
    with st.form(f"insights_form_{approval}", clear_on_submit=True):
        st.checkbox("I approve sending this summary to Google Gemini for this request.", key=key)
        send = st.form_submit_button("Generate AI Insights", disabled=not configured,
                                     on_click=consume_approval, args=(key,))
    if send:
        confirmed = st.session_state.pop("approved_once", False)
        st.session_state.pop("insights", None)
        try:
            with st.spinner("Requesting insights from Gemini..."):
                st.session_state.insights = generate_insights(summary, confirmed=confirmed)
        except RuntimeError as error:
            st.warning(str(error))
    if "insights" in st.session_state:
        st.caption("AI-generated interpretation. Check the statements against the local tables.")
        for section, title in SECTIONS.items():
            st.write(f"**{title}**")
            text = st.session_state.insights[section]
            st.text(text or "No valid latest month-over-month comparison is available.")


def show_reports(tables, charts, dataset, mode):
    st.write("Choose a format for this analysis. The HTML file includes the values behind its charts.")
    filename = f"InsightFlow-{dataset}-{mode}"
    left, right = st.columns(2, border=True)
    left.subheader(":blue[:material/table_view:] Excel workbook")
    left.write("Check KPIs, quality measures and analysis tables in formatted worksheets.")
    right.subheader(":blue[:material/language:] Offline HTML")
    right.write("Browse the results and explore interactive charts without an internet connection.")
    left.caption(f"XLSX  ·  {len(tables)} worksheets  ·  Formatted tables")
    right.caption(f"HTML  ·  {len(charts)} charts  ·  Standalone file")
    left.download_button("Download Excel report", lambda: excel_report(tables),
                         filename + ".xlsx", on_click="ignore", type="primary", width="stretch", icon=":material/download:",
                         mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    right.download_button("Download HTML report", lambda: html_report(tables, charts),
                          filename + ".html", mime="text/html", on_click="ignore",
                          type="primary", width="stretch", icon=":material/download:")
    with st.expander("Included report sections"):
        st.write("  ·  ".join(tables))


def reset_filters(prefix):
    for key in list(st.session_state):
        if key.startswith(prefix + "-"):
            st.session_state[key] = () if key.startswith(prefix + "-date-") else []
    st.session_state.filters_reset = True


def filter_rows(frame, mapping, prefix):
    """Select rows once, before SQL, charts and report statistics."""
    selected = {}
    mask = pd.Series(True, index=frame.index)
    fields = [key for key in ("category", "region", "product", "date") if mapping.get(key) is not None]
    if not fields:
        return frame, selected

    with st.container(key="dashboard_filters"):
        controls = st.columns(len(fields), gap="small")
        for field, control in zip(fields, controls):
            column = mapping[field]
            values = frame[column].astype("str")
            key = f"{prefix}-{field}-{column}"
            if field == "date":
                dates = pd.to_datetime(values, format="mixed", errors="coerce", utc=True).dt.date
                valid = dates.dropna()
                if valid.empty:
                    control.caption("No valid dates to filter.")
                    continue
                period = control.date_input(
                    "Date range", value=(), min_value=valid.min(), max_value=valid.max(), key=key,
                    help="Both dates are included (UTC). Leave empty to include undated records."
                )
                if period and len(period) == 1:
                    st.info("Choose an end date to complete the range.")
                    return None, {}
                if period:
                    start, end = period
                    mask &= dates.between(start, end)
                    selected["date"] = [f"{start} to {end} (UTC)"]
                continue

            choices = sorted(values.dropna().unique().tolist())
            if len(choices) > 500:
                control.caption(f"{field.title()} has over 500 values. Filter unavailable.")
                continue
            chosen = control.multiselect(f"Filter by {field}", choices, key=key, placeholder="All")
            if chosen:
                mask &= values.isin(chosen)
                selected[field] = chosen
    return (frame.loc[mask] if selected else frame), selected


def show_business_analysis(prefix, original, original_roles, original_flags, original_stats,
                           cleaned=None, cleaned_roles=None, cleaned_flags=None, cleaned_stats=None):
    dashboard = visuals if page == "Visualizations" else business
    with st.expander("Analysis settings", expanded=not st.session_state.get("demo", False)):
        if not st.toggle("Show analysis options", key=prefix+"analysis"):
            st.caption("Turn on analysis options to choose your dataset and map columns.")
            clear_analysis()
            return

        sources = ["Original"]
        if cleaned is not None:
            sources.append("Cleaned")
        else:
            st.caption("Apply Cleaning to make a cleaned copy available.")
        source_column, mode_column = st.columns(2)
        dataset = source_column.radio("Dataset", sources, horizontal=True)
        if dataset == "Cleaned":
            frame, active_roles = cleaned, cleaned_roles
        else:
            frame, active_roles = original, original_roles
        if frame.empty:
            clear_analysis()
            st.info("This dataset has no rows to analyze.")
            return

        demo = st.session_state.get("demo", False)
        if demo:
            st.caption("Synthetic retail sample · Adjust the filters and run the analysis again to compare segments.")
        mode = mode_column.radio("Analysis type", ["General", "Sales"], index=int(demo),
                                 horizontal=True, key=prefix+"mode")
        with st.expander("Column mapping", expanded=not demo, icon=":material/view_column:"):
            if mode == "Sales":
                fields = ["Date", "Order ID", "Revenue", "Quantity", "Product", "Category", "Region"]
                st.caption("Use one row per order line and a single currency. Map line revenue, not a repeated order total.")
            else:
                fields = ["Measure", "Category", "Region", "Date"]
                st.caption("Measure: Numerical values such as Revenue and Quantity.  \n"
                           "Category: Descriptive values such as Region and Product.")

            st.write("Map the fields you need. Leave the others blank.")
            mapping = {}
            measures = measure_options(frame, active_roles)
            for i, label in enumerate(fields):
                if i % 2 == 0:
                    inputs = st.columns(2)
                default = "Revenue" if label == "Measure" else label
                choices = frame.columns.tolist()
                if label in ("Revenue", "Quantity", "Measure"):
                    choices = list(measures)
                field = label.lower().replace(" ", "_")
                mapping[field] = inputs[i % 2].selectbox(
                    label, choices, index=choices.index(default) if demo and default in choices else None, placeholder="Skip",
                    key=f"{prefix}-{dataset}-{mode}-{field}"
                )

    selected_measures = [mapping.get(key) for key in ("measure", "revenue", "quantity")]
    for column, invalid in measures.items():
        if invalid and column in selected_measures:
            st.warning(f"{column} contains invalid numeric values ({invalid:,}) before filtering. "
                       "These entries will be skipped in numerical calculations.")

    colors = category_colors(frame[mapping["category"]]) if mapping.get("category") is not None else None
    filter_key = f"{prefix}-{dataset}-{mode}-filter"
    with dashboard:
        frame, filters = filter_rows(frame, mapping, filter_key)
        with st.container(horizontal=True, vertical_alignment="center"):
            if any(mapping.get(field) is not None for field in ("category", "region", "product", "date")):
                st.button("Reset Filters", on_click=reset_filters, args=(filter_key,), icon=":material/restart_alt:")
            run = st.button("Run Analysis", type="primary", icon=":material/query_stats:",
                            disabled=frame is None or frame.empty)
            if frame is not None:
                st.caption(f"{dataset} · {mode} · {len(frame):,} rows" + (" · Filtered" if filters else ""))
    reset = st.session_state.pop("filters_reset", False)
    if frame is None:
        clear_analysis()
        return
    if page in PAGES[4:]:
        dataset_status(upload.name, frame, dataset + (" · Filtered" if filters else ""))
    selection = (prefix, dataset, mode, mapping, active_roles.tolist(), len(st.session_state.history), filters)
    if selection != st.session_state.get("analysis_selection"):
        clear_analysis()
    if frame.empty:
        clear_analysis()
        dashboard.info("No rows match these filters. Clear a selection to continue.")
        return
    run_demo = st.session_state.pop("run_demo", False)
    if run or run_demo or reset:
        st.session_state.approval_number = st.session_state.get("approval_number", 0) + 1
        st.session_state.pop("analysis_results", None)
        st.session_state.analysis_selection = selection
        st.session_state.pop("insights", None)
    if "analysis_selection" not in st.session_state:
        return
    if mapping.get("order_id") is not None and mapping["order_id"] in (
        mapping.get("revenue"), mapping.get("quantity")
    ):
        st.error("Choose separate columns for order ID and numerical measures.")
        return

    if "analysis_results" not in st.session_state:
        st.session_state.analysis_results = analyze_with_records(frame, mapping)
    results, notes, records = st.session_state.analysis_results
    for note in notes:
        dashboard.caption(note)
    if not results:
        return
    cards = {name: table.iloc[0, 0] for name, table in results.items() if name in KPI_NAMES}
    if "Numerical summary" in results:
        summary = results["Numerical summary"].iloc[0]
        cards = {name.title(): summary[name] for name in ["observations", "total", "average"]}
    if cards:
        formatted_cards = {}
        for label, value in cards.items():
            if pd.isna(value):
                formatted = "N/A"
            elif label in ("Total orders", "Observations"):
                formatted = f"{value:,.0f}"
            else:
                formatted = f"{value:,.2f}"
            formatted_cards[label] = formatted
        with dashboard.container(key="business_kpis"):
            columns = st.columns(len(cards), gap="small")
            for column, (label, formatted) in zip(columns, formatted_cards.items()):
                column.metric(label, formatted, border=True)

    with dashboard:
        primary, category_view, trend_view, size, labels = chart_settings(results)
    charts = {}
    for name, table in results.items():
        chart = comparison_chart(name, table, mapping, colors, trend_view)
        if chart is not None:
            if name == primary and category_view == "Donut":
                chart = category_donut(chart)
            charts[name] = chart

    distributions = distribution_charts(records, mapping)
    for figure in list(charts.values()) + distributions:
        figure.update_layout(height={"Compact": 300, "Large": 350}.get(size, 315))
        if not labels:
            figure.update_traces(texttemplate=None, textposition="none", selector={"type": "bar"})
    with dashboard:
        show_charts(charts, distributions)

    with st.expander("Analytical tables", icon=":material/table_chart:"):
        if "Average order value" in results:
            st.caption("Order value uses lines with revenue and an order ID. Orders count distinct nonblank IDs.")
        for name, table in results.items():
            if name in KPI_NAMES:
                continue
            st.subheader(name)
            if name == "Monthly performance":
                st.caption("Change (%) compares consecutive months. A missing or zero previous month leaves it blank.")
            if name == "Top five products":
                st.caption("Ranked by revenue, with alphabetical order for ties.")
            st.dataframe(table, hide_index=True, width="stretch")

    with st.expander("SQL query viewer", icon=":material/code:"):
        st.caption("SQLite reads mapped columns from a temporary table. Pandas prepares month labels and calculates percentage changes.")
        for name in results:
            st.write(name)
            st.code(QUERIES[name], language="sql")

    active_flags = cleaned_flags if dataset == "Cleaned" else original_flags
    active_stats = cleaned_stats if dataset == "Cleaned" else original_stats
    if filters:
        active_stats, active_flags = numerical_profile(frame, active_roles)
    checks = quality(frame, active_flags)
    summary = build_summary(mode, results, records, checks, mapping)
    for panel in (ai, reports):
        panel.caption(f"{dataset} data  ·  {mode} analysis  ·  {len(frame):,} rows" + ("  ·  Filtered" if filters else ""))
    if page in ("Visualizations", "Report Generation"):
        st.session_state.explored = True
    with ai:
        show_insights(summary)

    available = st.session_state.get("insights", {})
    insights = {label: available.get(key) for key, label in SECTIONS.items()}
    tables = report_tables(
        upload.name, dataset, mode, mapping, checks, cards, results, active_stats,
        sheet=sheet, columns=len(frame.columns), notes=notes, insights=insights, filters=filters,
        cleaning=st.session_state.history[-1] if dataset == "Cleaned" else (),
    )
    with reports:
        show_reports(tables, list(charts.values()) + distributions, dataset, mode)
    return True


def show_cleaning(data, profile, flags, duplicates, prefix):
    rows = len(data)
    st.write("Review the suggested changes and apply only the ones you need.")
    st.button("Reset to Original Data", on_click=reset_cleaning, icon=":material/refresh:")
    st.caption("Each application starts from the original. Reset clears all selections, results and history.")
    st.subheader("Suggested operations")
    missing = profile["Missing"]
    if missing.sum():
        st.write(f"Review {missing.sum():,} missing cells before filling or removing rows.")
        with st.expander("Review missing values by data row"):
            for column in missing[missing > 0].index:
                positions = np.flatnonzero(data[column].isna()) + 1
                st.text(f"{column} ({len(positions)}): " + ", ".join(map(str, positions[:100])))
            st.caption("First 100 affected positions per column.")
    if len(duplicates):
        st.write("Check repeated records before approving removal.")
    text_columns = data.select_dtypes(include=["object", "string"]).columns
    spaces = [c for c in text_columns if profile.at[c, "Role"] != "Identifier"
              and data[c].map(lambda v: isinstance(v, str) and v != v.strip()).any()]
    if spaces:
        st.text("Outer whitespace in " + ", ".join(map(str, spaces)))
    try:
        proposed = standard_names(data.columns)
        if not proposed.equals(data.columns):
            st.text("Suggested names: " + ", ".join(proposed))
    except ValueError as error:
        st.warning(str(error))
    if not missing.sum() and not len(duplicates) and not spaces:
        st.write("No missing values, duplicates or eligible outer whitespace detected.")

    st.subheader("Transformation settings")
    st.caption("Choose columns to trim, convert or fill. Review duplicate removal separately before applying.")
    rename = st.checkbox("Standardize column names", key=prefix+"rename")
    selected = st.multiselect("Choose columns to clean", data.columns.tolist(), key=prefix+"columns")
    options = {}
    for column in selected:
        key = f"{prefix}-edit-{data.columns.get_loc(column)}"
        protected = profile.at[column, "Role"] == "Identifier"
        rule = options[column] = {}
        with st.container(border=True):
            st.text(str(column))
            st.caption(f"{profile.at[column, 'Role']}  ·  {missing[column]:,} missing values")
            if protected:
                st.caption("Protected identifier. If misclassified, change its role in Data Profiling.")
            else:
                if column in spaces:
                    rule["trim"] = st.checkbox(f"Trim whitespace · {column}", key=key+"trim")
                rule["type"] = st.selectbox(f"Convert · {column}", ["Keep", "Text", "Number", "Date"], key=key+"type")
            if missing[column]:
                methods = ["Keep", "Remove rows"]
                if not protected:
                    methods += ["Mode", "Custom"]
                    if rule["type"] == "Number" or (
                        rule["type"] == "Keep" and profile.at[column, "Role"] == "Numerical"
                        and pd.api.types.is_numeric_dtype(data[column])
                    ):
                        methods += ["Mean", "Median"]
                rule["missing"] = st.selectbox(f"Missing values · {column}", methods, key=key+"missing")
                if rule["missing"] == "Custom":
                    rule["custom"] = st.text_input(f"Replacement · {column}", key=key+"value")

    roles = profile["Role"]
    plan = repr((roles.tolist(), options, rename))
    try:
        staged, final_roles, history = prepare(data, roles, options, rename)
    except ValueError as error:
        st.error(str(error))
        return None

    removed = rows - len(staged)
    if removed:
        st.warning(f"Selected missing-value treatments will remove {removed:,} rows.")
    copies = duplicate_rows(staged)
    approve = False
    if len(copies):
        with st.expander("Review duplicates after selected changes"):
            st.caption("The first matching record stays. Positions below refer to the staged table.")
            pages = (len(copies) + 19) // 20
            batch = st.number_input("Duplicate page", 1, pages, 1) if pages > 1 else 1
            visible = copies[(batch - 1) * 20:batch * 20]
            st.table(staged.iloc[visible - 1].set_axis(visible))
        approve = st.checkbox(f"Remove {len(copies):,} duplicate rows (keep first)",
                              key=prefix+sha256(plan.encode()).hexdigest())
    if st.button("Apply Cleaning", type="primary", icon=":material/check:"):
        cleaned, log = finish(staged, history, approve)
        st.session_state.applied = (plan, approve, cleaned)
        st.session_state.history.append(log or ["No changes applied."])

    if "applied" not in st.session_state:
        return None
    previous, approved, cleaned = st.session_state.applied
    if (previous, approved) != (plan, approve):
        st.info("Selections changed. Apply Cleaning to refresh the result and downloads.")
        return None

    if page == "Data Cleaning":
        dataset_status(upload.name, cleaned, "Cleaned")
    st.subheader("Cleaning impact")
    st.caption(f"{len(data):,} original rows  →  {len(cleaned):,} cleaned rows. The uploaded file remains unchanged.")
    with st.expander("Compare the first 10 rows"):
        before, after_copy = st.columns(2)
        before.write("**Original**")
        before.dataframe(data.head(10), hide_index=True, width="stretch")
        after_copy.write("**Cleaned**")
        after_copy.dataframe(cleaned.head(10), hide_index=True, width="stretch")
    after_stats, after_flags = numerical_profile(cleaned, final_roles)
    st.markdown("**Before and after**")
    comparison = pd.DataFrame({"Original": quality(data, flags), "Cleaned": quality(cleaned, after_flags)})
    comparison["Change"] = comparison["Cleaned"] - comparison["Original"]
    st.caption("Change equals cleaned minus original. Completeness changes are in percentage points.")
    st.dataframe(comparison.round(2), width="stretch")
    with st.expander("Cleaning operation history"):
        for number, entries in enumerate(st.session_state.history, start=1):
            st.text(f"Application {number} from original")
            for entry in entries:
                st.text(entry)

    if cleaned.empty:
        st.warning("The selected treatments leave no rows. Only headers will be exported.")
    else:
        after = column_profile(cleaned)
        after["Role"] = final_roles
        after["Type"] = cleaned.dtypes.astype(str)
        st.subheader("Cleaned column profile")
        st.dataframe(after.round(2))
        if not after_stats.empty:
            st.write("Numerical statistics after cleaning")
            st.dataframe(after_stats)
            if after_flags.any().any():
                with st.expander("Review potential outliers after cleaning"):
                    positions = np.flatnonzero(after_flags.any(axis=1))
                    st.dataframe(cleaned.iloc[positions].set_axis(positions + 1))

    st.subheader("Download cleaned data")
    st.caption("CSV prefixes formula-like text with an apostrophe. Excel stores text as literal strings.")
    st.download_button("Download cleaned CSV", csv_bytes(cleaned), "cleaned.csv", "text/csv")
    try:
        workbook = excel_bytes(cleaned)
    except (ValueError, OverflowError, TypeError) as error:
        st.warning(f"Excel export unavailable. {error}")
    else:
        st.download_button("Download cleaned Excel", workbook, "cleaned.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    return cleaned, final_roles, after_flags, after_stats


st.set_page_config(page_title="InsightFlow AI", page_icon=":material/analytics:", layout="wide")
st.html(Path(__file__).with_name("styles.css"))
with st.sidebar:
    st.html('<div class="brand"><span><i></i><i></i><i></i></span>InsightFlow AI</div>')
    st.caption("WORKSPACE")
    page = st.radio("Workspace", PAGES, key="navigation", format_func=sidebar_label,
                    label_visibility="collapsed", on_change=navigate)
    status = st.empty()

# The sidebar controls native tabs. Keeping widgets mounted preserves edits between views.
home, uploads, profiling, cleaning, business, visuals, ai, reports = st.tabs(
    PAGES, key="section", on_change="rerun"
)
panels = dict(zip(PAGES, [home, uploads, profiling, cleaning, business, visuals, ai, reports]))
with uploads:
    st.title("Data Upload")
    active = st.session_state.get("active_upload")
    slot = st.session_state.get("upload_slot", 0)
    if active is None:
        st.write("Drag a file into the upload area or browse your computer.")
        picker = st.container()
    else:
        picker = st.expander("Replace or reset dataset", icon=":material/swap_horiz:")
    with picker:
        if active is not None:
            st.warning("Choosing another file replaces the current dataset and clears cleaning and analysis. "
                       "Download any work you want to keep first.")
        st.caption("CSV · XLSX · XLS   /   Up to 20 MB   /   First row as column names")
        incoming = st.file_uploader(
            "Upload data", type=["csv", "xlsx", "xls"], key=f"upload_{slot}",
            help="Choose a UTF-8 comma-separated CSV or an unlocked Excel workbook.",
            on_change=navigate, args=("Data Upload",)
        )
        if active is not None:
            if st.pills("Clear this session", ["Reset dataset"], key=f"reset_{slot}"):
                st.button("Confirm reset", type="primary", on_click=switch_source)
    upload = incoming or active
    if "upload_notice" in st.session_state:
        st.warning(st.session_state.pop("upload_notice"))

if page == "Home":
    with home:
        show_home()

if page not in ("Home", "Data Upload"):
    panels[page].title(page)
    if page == "AI Insights" and not os.getenv("GEMINI_API_KEY", "").strip():
        with ai.container(border=True):
            st.markdown("**Optional AI summary**")
            st.info("AI insights are temporarily unavailable. All other analysis and reporting features remain available.", icon=":material/info:")

if upload is None:
    clear_upload()
    st.stop()

with uploads:
    try:
        file_id = (upload.name, sha256(upload.getbuffer()).hexdigest())
        is_csv = upload.name.lower().endswith(".csv")
        selected = None if is_csv else st.session_state.get("worksheet")
        if st.session_state.get("source") == (*file_id, selected):
            if selected is not None:
                choose_sheet(st.session_state.sheet_names)
            data = st.session_state.original
        else:
            data = read_dataset(upload, choose_sheet)
            if data.empty and active is not None and incoming is not None and file_id != st.session_state.get("source", ())[:2]:
                raise ValueError("The replacement has no rows.")
            sheet_name = None if is_csv else st.session_state.get("worksheet")
            previous_file = st.session_state.get("source", ())[:2]
            reset_cleaning()
            st.session_state.source = (*file_id, sheet_name)
            if not is_csv:
                st.session_state.sheet_names = st.session_state.pending_sheets
            st.session_state.original = data
            st.session_state.active_upload = upload
            st.session_state.reviewed = False
            if incoming is not None:
                st.session_state.demo = False
                if active is None or file_id != previous_file:
                    st.session_state.upload_slot = slot + 1
                    st.rerun()
    except Exception as error:
        message = str(error) if isinstance(error, ValueError) else "Could not read this file. Try a fresh CSV or workbook."
        if active is not None and st.session_state.get("source"):
            st.session_state.upload_slot = slot + 1
            st.session_state.upload_notice = message + " Your previous dataset is still active."
            st.rerun()
        st.error(message)
        clear_upload()
        st.stop()

    sheet = st.session_state.source[-1]
    prefix = str(st.session_state.generation)
    dataset_status(upload.name, data, "Original")
    rows, columns = data.shape
    with st.container(border=True):
        st.text(upload.name)
        st.caption(f"{Path(upload.name).suffix[1:].upper()}  ·  {upload.getbuffer().nbytes / 1024:,.1f} KB  ·  "
                   + ("Synthetic sample" if st.session_state.get("demo") else "Uploaded file"))
        st.caption("Open Data Profiling to check quality. Changing the worksheet starts a new analysis.")
    left, right = st.columns(2)
    left.metric("Rows", rows, border=True)
    right.metric("Columns", columns, border=True)

    st.subheader("Original dataset preview")
    if data.empty:
        st.info("No data rows found. Check the file or worksheet.")
    else:
        preview = st.segmented_control("Preview rows", [10, 25, 50], default=10, key=prefix+"preview") or 10
        st.caption(f"Showing the first {min(rows, preview)} of {rows:,} rows")
        st.dataframe(data.head(preview), hide_index=True, width="stretch")

    if columns:
        st.subheader("Data types")
        types = data.dtypes.astype(str).reset_index()
        types.columns = ["Column", "Inferred type"]
        st.dataframe(types, hide_index=True)

if data.empty:
    if page not in ("Data Upload", "Home"):
        panel = panels[page]
        panel.info("This file has no data rows. Choose another file or worksheet in Data Upload.")
    st.stop()

with profiling:
    if page == "Data Profiling":
        st.session_state.reviewed = True
    st.caption("Review the original dataset. Each row number excludes the header.")
    profile = column_profile(data)
    with st.expander("Review column roles"):
        st.caption("Apply Cleaning confirms the displayed roles. Identifiers skip statistics, trimming, conversion and filling.")
        overrides = st.multiselect("Change roles for", data.columns.tolist(), key=prefix+"roles")
        for column in overrides:
            choices = ["Identifier", "Categorical", "Numerical", "Potential date", "Unknown"]
            inferred = profile.at[column, "Role"]
            profile.at[column, "Role"] = st.selectbox(
                f"Role · {column}", choices, index=choices.index(inferred),
                key=f"{prefix}-role-{data.columns.get_loc(column)}"
            )
        st.caption("Numerical statistics require numeric values. Convert text numbers in Data Cleaning.")
        st.caption("Changing an identifier to another role unlocks editing. A conversion sets the cleaned role to match the new type.")
    duplicates = duplicate_rows(data)
    stats, flags = numerical_profile(data, profile["Role"])

    missing_cells = int(profile["Missing"].sum())
    complete = float(completeness_percent(data))
    left, right, missing_card, outlier_card = st.columns(4)
    left.metric("Completeness", f"{complete:.2f}%", border=True)
    right.metric("Duplicate rows", f"{len(duplicates):,}", border=True)
    if page == "Data Profiling":
        missing_card.metric("Missing cells", f"{missing_cells:,}", border=True)
        outlier_card.metric("Outlier cells", f"{flags.sum().sum():,}", border=True)
    st.progress(complete / 100,
                text=f"{missing_cells:,} missing cells out of {data.size:,} · Completeness measures filled cells")
    st.caption("Duplicate counts exclude the first copy. No records have been removed.")
    if len(duplicates):
        with st.expander("Review repeated records"):
            repeated = data.iloc[duplicates - 1].set_axis(duplicates)
            st.dataframe(repeated.rename_axis(None if "Data row" in data else "Data row"))

    st.subheader("Column profile")
    st.caption("Missing % uses all rows. Unique counts exclude missing cells. Potential dates include date types and text with at least 80% recognizable dates among filled values.")
    st.dataframe(profile.round(2))

    if not stats.empty:
        st.subheader("Numerical statistics")
        st.caption("The 50% column is the median. Standard deviation (std) measures spread around the mean.")
        with st.expander("Descriptive statistics and IQR limits", expanded=True):
            st.dataframe(stats, width="stretch")
        st.subheader("Potential outliers")
        st.caption("The IQR is the gap between the 25th and 75th percentiles. Values more than 1.5 IQR beyond either end are flagged for review.")
        for column in flags:
            positions = np.flatnonzero(flags[column])
            if positions.size:
                with st.expander(f"{column} ({positions.size:,})"):
                    values = data[column].iloc[positions].set_axis(positions + 1)
                    st.dataframe(values.rename_axis("Data row").to_frame("Value"))
        if not flags.any().any():
            st.write("No values outside the IQR fences.")
    else:
        st.info("No numerical columns with values to summarize.")

    st.caption("Data row numbers start at 1 after parsing and exclude the header. No records were changed.")

with cleaning:
    applied = show_cleaning(data, profile, flags, duplicates, prefix)

with business:
    if page == "Business Analysis" and (st.session_state.get("last_page") != page or st.session_state.get("run_demo")):
        st.session_state[prefix+"analysis"] = True
    ready = show_business_analysis(prefix, data, profile["Role"], flags, stats, *(applied or ()))
st.session_state.last_page = page
if not ready:
    for panel in (visuals, ai, reports):
        panel.info("Open Business Analysis, map your columns and select Run Analysis to continue.")
