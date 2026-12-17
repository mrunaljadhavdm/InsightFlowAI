from datetime import datetime
from html import escape
from io import BytesIO

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from plotly.offline import get_plotlyjs


def report_tables(filename, dataset, mode, mapping, checks, cards, results, stats,
                  *, columns, sheet=None, notes=(), cleaning=(), insights=None, filters=None):
    """Build one ordered set of tables for both exports from the active analysis."""
    overview = {
        "Dataset": filename,
        "Data version": dataset,
        "Analysis": mode,
        "Generated": datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z"),
        "Rows": checks["Rows"],
        "Columns": columns,
    }
    if sheet is not None:
        overview["Worksheet"] = sheet
    for field, column in mapping.items():
        if column is not None:
            overview["Mapped " + field.replace("_", " ")] = column
    for field, values in (filters or {}).items():
        overview["Filter by " + field] = ", ".join(values)

    quality_rows = list(checks.items()) + [("Analysis note", note) for note in notes]
    tables = {
        "Dataset Overview": pd.DataFrame(overview.items(), columns=["Field", "Value"]),
        "Data Quality": pd.DataFrame(quality_rows, columns=["Metric", "Value"]),
    }
    if dataset == "Cleaned" and cleaning:
        tables["Cleaning Summary"] = pd.DataFrame({"Latest applied operations": cleaning})
    if cards:
        tables["Business KPIs"] = pd.DataFrame(cards.items(), columns=["Metric", "Value"])

    names = {
        "Category comparison": "Category Analysis",
        "Revenue by category": "Category Analysis",
        "Category counts": "Category Counts" if "Revenue by category" in results else "Category Analysis",
        "Revenue by region": "Regional Analysis",
        "Monthly performance": "Monthly Performance",
        "Top five products": "Top Products",
        "Numerical summary": "Numerical Summary",
    }
    for name, title in names.items():
        if name in results and not results[name].empty:
            table = results[name].copy()
            table.columns = [c.replace("_", " ").capitalize() for c in table.columns]
            tables[title] = table.rename(columns={"Change pct": "Change (%)"})
    if stats is not None and not stats.empty:
        tables["Descriptive Statistics"] = stats.rename_axis("Column").reset_index()
    if insights:
        rows = [(label, text) for label, text in insights.items() if text]
        if rows:
            tables["AI Insights"] = pd.DataFrame(rows, columns=["Section", "Explanation"])
    return tables


def excel_report(tables):
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        for name, table in tables.items():
            table.to_excel(writer, sheet_name=name, index=False)
            sheet = writer.sheets[name]
            sheet.freeze_panes = "A2"
            sheet.sheet_view.showGridLines = False
            sheet.sheet_properties.tabColor = "08766F"
            sheet.row_dimensions[1].height = 26
            for index, column in enumerate(sheet.columns, start=1):
                width = 16
                for cell in column:
                    if isinstance(cell.value, str):
                        # Excel must display user labels literally, including leading = signs.
                        cell.data_type = "s"
                    width = max(width, len(str(cell.value)) + 4)
                    cell.alignment = Alignment(vertical="center", wrap_text=True)
                    if cell.row == 1:
                        cell.fill = PatternFill("solid", fgColor="10514E")
                        cell.font = Font(color="FFFFFF", bold=True)
                    elif cell.row % 2 == 0:
                        cell.fill = PatternFill("solid", fgColor="EAF5F3")
                    if isinstance(cell.value, float):
                        cell.number_format = "#,##0.00"
                sheet.column_dimensions[get_column_letter(index)].width = min(width, 72)
    return output.getvalue()


STYLE = """
*{box-sizing:border-box}
body{margin:0;background:#f3f6f8;color:#17354a;font:16px/1.5 system-ui,sans-serif}
main{max-width:1100px;margin:auto;padding:24px}
header{background:#11374a;color:white;border-top:5px solid #28c4a9;padding:28px;border-radius:12px}
header b{color:#8ae7d7;letter-spacing:.12em;font-size:13px}
h1{margin:8px 0;font-size:clamp(24px,4vw,36px)}
h2{font-size:19px;margin:0 0 12px;color:#10514e}
section{margin-top:18px;padding:20px;background:white;border:1px solid #dce6ea;border-radius:12px}
.scroll{overflow:auto}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums;font-size:14px}
th,td{text-align:left;padding:10px 14px;vertical-align:top;overflow-wrap:anywhere}
th{background:#e1f1ef;color:#174d48;white-space:nowrap}
tr:nth-child(even){background:#f5f8fa}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(190px,100%),1fr));gap:12px}
.card{background:#eff8f6;padding:16px;border-radius:8px;overflow-wrap:anywhere}
.card strong{display:block;font-size:24px;color:#10514e}
@media(max-width:600px){main,section{padding:12px}}
"""


def html_report(tables, charts=()):
    overview = dict(tables["Dataset Overview"].values)
    title = f"{overview['Analysis']} analysis | {overview['Data version']} data"
    parts = [f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; base-uri 'none'; form-action 'none'">
<title>{escape(title)}</title><style>{STYLE}</style></head>
<body><main><header><b>INSIGHTFLOW AI</b><h1>{escape(title)}</h1>
Generated {escape(overview['Generated'])}</header>"""]
    for name, table in tables.items():
        parts.append(f"<section><h2>{escape(name)}</h2>")
        if name == "Business KPIs":
            parts.append('<div class="cards">')
            for label, value in table.itertuples(index=False, name=None):
                number = "N/A" if pd.isna(value) else f"{value:,.2f}"
                if label in ("Total orders", "Observations") and pd.notna(value):
                    number = f"{value:,.0f}"
                parts.append(f'<div class="card">{escape(label)}<strong>{number}</strong></div>')
            parts.append("</div>")
        else:
            html = table.to_html(index=False, escape=True, border=0, na_rep="—",
                                 float_format=lambda value: f"{value:,.2f}")
            parts.append(f'<div class="scroll">{html}</div>')
        parts.append("</section>")

    if charts:
        parts.append("<section><h2>Visual analysis</h2>")
        for chart in charts:
            parts.append(f'<div class="plot" data-chart="{escape(chart.to_json())}"></div>')
        parts.append("</section>")
        # Bundle Plotly once. Figure data is read as JSON, never executable JavaScript.
        parts.append("<script>" + get_plotlyjs() + "</script>")
        parts.append("""<script>
        for (const node of document.querySelectorAll(".plot")) {
            const figure = JSON.parse(node.dataset.chart, (key, value) => {
                if (typeof value !== "string") return value;
                const safe = value.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
                if (key !== "hovertemplate") return safe;
                return safe.replaceAll("&lt;br&gt;", "<br>")
                           .replaceAll("&lt;extra&gt;&lt;/extra&gt;", "<extra></extra>");
            });
            Plotly.newPlot(node, figure.data, figure.layout, {responsive:true, displayModeBar:false});
        }
        </script>""")
    parts.append("</main></body></html>")
    return "".join(parts).encode("utf-8")
