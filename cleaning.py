import csv
import re
from io import BytesIO

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell

from profiling import column_role


def standard_names(columns):
    names = pd.Index([re.sub(r"[\W_]+", "_", str(c).lower()).strip("_") for c in columns])
    if "" in names:
        raise ValueError("A standardized name would be empty.")
    if not names.is_unique:
        conflicts = names[names.duplicated()].unique()
        raise ValueError("Conflicting standardized names: " + ", ".join(conflicts))
    return names


def convert(series, target):
    if target == "Text":
        return series.astype("str")
    if target == "Number":
        result = pd.to_numeric(series, errors="raise")
        if not np.isfinite(result.dropna()).all():
            raise ValueError("Expected finite numbers.")
    elif target == "Date":
        if pd.api.types.is_numeric_dtype(series):
            raise ValueError("Numeric dates need an explicit format.")
        result = pd.to_datetime(series, format="mixed", errors="raise")
        if isinstance(result.dtype, pd.DatetimeTZDtype):
            raise ValueError("Timezone-aware dates cannot be exported to Excel.")
    else:
        return series
    if result.isna().sum() != series.isna().sum():
        raise ValueError("Conversion would create missing values.")
    return result


def fill_missing(series, method, custom, role):
    if method == "Keep" or not series.isna().any():
        return series
    if method in ("Mean", "Median"):
        if role != "Numerical" or not pd.api.types.is_numeric_dtype(series):
            raise ValueError("Mean and median require a numerical column.")
        value = series.mean() if method == "Mean" else series.median()
    elif method == "Mode":
        modes = series.mode()
        if len(modes) != 1:
            raise ValueError("No single mode. Choose a custom value.")
        value = modes.iloc[0]
    elif method == "Custom":
        if not custom.strip():
            raise ValueError("Enter a custom value.")
        value = custom
        if pd.api.types.is_bool_dtype(series):
            if custom.lower() not in ("true", "false"):
                raise ValueError("Use true or false.")
            value = custom.lower() == "true"
        elif pd.api.types.is_numeric_dtype(series):
            value = convert(pd.Series([custom]), "Number").iloc[0]
        elif pd.api.types.is_datetime64_any_dtype(series):
            value = convert(pd.Series([custom]), "Date").iloc[0]
    else:
        raise ValueError("Unknown treatment.")
    if pd.isna(value):
        raise ValueError("No observed values to use for filling.")
    return series.fillna(value)


def prepare(data, roles, options, rename=False):
    result = data.copy()
    history = []
    names = standard_names(data.columns) if rename else data.columns
    drop = [c for c, rule in options.items() if rule.get("missing") == "Remove rows"]
    if drop:
        result = result.dropna(subset=drop)
        history.append(f"Removed {len(data) - len(result)} rows missing values in {drop}")

    final_roles = {}
    for column, name in zip(data.columns, names):
        role = roles[column]
        rule = options.get(column, {})
        target = rule.get("type", "Keep")
        method = rule.get("missing", "Keep")
        series = result[column]
        if role == "Identifier" and (target != "Keep" or rule.get("trim")
                                     or method not in ("Keep", "Remove rows")):
            raise ValueError(f"{column}: identifiers are protected.")
        try:
            if rule.get("trim"):
                trimmed = series.map(lambda v: v.strip() if isinstance(v, str) else v)
                if not trimmed.equals(series):
                    series = trimmed
                    history.append(f"{column}: trimmed outer whitespace")
            if target != "Keep":
                series = convert(series, target)
                role = {"Text": "Categorical", "Number": "Numerical", "Date": "Potential date"}[target]
                history.append(f"{column}: converted to {target}")
            count = series.isna().sum()
            if count and method not in ("Keep", "Remove rows"):
                series = fill_missing(series, method, rule.get("custom", ""), role)
                replacement = rule.get("custom", "") if method == "Custom" else ""
                history.append(f"{column}: filled {count} using {method} {replacement}".rstrip())
        except (ValueError, TypeError, OverflowError) as error:
            raise ValueError(f"{column}: {error}") from error
        if rule:
            result[column] = series
        final_roles[name] = role
        if roles[column] != column_role(data[column]):
            history.append(f"{column}: selected role {roles[column]}")
        if name != column:
            history.append(f"Renamed {column} to {name}")
    result.columns = names
    return result, pd.Series(final_roles), history


def finish(prepared, history, remove_duplicates=False):
    cleaned = prepared
    log = history.copy()
    if remove_duplicates:
        cleaned = prepared.drop_duplicates()
        log.append(f"Removed {len(prepared) - len(cleaned)} duplicate rows")
    return cleaned.reset_index(drop=True), log


def csv_value(value):
    if isinstance(value, str) and re.match(r"^[\s\x00-\x1f\ufeff]*[=+@\-＝＋＠－]|^[\t\r\n]", value):
        return "'" + value
    return value


def csv_bytes(frame):
    safe = frame.map(csv_value)
    safe.columns = frame.columns.map(csv_value)
    return safe.to_csv(index=False, quoting=csv.QUOTE_ALL, lineterminator="\r\n").encode("utf-8-sig")


def excel_bytes(frame):
    if len(frame) >= 1048576 or len(frame.columns) > 16384:
        raise ValueError("Table exceeds Excel worksheet limits.")
    book = Workbook(write_only=True)
    sheet = book.create_sheet("Cleaned")

    def cell(value):
        if pd.isna(value):
            return None
        if isinstance(value, str):
            if len(value) > 32767 or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", value):
                raise ValueError("Text exceeds Excel limits or contains unsupported characters.")
            text = WriteOnlyCell(sheet, value=value)
            text.data_type = "s"
            return text
        return value

    sheet.append([cell(v) for v in frame.columns])
    for row in frame.itertuples(index=False, name=None):
        sheet.append([cell(v) for v in row])
    output = BytesIO()
    book.save(output)
    return output.getvalue()
