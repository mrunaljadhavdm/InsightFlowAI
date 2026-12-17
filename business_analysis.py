import sqlite3
from contextlib import closing

import numpy as np
import pandas as pd


# Only these fixed queries reach SQLite. File headers are never part of the SQL.
QUERIES = {
    "Total revenue": """SELECT SUM(revenue) AS total_revenue FROM records""",
    "Total orders": """SELECT COUNT(DISTINCT order_id) AS total_orders FROM records""",
    "Total quantity": """SELECT SUM(quantity) AS total_quantity FROM records""",
    "Average order value": """SELECT CASE WHEN COUNT(DISTINCT order_id) > 0
                    THEN 1.0 * SUM(revenue) / COUNT(DISTINCT order_id)
               END AS average_order_value
        FROM records
        WHERE order_id IS NOT NULL AND revenue IS NOT NULL""",
    "Revenue by category": """SELECT category, SUM(revenue) AS revenue
        FROM records
        WHERE revenue IS NOT NULL
        GROUP BY category
        ORDER BY revenue DESC, category""",
    "Revenue by region": """SELECT region, SUM(revenue) AS revenue
        FROM records
        WHERE revenue IS NOT NULL
        GROUP BY region
        ORDER BY revenue DESC, region""",
    "Monthly performance": """SELECT month, SUM(revenue) AS revenue
        FROM records
        WHERE month IS NOT NULL AND revenue IS NOT NULL
        GROUP BY month
        ORDER BY month""",
    "Top five products": """SELECT product, SUM(revenue) AS revenue
        FROM records
        WHERE product IS NOT NULL AND revenue IS NOT NULL
        GROUP BY product
        ORDER BY revenue DESC, product
        LIMIT 5""",
    "Numerical summary": """SELECT COUNT(measure) AS observations, SUM(measure) AS total,
               AVG(measure) AS average, MIN(measure) AS minimum, MAX(measure) AS maximum
        FROM records""",
    "Category comparison": """SELECT category, COUNT(measure) AS observations,
               SUM(measure) AS total, AVG(measure) AS average
        FROM records
        GROUP BY category
        ORDER BY total DESC, category""",
    "Category counts": """SELECT category, COUNT(*) AS records
        FROM records
        GROUP BY category
        ORDER BY records DESC, category""",
}

REQUIRED = {
    "Total revenue": ["revenue"],
    "Total orders": ["order_id"],
    "Total quantity": ["quantity"],
    "Average order value": ["revenue", "order_id"],
    "Revenue by category": ["revenue", "category"],
    "Revenue by region": ["revenue", "region"],
    "Monthly performance": ["revenue", "month"],
    "Top five products": ["revenue", "product"],
    "Numerical summary": ["measure"],
    "Category comparison": ["category", "measure"],
    "Category counts": ["category"],
}

KPI_NAMES = ["Total revenue", "Total orders", "Total quantity", "Average order value"]


def monthly_change(table):
    table = table.copy()
    months = pd.to_datetime(table["month"], format="%Y-%m").dt.to_period("M")
    previous = table["revenue"].shift()
    valid = (months == months.shift() + 1) & previous.ne(0)
    table["change_pct"] = (table["revenue"] / previous.where(valid) - 1) * 100
    return table


def numeric_values(values):
    numbers = pd.to_numeric(values, errors="coerce").astype(float)
    return numbers.where(np.isfinite(numbers))


def measure_options(frame, roles):
    """Map each usable measure to its count of invalid, nonblank entries."""
    options = {}
    for name, values in frame.items():
        if roles[name] in ("Identifier", "Potential date"):
            continue
        if pd.api.types.is_bool_dtype(values) or pd.api.types.is_datetime64_any_dtype(values):
            continue
        numbers = numeric_values(values)
        if numbers.notna().any():
            options[name] = int((values.notna() & numbers.isna()).sum())
    return options


def prepare_records(data, mapping):
    records = pd.DataFrame(index=data.index)
    notes = []
    for field, column in mapping.items():
        if column is None:
            continue
        if column not in data:
            notes.append(f"Column {column} is unavailable.")
            continue
        values = data[column]
        if field in ("revenue", "quantity", "measure"):
            if pd.api.types.is_datetime64_any_dtype(values) or pd.api.types.is_bool_dtype(values):
                notes.append(f"{column} needs numeric values.")
                continue
            records[field] = numeric_values(values)
        elif field == "date":
            # Parsing as text avoids treating an integer as nanoseconds since 1970.
            dates = pd.to_datetime(values.astype("str"), format="mixed", errors="coerce", utc=True)
            field = "month"
            records[field] = dates.dt.strftime("%Y-%m")
        elif field in ("order_id", "category", "product", "region"):
            records[field] = values.astype("str").replace(r"^\s*$", np.nan, regex=True)
        else:
            continue
        missing = records[field].isna().sum()
        if missing:
            notes.append(f"{column}: {missing:,} missing or invalid values for {field}.")
        if missing == len(data) and field != "order_id":
            records = records.drop(columns=field)
    return records, notes


def analyze(data, mapping):
    results, notes, _ = analyze_with_records(data, mapping)
    return results, notes


def analyze_with_records(data, mapping):
    """Keep the same validated rows for SQL and distribution charts."""
    if data.empty:
        return {}, ["There are no data rows to analyze."], pd.DataFrame()
    records, notes = prepare_records(data, mapping)
    results = {}
    if not records.empty:
        with closing(sqlite3.connect(":memory:")) as db:
            records.to_sql("records", db, index=False)
            for name, fields in REQUIRED.items():
                if not all(field in records for field in fields):
                    continue
                if name == "Category counts" and "measure" in records:
                    continue
                table = pd.read_sql_query(QUERIES[name], db)
                if name == "Monthly performance" and not table.empty:
                    table = monthly_change(table)
                results[name] = table
    if not results:
        notes.append("Select a usable measure, order ID or category to calculate results.")
    return results, notes, records
