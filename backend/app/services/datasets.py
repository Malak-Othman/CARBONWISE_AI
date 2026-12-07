import csv
import hashlib
import io
import json
import math
import os
import re
import zipfile
from collections.abc import Iterable, Sequence
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any
from uuid import uuid4
from xml.etree.ElementTree import ParseError

from defusedxml.common import DefusedXmlException
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from backend.app.core.config import PROJECT_ROOT, Settings

MAX_DATASET_UPLOAD_BYTES = 50 * 1024 * 1024
MAX_DATASET_ROWS = 1_000_000
MAX_DATASET_COLUMNS = 4_096
MAX_XLSX_UNCOMPRESSED_BYTES = 250 * 1024 * 1024
PREVIEW_ROW_LIMIT = 12
_SAFE_STORAGE_NAME = re.compile(r"^[0-9a-f]{32}\.(csv|xlsx|json)$")


class DatasetContentError(ValueError):
    pass


class DatasetStorageError(RuntimeError):
    pass


def _json_value(value: Any) -> str | int | float | bool | None:
    if isinstance(value, float) and not math.isfinite(value):
        raise DatasetContentError("The file contains a non-finite numeric value.")
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, (date, datetime, time)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    raise DatasetContentError("The file contains an unsupported cell value.")


def _infer_csv_type(value: str) -> str:
    stripped = value.strip()
    if not stripped:
        return "unknown"
    if stripped.casefold() in {"true", "false"}:
        return "boolean"
    if re.fullmatch(r"[+-]?\d+", stripped):
        return "integer"
    try:
        number = Decimal(stripped)
    except InvalidOperation:
        number = None
    if number is not None and number.is_finite():
        return "number"
    try:
        date.fromisoformat(stripped)
        return "date"
    except ValueError:
        pass
    try:
        datetime.fromisoformat(stripped.replace("Z", "+00:00"))
        return "datetime"
    except ValueError:
        pass
    return "string"


def _cell_type(value: Any, infer_csv_strings: bool) -> str:
    if value is None or (isinstance(value, str) and not value.strip()):
        return "unknown"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, (float, Decimal)):
        return "number"
    if isinstance(value, datetime):
        return "datetime"
    if isinstance(value, date):
        return "date"
    if isinstance(value, time):
        return "time"
    if isinstance(value, str) and infer_csv_strings:
        return _infer_csv_type(value)
    return "string"


def _aggregate_type(types: set[str]) -> str:
    if not types:
        return "unknown"
    if types <= {"integer", "number"}:
        return "number" if "number" in types else "integer"
    if len(types) == 1:
        return next(iter(types))
    return "mixed"


def _analyze_rows(
    header: Sequence[Any],
    rows: Iterable[Sequence[Any]],
    *,
    infer_csv_strings: bool,
    sheet_name: str | None = None,
) -> dict[str, Any]:
    if not header:
        raise DatasetContentError("The dataset must contain a header row.")
    if len(header) > MAX_DATASET_COLUMNS:
        raise DatasetContentError(
            f"The dataset exceeds the {MAX_DATASET_COLUMNS:,}-column processing limit."
        )

    column_names = ["" if value is None else str(value) for value in header]
    normalized_names = [name.strip().casefold() for name in column_names if name.strip()]
    warnings: list[str] = []
    if any(not name.strip() for name in column_names):
        warnings.append("One or more column headers are blank.")
    if len(normalized_names) != len(set(normalized_names)):
        warnings.append("Column headers are duplicated.")

    column_types: list[set[str]] = [set() for _ in column_names]
    missing_counts = [0 for _ in column_names]
    seen_rows: set[bytes] = set()
    duplicate_row_count = 0
    preview_rows: list[list[str | int | float | bool | None]] = []
    row_count = 0

    for row_number, raw_row in enumerate(rows, start=2):
        row = list(raw_row)
        if not any(value is not None and (not isinstance(value, str) or value.strip()) for value in row):
            continue
        if row_count >= MAX_DATASET_ROWS:
            raise DatasetContentError(
                f"The dataset exceeds the {MAX_DATASET_ROWS:,}-row processing limit."
            )
        if len(row) != len(column_names):
            raise DatasetContentError(
                f"Row {row_number} has {len(row)} values; expected {len(column_names)}."
            )
        values = [_json_value(value) for value in row]
        fingerprint = hashlib.sha256(
            json.dumps(
                [[type(value).__name__, _json_value(value)] for value in row],
                ensure_ascii=False,
                separators=(",", ":"),
                allow_nan=False,
            ).encode("utf-8")
        ).digest()
        if fingerprint in seen_rows:
            duplicate_row_count += 1
        else:
            seen_rows.add(fingerprint)

        for index, value in enumerate(row):
            if value is None or (isinstance(value, str) and not value.strip()):
                missing_counts[index] += 1
            else:
                column_types[index].add(_cell_type(value, infer_csv_strings))

        if len(preview_rows) < PREVIEW_ROW_LIMIT:
            preview_rows.append(values)
        row_count += 1

    columns = [
        {
            "name": name,
            "detected_type": _aggregate_type(column_types[index]),
            "missing_count": missing_counts[index],
        }
        for index, name in enumerate(column_names)
    ]
    return {
        "row_count": row_count,
        "column_count": len(column_names),
        "duplicate_row_count": duplicate_row_count,
        "columns": columns,
        "preview_rows": preview_rows,
        "warnings": warnings,
        "sheet_name": sheet_name,
    }


