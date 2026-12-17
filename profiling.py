import re

import numpy as np
import pandas as pd


def is_identifier(name):
    words = re.sub(r"([a-z])([A-Z])", r"\1 \2", str(name)).lower()
    return bool(re.search(r"(?:^|[\W_])(?:id|identifier)$|^(order|customer|product)id$", words.strip()))


def column_role(column):
    if is_identifier(column.name):
        return "Identifier"
    if column.count() == 0:
        return "Unknown"
    if pd.api.types.is_datetime64_any_dtype(column):
        return "Potential date"
    if pd.api.types.is_bool_dtype(column):
        return "Categorical"
    if pd.api.types.is_numeric_dtype(column):
        return "Numerical"

    values = column.dropna().astype(str).str.strip()
    pattern = r"(?:\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/]\d{1,2}[-/]\d{4})(?:[ T].*)?"
    candidates = values.where(values.str.fullmatch(pattern))
    dates = pd.to_datetime(candidates, format="mixed", errors="coerce", utc=True)
    return "Potential date" if dates.notna().mean() >= 0.8 else "Categorical"


def column_profile(data):
    missing = data.isna()
    return pd.DataFrame({
        "Role": data.apply(column_role),
        "Missing": missing.sum(),
        "Missing %": missing.mean() * 100,
        "Unique": data.nunique(),
    })


def completeness_percent(data):
    if not data.size:
        return None
    return 100 * data.count().sum() / data.size


def duplicate_rows(data):
    return np.flatnonzero(data.duplicated()) + 1


def quality(frame, flags):
    return {
        "Rows": len(frame),
        "Missing cells": frame.isna().sum().sum(),
        "Completeness %": completeness_percent(frame),
        "Duplicate rows": len(duplicate_rows(frame)),
        "Outlier cells": flags.sum().sum(),
    }


def numerical_profile(data, roles):
    columns = roles[roles == "Numerical"].index
    if columns.empty:
        return pd.DataFrame(), pd.DataFrame()

    numbers = data[columns].select_dtypes(include="number")
    if numbers.shape[1] == 0:
        return pd.DataFrame(), pd.DataFrame()
    stats = numbers.describe().T
    q1 = stats["25%"]
    q3 = stats["75%"]
    margin = 1.5 * (q3 - q1)
    stats["Lower fence"] = q1 - margin
    stats["Upper fence"] = q3 + margin
    flags = numbers.lt(stats["Lower fence"]) | numbers.gt(stats["Upper fence"])
    stats["Outliers"] = flags.sum()
    return stats, flags
