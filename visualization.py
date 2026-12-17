import textwrap
from html import escape

import pandas as pd
import plotly.express as px


BLUES = ["#2563EB", "#0891B2", "#173B80", "#60A5FA", "#4F46E5", "#0E7490", "#93C5FD", "#64748B"]


def category_colors(values):
    # Assign before filtering so the remaining categories keep their original colors.
    names = sorted(values.astype("str").dropna().unique())
    return {name: BLUES[i % len(BLUES)] for i, name in enumerate(names)}


def short_label(value):
    lines = textwrap.wrap(str(value), width=16, max_lines=2, placeholder="…")
    return "<br>".join(escape(line) for line in lines)


def style_chart(fig):
    fig.update_layout(
        template="plotly_white", height=315, paper_bgcolor="white", plot_bgcolor="white",
        font=dict(color="#475569", family="Arial, sans-serif", size=12),
        title=dict(x=0.025, xanchor="left", y=0.94, font=dict(size=16, color="#0F172A")),
        margin=dict(l=12, r=16, t=56, b=16), showlegend=False, bargap=0.34,
        hoverlabel=dict(bgcolor="#0F172A", font_color="#FFFFFF", namelength=-1),
        uniformtext_minsize=10, uniformtext_mode="hide",
    )
    fig.update_xaxes(automargin=True, showgrid=False, zeroline=False)
    fig.update_yaxes(automargin=True, gridcolor="#E2E8F0", zerolinecolor="#CBD5E1", nticks=5)
    return fig


def can_donut(values):
    return (2 <= len(values) <= 8 and values.ge(0).all()
            and values.lt(float("inf")).all() and values.gt(0).sum() >= 2)


def category_donut(bars):
    trace = bars.data[0]
    if not can_donut(pd.Series(trace.y)):
        return bars
    fig = px.pie(names=list(trace.x), values=list(trace.y), hole=0.63,
                 title=bars.layout.title.text + " · share")
    fig.update_traces(sort=False, marker_colors=list(trace.marker.color),
                      marker_line=dict(color="white", width=2), textinfo="percent",
                      textposition="inside", insidetextorientation="horizontal",
                      hovertemplate="%{label}<br>%{value:,.2f} · %{percent:.1%}<extra></extra>")
    style_chart(fig)
    fig.update_layout(showlegend=True, legend=dict(
        orientation="h", x=.5, xanchor="center", y=-.04, yanchor="top", font_size=11))
    return fig


def comparison_chart(name, table, mapping, colors=None, trend_type="Line"):
    if table.empty:
        return None

    if name == "Monthly performance":
        if len(table) < 2:
            return None
        trend = table.copy()
        trend["month"] = pd.to_datetime(trend["month"], format="%Y-%m")
        trend = trend.set_index("month").asfreq("MS").reset_index()
        if trend_type == "Columns":
            fig = px.bar(trend, x="month", y="revenue", color_discrete_sequence=BLUES)
        else:
            fig = px.line(trend, x="month", y="revenue", markers=True)
            fig.update_traces(line=dict(width=3, color=BLUES[0]), marker_size=8,
                              fill="tozeroy" if trend.revenue.notna().all() and trend.revenue.ge(0).all() else None,
                              fillcolor="rgba(37,99,235,0.08)", connectgaps=False)
        fig.update_layout(title="Monthly revenue trend")
        fig.update_xaxes(title=None, tickformat="%b\n%Y", dtick="M1" if len(trend) <= 6 else None, nticks=6)
        fig.update_yaxes(title=None, tickformat="~s")
        fig.update_traces(hovertemplate="%{x|%B %Y}<br>Revenue: %{y:,.2f}<extra></extra>")
        return style_chart(fig)

    if name == "Top five products":
        fig = px.bar(table, x="revenue", y="product", orientation="h", text_auto=",.2f",
                     title="Top products by revenue", color_discrete_sequence=BLUES)
        fig.update_traces(textangle=0, textposition="auto", hovertemplate="%{y}<br>Revenue: %{x:,.2f}<extra></extra>")
        fig.update_yaxes(title=None, type="category", autorange="reversed", tickvals=table["product"],
                         ticktext=[short_label(v) for v in table["product"]], showgrid=False)
        fig.update_xaxes(title=None, tickformat="~s", nticks=4)
        return style_chart(fig)

    if name in ("Revenue by category", "Revenue by region"):
        group = "region" if name == "Revenue by region" else "category"
        value, label = "revenue", "Revenue"
    elif name == "Category comparison":
        group, value, label = "category", "total", f"Total {mapping['measure']}"
    elif name == "Category counts":
        group, value, label = "category", "records", "Row count"
    else:
        return None

    bars = table.dropna(subset=[value]).copy()
    if bars.empty:
        return None
    missing = "(Missing)"
    while missing in bars[group].dropna().values:
        missing += " *"
    bars[group] = bars[group].fillna(missing)
    title = name if value == "revenue" else f"{label} by {mapping[group]}"
    fmt = ",d" if value == "records" else ",.2f"
    fig = px.bar(bars, x=group, y=value, text_auto=fmt, title=title)
    palette = colors if colors is not None else category_colors(bars[group])
    shades = [palette.get(v, "#94A3B8") for v in bars[group]] if group == "category" else BLUES[0]
    fig.update_traces(marker_color=shades, textangle=0, textposition="auto",
                      hovertemplate="%{x}<br>" + escape(label) + ": %{y:" + fmt + "}<extra></extra>")
    fig.update_xaxes(title=None, type="category", tickvals=bars[group],
                     ticktext=[short_label(v) for v in bars[group]], tickangle=-35 if len(bars) > 5 else 0)
    fig.update_yaxes(title=None, tickformat="~s")
    return style_chart(fig)


def distribution_charts(records, mapping):
    for field in ("measure", "revenue", "quantity"):
        if field not in records:
            continue
        values = records[field].dropna()
        if len(values) < 2 or values.nunique() < 2:
            continue
        label = str(mapping[field])
        hist = px.histogram(x=values, labels={"x": label}, title=f"{label} distribution")
        hist.update_yaxes(title="Rows", tickformat=",d")
        hist.update_traces(marker_color=BLUES[0], hovertemplate="%{x}<br>Rows: %{y:,d}<extra></extra>")
        charts = [hist]
        if len(values) >= 4:
            box = px.box(x=values, points="outliers", labels={"x": label},
                         title=f"{label} · potential outliers")
            box.update_traces(quartilemethod="linear", line_color=BLUES[0], marker_color=BLUES[1],
                              fillcolor="#DBEAFE")
            charts.append(box)
        return [style_chart(chart) for chart in charts]
    return []