def inspect_csv(content: bytes) -> dict[str, Any]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise DatasetContentError("CSV files must use UTF-8 text encoding.") from error

    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    try:
        header = next(reader)
        return _analyze_rows(
            header,
            reader,
            infer_csv_strings=True,
        )
    except StopIteration as error:
        raise DatasetContentError("The CSV file is empty.") from error
    except csv.Error as error:
        raise DatasetContentError("The CSV file is malformed.") from error


def _validate_xlsx_container(content: bytes) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            entries = archive.infolist()
            names = {entry.filename for entry in entries}
            if "[Content_Types].xml" not in names or "xl/workbook.xml" not in names:
                raise DatasetContentError("The XLSX file is not a valid Excel workbook.")
            if "xl/vbaProject.bin" in names:
                raise DatasetContentError("Macro-enabled workbooks are not supported.")
            uncompressed_size = sum(entry.file_size for entry in entries)
            if uncompressed_size > MAX_XLSX_UNCOMPRESSED_BYTES:
                raise DatasetContentError("The uncompressed XLSX content is too large.")
            if any(entry.flag_bits & 0x1 for entry in entries):
                raise DatasetContentError("Encrypted XLSX files are not supported.")
            if any(
                entry.file_size > 1024 * 1024
                and entry.file_size / max(entry.compress_size, 1) > 1000
                for entry in entries
            ):
                raise DatasetContentError("The XLSX compression ratio is not supported.")
    except (OSError, zipfile.BadZipFile, zipfile.LargeZipFile) as error:
        raise DatasetContentError("The XLSX file is malformed.") from error


def inspect_xlsx(content: bytes) -> dict[str, Any]:
    _validate_xlsx_container(content)
    try:
        workbook = load_workbook(
            io.BytesIO(content),
            read_only=True,
            data_only=True,
            keep_links=False,
        )
    except (
        DefusedXmlException,
        EOFError,
        IndexError,
        InvalidFileException,
        KeyError,
        OSError,
        ParseError,
        TypeError,
        ValueError,
        zipfile.BadZipFile,
    ) as error:
        raise DatasetContentError("The XLSX file is malformed.") from error

    try:
        if not workbook.worksheets:
            raise DatasetContentError("The XLSX file contains no worksheets.")
        worksheets: list[dict[str, Any]] = []
        for worksheet in workbook.worksheets:
            row_iterator = iter(worksheet.iter_rows(values_only=True))
            header = None
            for candidate in row_iterator:
                if any(
                    value is not None and (not isinstance(value, str) or value.strip())
                    for value in candidate
                ):
                    header = candidate
                    break
            if header is None:
                worksheets.append({
                    "sheet_name": worksheet.title,
                    "row_count": 0,
                    "column_count": 0,
                    "duplicate_row_count": 0,
                    "columns": [],
                    "preview_rows": [],
                    "warnings": ["Worksheet is empty; no header or data rows were found."],
                })
                continue
            summary = _analyze_rows(
                header,
                row_iterator,
                infer_csv_strings=False,
                sheet_name=worksheet.title,
            )
            worksheets.append(summary)

        primary = next(
            (sheet for sheet in worksheets if sheet["column_count"] > 0),
            worksheets[0],
        )
        return {
            "row_count": sum(sheet["row_count"] for sheet in worksheets),
            "column_count": sum(sheet["column_count"] for sheet in worksheets),
            "duplicate_row_count": sum(
                sheet["duplicate_row_count"] for sheet in worksheets
            ),
            "columns": primary["columns"],
            "preview_rows": primary["preview_rows"],
            "warnings": [
                f"{sheet['sheet_name']}: {warning}"
                for sheet in worksheets
                for warning in sheet["warnings"]
            ],
            "sheet_name": primary["sheet_name"],
            "worksheets": worksheets,
        }
    finally:
        workbook.close()


