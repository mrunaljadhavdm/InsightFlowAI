import http.client
import json
import math
import os
import re
from contextlib import closing

import pandas as pd

from business_analysis import KPI_NAMES


MODEL = "gemini-3.1-flash-lite"
SECTIONS = {
    "executive": "Executive summary",
    "findings": "Key analytical findings",
    "performance": "Performance growth and decline",
    "quality": "Data quality concerns",
    "recommendations": "Business recommendations",
}


def build_summary(mode, results, records, quality, mapping):
    """Only fixed field names, aggregate numbers and validated month labels leave the app."""
    facts = {}

    def add(key, value):
        if pd.notna(value) and math.isfinite(value):
            number = float(value)
            facts[key] = int(number) if number.is_integer() else round(number, 2)

    for name in KPI_NAMES:
        if name in results:
            add(name.lower().replace(" ", "_"), results[name].iat[0, 0])
    if "Numerical summary" in results:
        row = results["Numerical summary"].iloc[0]
        for field in ("observations", "total", "average"):
            add(field, row[field])

    groups = {
        "Revenue by category": ("category", ["revenue"]),
        "Revenue by region": ("region", ["revenue"]),
        "Top five products": ("product", ["revenue"]),
        "Category comparison": ("category", ["observations", "total", "average"]),
        "Category counts": ("category_by_count", ["records"]),
    }
    for name, (group, fields) in groups.items():
        if name in results:
            for rank, (_, row) in enumerate(results[name].head(5).iterrows(), start=1):
                for field in fields:
                    add(f"{group}_{rank}_{field}", row[field])

    monthly = results.get("Monthly performance")
    if monthly is not None and not monthly.empty:
        for i, row in enumerate(monthly.tail(6).itertuples(), start=1):
            facts[f"month_{i}"] = pd.Period(row.month, freq="M").strftime("%Y-%m")
            add(f"revenue_month_{i}", row.revenue)
            add(f"change_pct_month_{i}", row.change_pct)
        add("latest_change_pct", monthly.change_pct.iloc[-1])

    for label, key in [("Rows", "rows"), ("Missing cells", "missing_cells"),
                       ("Completeness %", "completeness_pct"), ("Duplicate rows", "duplicate_rows"),
                       ("Outlier cells", "outlier_cells")]:
        add(key, quality[label])
    for field in ("date", "order_id", "revenue", "quantity", "measure", "category", "region", "product"):
        if mapping.get(field) is not None:
            column = "month" if field == "date" else field
            missing = records[column].isna().sum() if column in records else quality["Rows"]
            if missing:
                add("unusable_" + column, missing)
    return {"mode": mode, "facts": facts}


PROMPT = """Write a short plain-English briefing about the attached aggregate facts.
Return a JSON object of strings with exactly these keys:
executive (main KPI), findings (specific comparison or observation),
performance (latest month change only), quality (data limitations),
recommendations (a concrete follow-up tied to an observed fact).
Use one short sentence per field. Include at least one exact [[fact_key]] in every
sentence, e.g. [[rows]]. Never type numbers or number words, calculate, infer
causes, forecast, invent units, names or benchmarks. Percent fields are already
percentages, append % after the placeholder. Group indices refer to row positions
in each displayed table. Category_by_count ranks by row count independently
of the category revenue ranking. Do not combine ranks from different tables.
Months are in chronological order. Unusable counts
include missing entries. Outliers are review candidates only. For quality cite
a quality count or completeness. For performance cite [[latest_change_pct]]
if available, otherwise return an empty string. In General mode do not assume
sales or a time trend. Use only supplied facts, with no markdown or links."""


def _request_text(summary, key):
    body = {
        "contents": [{"parts": [{"text": PROMPT}, {"text": json.dumps(summary, allow_nan=False)}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseSchema": {
                "type": "OBJECT",
                "properties": {name: {"type": "STRING"} for name in SECTIONS},
                "required": list(SECTIONS),
            },
            "maxOutputTokens": 2048,
        },
    }
    headers = {"Content-Type": "application/json", "x-goog-api-key": key}
    path = f"/v1beta/models/{MODEL}:generateContent"
    with closing(http.client.HTTPSConnection("generativelanguage.googleapis.com", timeout=20)) as api:
        api.request("POST", path, body=json.dumps(body), headers=headers)
        response = api.getresponse()
        if response.status == 429:
            raise RuntimeError("Gemini quota or rate limit reached. Check your quota before retrying.")
        if response.status != 200:
            raise RuntimeError("Gemini rejected the request or is unavailable. Check the key and model access.")
        candidate = json.loads(response.read())["candidates"][0]
        if candidate["finishReason"] != "STOP":
            raise ValueError()
        parts = candidate["content"]["parts"]
        return "".join(part["text"] for part in parts if not part.get("thought"))


def validate_report(text, facts):
    report = json.loads(text)
    if not isinstance(report, dict) or set(report) != set(SECTIONS):
        raise ValueError()
    token = re.compile(r"\[\[([a-z0-9_]+)\]\]")
    for section, sentence in report.items():
        if section == "performance" and "latest_change_pct" not in facts:
            report[section] = None
            continue
        if not isinstance(sentence, str) or len(sentence) > 600:
            raise ValueError()
        references = token.findall(sentence)
        if not references or any(key not in facts for key in references):
            raise ValueError()
        prose = token.sub("", sentence).lower()
        if re.search(r"\d|\[|\]|https?:|because|due to|caused|driven by|resulted from|attributed to|led to", prose):
            raise ValueError()
        if re.search(r"\b(zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
                     r"\w+teen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|"
                     r"thousand|million|billion|double[ds]?|half)\b", prose):
            raise ValueError()
        if "latest_change_pct" not in facts and re.search(
            r"\b(grew|growth|rose|fell|increased|decreased|declined|dropped)\b", prose
        ):
            raise ValueError()
        if section == "quality" and not any(
            key.startswith(("missing_", "duplicate_", "outlier_", "completeness_", "unusable_"))
            for key in references
        ):
            raise ValueError()
        if section == "performance":
            if "latest_change_pct" not in references:
                raise ValueError()
            change = facts["latest_change_pct"]
            if change <= 0 and re.search(r"\b(rose|grew|growth|increased|gain)\b", prose):
                raise ValueError()
            if change >= 0 and re.search(r"\b(fell|decline|declined|decreased|dropped)\b", prose):
                raise ValueError()
        report[section] = token.sub(lambda match: str(facts[match.group(1)]), sentence)
    return report


def generate_insights(summary, *, confirmed=False):
    if confirmed is not True:
        raise RuntimeError("Confirm the summary before sending it.")
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        raise RuntimeError("Set GEMINI_API_KEY and restart Streamlit. Local analysis remains available.")
    try:
        text = _request_text(summary, key)
        return validate_report(text, summary["facts"])
    except TimeoutError:
        raise RuntimeError("Gemini timed out. No automatic retry was made.") from None
    except (OSError, http.client.HTTPException):
        raise RuntimeError("Could not reach Gemini. Check your connection.") from None
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        raise RuntimeError("The response was incomplete or failed the fact checks. Use the local results.") from None
