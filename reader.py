from pathlib import Path
from zipfile import BadZipFile

import pandas as pd
from xlrd.biffh import XLRDError

from profiling import is_identifier

MAX_UPLOAD_BYTES = 20 * 1024 * 1024


def identifier_types(headers):
    return {name: "str" for name in headers if is_identifier(name)}


def read_dataset(upload, choose_sheet):
    suffix = Path(upload.name).suffix.lower()
    size = upload.seek(0, 2)
    if size > MAX_UPLOAD_BYTES:
        raise ValueError("Choose a file up to 20 MB.")
    if size == 0:
        raise ValueError("The file is empty. Choose a file with data.")
    upload.seek(0)

    if suffix == ".csv":
        try:
            headers = pd.read_csv(upload, nrows=0).columns
            upload.seek(0)
            return pd.read_csv(upload, keep_default_na=False, na_values=[""],
                               dtype=identifier_types(headers))
        except UnicodeDecodeError:
            raise ValueError("Save the CSV as UTF-8 and try again.") from None
        except pd.errors.EmptyDataError:
            raise ValueError("The CSV has no column headers.") from None
        except pd.errors.ParserError:
            raise ValueError("Check the CSV delimiters and quotation marks.") from None

    if suffix not in (".xlsx", ".xls"):
        raise ValueError("Choose a CSV, XLSX or XLS file.")

    engine = "openpyxl" if suffix == ".xlsx" else "xlrd"
    try:
        with pd.ExcelFile(upload, engine=engine) as workbook:
            sheet = choose_sheet(workbook.sheet_names)
            headers = pd.read_excel(workbook, sheet_name=sheet, nrows=0).columns
            return pd.read_excel(
                workbook, sheet_name=sheet, keep_default_na=False, na_values=[""],
                dtype=identifier_types(headers)
            )
    except (BadZipFile, XLRDError, ValueError, KeyError, OSError, IndexError):
        raise ValueError("Check that the workbook is valid and unlocked.") from None