def inspect_json(content: bytes) -> dict[str, Any]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise DatasetContentError("The JSON file must be valid UTF-8.") from error
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as error:
        raise DatasetContentError("The JSON file is malformed.") from error
    if isinstance(payload, dict):
        rows: list[tuple[Any, Any]] = []
        def _collect(obj: Any, prefix: str = "") -> None:
            if isinstance(obj, dict):
                for key, val in obj.items():
                    path = f"{prefix}.{key}" if prefix else str(key)
                    if isinstance(val, dict):
                        _collect(val, path)
                    else:
                        rows.append((path, json.dumps(val) if isinstance(val, list) else val))
        _collect(payload)
        if not rows:
            raise DatasetContentError("The JSON object contains no engineering fields.")
        return _analyze_rows(["Parameter", "Value"], rows, infer_csv_strings=False)
    if isinstance(payload, list) and payload and all(isinstance(item, dict) for item in payload):
        headers = list(dict.fromkeys(key for row in payload for key in row.keys()))
        rows = [tuple(row.get(key) for key in headers) for row in payload]
        return _analyze_rows(headers, rows, infer_csv_strings=False)
    raise DatasetContentError("The JSON dataset must be a non-empty JSON object or array of objects.")


def get_storage_root(settings: Settings) -> Path:
    configured_root = settings.dataset_storage_dir.expanduser()
    if not configured_root.is_absolute():
        configured_root = PROJECT_ROOT / configured_root
    root = configured_root.resolve()
    frontend_root = (PROJECT_ROOT / "frontend").resolve()
    if root == frontend_root or frontend_root in root.parents:
        raise DatasetStorageError("Dataset storage must be outside the frontend directory.")
    return root


def _storage_path(settings: Settings, storage_filename: str) -> Path:
    if not _SAFE_STORAGE_NAME.fullmatch(storage_filename):
        raise DatasetStorageError("The stored dataset filename is invalid.")
    root = get_storage_root(settings)
    path = (root / storage_filename).resolve()
    if path.parent != root:
        raise DatasetStorageError("The stored dataset path is invalid.")
    return path


def store_dataset_file(
    settings: Settings,
    file_format: str,
    content: bytes,
) -> tuple[str, Path]:
    if file_format not in {"csv", "xlsx", "json"}:
        raise DatasetStorageError("The dataset file format is invalid.")
    root = get_storage_root(settings)
    root.mkdir(parents=True, exist_ok=True)
    storage_filename = f"{uuid4().hex}.{file_format}"
    destination = _storage_path(settings, storage_filename)
    temporary_path = root / f".{uuid4().hex}.upload"
    try:
        with temporary_path.open("xb") as stored_file:
            stored_file.write(content)
            stored_file.flush()
            os.fsync(stored_file.fileno())
        os.replace(temporary_path, destination)
    except OSError:
        if temporary_path.exists():
            temporary_path.unlink()
        raise
    return storage_filename, destination


def stage_dataset_file_deletion(
    settings: Settings,
    storage_filename: str,
) -> Path:
    source = _storage_path(settings, storage_filename)
    if not source.is_file():
        raise FileNotFoundError("The stored dataset file is missing.")
    staged_path = source.parent / f".{uuid4().hex}.deleting"
    os.replace(source, staged_path)
    return staged_path


def restore_staged_dataset_file(
    settings: Settings,
    storage_filename: str,
    staged_path: Path,
) -> None:
    destination = _storage_path(settings, storage_filename)
    os.replace(staged_path, destination)
