import csv
import hashlib
import io
import json
import math
import os
import re
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any
from uuid import uuid4
from xml.etree.ElementTree import ParseError

from defusedxml.common import DefusedXmlException
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from backend.app.core.config import Settings
from backend.app.models.dataset import Dataset
from backend.app.schemas.scientific import ColumnMapping
from backend.app.services.datasets import (
    MAX_DATASET_UPLOAD_BYTES,
    DatasetStorageError,
    get_storage_root,
)

PIPELINE_VERSION = "1.0.0"
MAX_DERIVED_DATASET_BYTES = 256 * 1024 * 1024
_SAFE_ORIGINAL_NAME = re.compile(r"^[0-9a-f]{32}\.(csv|xlsx)$")
_SAFE_DERIVED_NAME = re.compile(r"^[0-9a-f]{32}\.jsonl$")
_MAX_INVALID_ROWS_REPORTED = 100


class ScientificPipelineError(ValueError):
    pass


@dataclass(frozen=True)
class SourceHeader:
    names: list[str]
    sheet_name: str | None


@dataclass(frozen=True)
class SourceRow:
    number: int
    values: list[Any]


@dataclass(frozen=True)
class XlsxValue:
    value: Any
    formula: str | None = None
    cached_value: Any = None


def _safe_json_value(value: Any) -> str | int | float | bool | None:
    if value is None or isinstance(value, (str, int, bool)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ScientificPipelineError("Non-finite values cannot be processed.")
        return value
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (date, datetime, time)):
        return value.isoformat()
    raise ScientificPipelineError("A source cell contains an unsupported value.")


def _cell_source_value(value: Any) -> Any:
    if isinstance(value, XlsxValue):
        if value.formula is not None:
            return {
                "formula": value.formula,
                "cached_value": _safe_json_value(value.cached_value),
            }
        return _safe_json_value(value.value)
    return _safe_json_value(value)


def _iter_csv(content: bytes) -> Iterator[SourceHeader | SourceRow]:
    try:
        stream = io.TextIOWrapper(io.BytesIO(content), encoding="utf-8-sig", newline="")
        reader = csv.reader(stream, strict=True)
        try:
            header = next(reader)
        except StopIteration as error:
            raise ScientificPipelineError("The CSV source has no header row.") from error
        yield SourceHeader(names=[str(value) for value in header], sheet_name=None)
        for row_number, row in enumerate(reader, start=2):
            yield SourceRow(number=row_number, values=row)
    except (UnicodeDecodeError, csv.Error) as error:
        raise ScientificPipelineError("The CSV source is malformed or not UTF-8.") from error


def _iter_xlsx(
    content: bytes,
    sheet_name: str | None = None,
) -> Iterator[SourceHeader | SourceRow]:
    formula_book = None
    try:
        formula_book = load_workbook(
            io.BytesIO(content),
            read_only=True,
            data_only=False,
            keep_links=False,
        )
        cached_book = load_workbook(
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
        if formula_book is not None:
            formula_book.close()
        raise ScientificPipelineError("The XLSX source could not be opened safely.") from error

    try:
        if not formula_book.worksheets or not cached_book.worksheets:
            raise ScientificPipelineError("The XLSX source contains no worksheet.")
        if sheet_name is None:
            if len(formula_book.worksheets) > 1:
                raise ScientificPipelineError(
                    "Select a worksheet before processing a multi-worksheet workbook."
                )
            formula_sheet = formula_book.worksheets[0]
        else:
            formula_sheet = next(
                (sheet for sheet in formula_book.worksheets if sheet.title == sheet_name),
                None,
            )
            if formula_sheet is None:
                raise ScientificPipelineError("The selected worksheet is not present in the workbook.")
        cached_sheet = next(
            (sheet for sheet in cached_book.worksheets if sheet.title == formula_sheet.title),
            None,
        )
        if cached_sheet is None:
            raise ScientificPipelineError("The selected worksheet has no matching cached-value sheet.")
        formula_rows = formula_sheet.iter_rows(values_only=False)
        cached_rows = cached_sheet.iter_rows(values_only=False)
        header_found = False
        for row_number, (formula_row, cached_row) in enumerate(
            zip(formula_rows, cached_rows),
            start=1,
        ):
            if not header_found:
                if not any(
                    cell.value is not None and
                    (not isinstance(cell.value, str) or cell.value.strip())
                    for cell in formula_row
                ):
                    continue
                header_values: list[str] = []
                for index, cell in enumerate(formula_row):
                    cached_cell = cached_row[index] if index < len(cached_row) else None
                    value = (
                        cached_cell.value
                        if cell.data_type == "f" and cached_cell is not None
                        else cell.value
                    )
                    header_values.append("" if value is None else str(value))
                yield SourceHeader(names=header_values, sheet_name=formula_sheet.title)
                header_found = True
                continue
            if not any(
                cell.value is not None and
                (not isinstance(cell.value, str) or cell.value.strip())
                for cell in formula_row
            ):
                continue
            values: list[Any] = []
            for index, cell in enumerate(formula_row):
                cached_cell = cached_row[index] if index < len(cached_row) else None
                if cell.data_type == "f":
                    values.append(
                        XlsxValue(
                            value=None,
                            formula=str(cell.value),
                            cached_value=cached_cell.value if cached_cell is not None else None,
                        )
                    )
                else:
                    values.append(XlsxValue(value=cell.value))
            yield SourceRow(number=row_number, values=values)
        if not header_found:
            raise ScientificPipelineError("The selected worksheet has no header or data rows.")
    except (KeyError, OSError, TypeError, ValueError, zipfile.BadZipFile) as error:
        if isinstance(error, ScientificPipelineError):
            raise
        raise ScientificPipelineError("The XLSX source is malformed.") from error
    finally:
        formula_book.close()
        cached_book.close()


def _source_rows(
    content: bytes,
    file_format: str,
    sheet_name: str | None = None,
) -> Iterator[SourceHeader | SourceRow]:
    if file_format == "csv":
        if sheet_name is not None:
            raise ScientificPipelineError("CSV sources do not have worksheets.")
        yield from _iter_csv(content)
    elif file_format == "xlsx":
        yield from _iter_xlsx(content, sheet_name)
    else:
        raise ScientificPipelineError("Only CSV and XLSX sources can be processed.")


def _get_original_path(settings: Settings, storage_filename: str) -> Path:
    if not _SAFE_ORIGINAL_NAME.fullmatch(storage_filename):
        raise DatasetStorageError("The stored dataset name is invalid.")
    root = get_storage_root(settings)
    path = (root / storage_filename).resolve()
    if path.parent != root:
        raise DatasetStorageError("The stored dataset path is invalid.")
    return path


def get_processed_artifact_path(settings: Settings, artifact_filename: str) -> Path:
    if not _SAFE_DERIVED_NAME.fullmatch(artifact_filename):
        raise DatasetStorageError("The processed dataset name is invalid.")
    storage_root = get_storage_root(settings)
    root = (storage_root / "processed").resolve()
    if root.parent != storage_root:
        raise DatasetStorageError("The processed storage path is invalid.")
    path = (root / artifact_filename).resolve()
    if path.parent != root:
        raise DatasetStorageError("The processed dataset path is invalid.")
    return path


def read_original_dataset(settings: Settings, dataset: Dataset) -> bytes:
    original_path = _get_original_path(settings, dataset.storage_filename)
    try:
        if original_path.stat().st_size != dataset.file_size:
            raise ScientificPipelineError("The original dataset size no longer matches its upload record.")
        if dataset.file_size > MAX_DATASET_UPLOAD_BYTES:
            raise ScientificPipelineError("The original dataset exceeds the processing size limit.")
        content = original_path.read_bytes()
    except OSError as error:
        raise DatasetStorageError("The original dataset file is unavailable.") from error
    if hashlib.sha256(content).hexdigest() != dataset.content_sha256:
        raise ScientificPipelineError("The original dataset hash no longer matches its upload record.")
    return content


def _is_missing(value: Any) -> bool:
    if isinstance(value, XlsxValue):
        if value.formula is not None:
            value = value.cached_value
        else:
            value = value.value
    return value is None or (isinstance(value, str) and not value.strip())


def _type_valid(value: Any, expected_type: str) -> bool:
    if _is_missing(value) or expected_type in {"unspecified", "text"}:
        return True
    if isinstance(value, XlsxValue):
        if value.formula is not None:
            value = value.cached_value
            if value is None:
                return False
        else:
            value = value.value
    if expected_type == "boolean":
        return isinstance(value, bool) or (
            isinstance(value, str) and value.strip().casefold() in {"true", "false"}
        )
    if expected_type == "date":
        if isinstance(value, datetime):
            return False
        if isinstance(value, date):
            return True
        if isinstance(value, str):
            try:
                date.fromisoformat(value.strip())
                return True
            except ValueError:
                return False
        return False
    if expected_type == "datetime":
        if isinstance(value, datetime):
            return True
        if isinstance(value, str):
            try:
                datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
                return True
            except ValueError:
                return False
        return False
    if expected_type in {"numeric", "integer"}:
        if isinstance(value, bool):
            return False
        try:
            number = Decimal(str(value).strip())
        except (InvalidOperation, ValueError):
            return False
        return number.is_finite() and (
            expected_type != "integer" or number == number.to_integral_value()
        )
    return False


def _write_json_line(file_handle, digest, line: dict[str, Any], byte_count: int) -> int:
    encoded = (
        json.dumps(
            line,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        )
        + "\n"
    ).encode("utf-8")
    next_size = byte_count + len(encoded)
    if next_size > MAX_DERIVED_DATASET_BYTES:
        raise ScientificPipelineError("The derived working copy exceeds the processing size limit.")
    file_handle.write(encoded)
    digest.update(encoded)
    return next_size


def build_processed_copy(
    settings: Settings,
    dataset: Dataset,
    mappings: list[ColumnMapping],
    sheet_name: str | None = None,
) -> dict[str, Any]:
    content = read_original_dataset(settings, dataset)
    source_hash = dataset.content_sha256

    sheet_structures = (dataset.structure or {}).get("worksheets", [])
    if dataset.file_format == "xlsx" and sheet_structures:
        if sheet_name is None:
            if len(sheet_structures) > 1:
                raise ScientificPipelineError(
                    "Select a worksheet before processing a multi-worksheet workbook."
                )
            selected_structure = sheet_structures[0]
            sheet_name = selected_structure["sheet_name"]
        else:
            selected_structure = next(
                (item for item in sheet_structures if item.get("sheet_name") == sheet_name),
                None,
            )
            if selected_structure is None:
                raise ScientificPipelineError("The selected worksheet is not in the uploaded workbook.")
    else:
        selected_structure = dataset.structure or {}
    record_iterator = iter(_source_rows(content, dataset.file_format, sheet_name))
    try:
        header = next(record_iterator)
    except StopIteration as error:
        raise ScientificPipelineError("The source dataset contains no header row.") from error
    if not isinstance(header, SourceHeader):
        raise ScientificPipelineError("The source dataset header is invalid.")
    if len(header.names) != selected_structure.get("column_count"):
        raise ScientificPipelineError("The source column count differs from the selected worksheet record.")

    for mapping in mappings:
        index = mapping.source_column_index
        if index >= len(header.names) or header.names[index] != mapping.source_column_name:
            raise ScientificPipelineError(
                f"Mapping for column index {index} does not match the stored source header."
            )

    mapped_indexes = {mapping.source_column_index for mapping in mappings}
    mapped_reports = {
        mapping.source_column_index: {
            "source_column_index": mapping.source_column_index,
            "source_column_name": mapping.source_column_name,
            "meaning_label": mapping.meaning_label,
            "role": mapping.role,
            "expected_type": mapping.expected_type,
            "data_classification": mapping.data_classification,
            "unit": mapping.unit,
            "unit_source": mapping.unit_source,
            "source_reference": mapping.source_reference,
            "invalid_value_count": 0,
            "invalid_source_rows": [],
            "formula_cell_count": 0,
        }
        for mapping in mappings
    }

    warnings = list(selected_structure.get("warnings", []))
    if not mappings:
        warnings.append("No explicit column mappings were supplied; no scientific meanings were inferred.")
    for mapping in mappings:
        if mapping.expected_type in {"numeric", "integer"} and not mapping.unit:
            warnings.append(
                f"Mapped quantitative column {mapping.source_column_index + 1} has no stated unit."
            )
        elif mapping.unit and not mapping.unit_source:
            warnings.append(
                f"Mapped column {mapping.source_column_index + 1} has a stated unit with no unit source."
            )
        if mapping.data_classification == "unknown":
            warnings.append(
                f"Mapped column {mapping.source_column_index + 1} has unknown data classification."
            )

    storage_root = get_storage_root(settings)
    output_root = (storage_root / "processed").resolve()
    if output_root.parent != storage_root:
        raise DatasetStorageError("The processed storage directory is invalid.")
    output_root.mkdir(parents=True, exist_ok=True)
    artifact_filename = f"{uuid4().hex}.jsonl"
    artifact_path = get_processed_artifact_path(settings, artifact_filename)
    temporary_path = output_root / f".{uuid4().hex}.processing"
    digest = hashlib.sha256()
    byte_count = 0
    source_row_count = 0
    total_formula_cells = 0

    try:
        with temporary_path.open("xb") as output_file:
            byte_count = _write_json_line(
                output_file,
                digest,
                {
                    "record_type": "schema",
                    "dataset_id": str(dataset.id),
                    "source_sha256": source_hash,
                    "pipeline_version": PIPELINE_VERSION,
                    "source_filename": dataset.original_filename,
                    "file_format": dataset.file_format,
                    "sheet_name": header.sheet_name,
                    "source_columns": header.names,
                    "column_mappings": [mapping.model_dump(mode="json") for mapping in mappings],
                },
                byte_count,
            )
            for source_row in record_iterator:
                if not isinstance(source_row, SourceRow):
                    raise ScientificPipelineError("The dataset row stream is invalid.")
                if len(source_row.values) != len(header.names):
                    raise ScientificPipelineError(
                        f"Source row {source_row.number} has an inconsistent number of columns."
                    )
                values = [
                    _cell_source_value(value)
                    for value in source_row.values
                ]
                for mapping in mappings:
                    value = source_row.values[mapping.source_column_index]
                    report = mapped_reports[mapping.source_column_index]
                    if isinstance(value, XlsxValue) and value.formula is not None:
                        report["formula_cell_count"] += 1
                        total_formula_cells += 1
                    if not _is_missing(value) and not _type_valid(value, mapping.expected_type):
                        report["invalid_value_count"] += 1
                        if len(report["invalid_source_rows"]) < _MAX_INVALID_ROWS_REPORTED:
                            report["invalid_source_rows"].append(source_row.number)
                byte_count = _write_json_line(
                    output_file,
                    digest,
                    {
                        "record_type": "source_row",
                        "source_row_number": source_row.number,
                        "values": values,
                    },
                    byte_count,
                )
                source_row_count += 1
            output_file.flush()
            os.fsync(output_file.fileno())

        if source_row_count != selected_structure.get("row_count"):
            raise ScientificPipelineError("The source row count differs from the selected worksheet record.")
        os.replace(temporary_path, artifact_path)
    except (OSError, ScientificPipelineError):
        if temporary_path.exists():
            temporary_path.unlink()
        if artifact_path.exists():
            artifact_path.unlink()
        raise

    for report in mapped_reports.values():
        if report["invalid_value_count"]:
            warnings.append(
                f"Mapped column {report['source_column_index'] + 1} contains "
                f"{report['invalid_value_count']} value(s) that do not match its declared type."
            )
        if report["formula_cell_count"]:
            warnings.append(
                f"Mapped column {report['source_column_index'] + 1} contains formula cells; "
                "formulas were preserved, not evaluated."
            )
    if total_formula_cells:
        warnings.append(
            f"{total_formula_cells} mapped formula cell(s) were preserved with cached values; "
            "no formula was evaluated."
        )
    warnings = list(dict.fromkeys(warnings))
    artifact_hash = digest.hexdigest()
    unmapped_columns = [
        {"source_column_index": index, "source_column_name": name}
        for index, name in enumerate(header.names)
        if index not in mapped_indexes
    ]
    report = {
        "validation_version": "1.0.0",
        "scientific_status": "not_assessed",
        "scientifically_verified": False,
        "source": {
            "dataset_id": str(dataset.id),
            "project_id": str(dataset.project_id),
            "source_filename": dataset.original_filename,
            "source_sha256": source_hash,
            "file_format": dataset.file_format,
            "sheet_name": header.sheet_name,
        },
        "output": {
            "artifact_sha256": artifact_hash,
            "pipeline_version": PIPELINE_VERSION,
        },
        "row_count": source_row_count,
        "column_count": len(header.names),
        "missing_values_by_column": [
            {
                "source_column_index": index,
                "source_column_name": column.get("name", ""),
                "missing_count": column.get("missing_count", 0),
            }
            for index, column in enumerate(selected_structure.get("columns", []))
        ],
        "duplicate_row_count": selected_structure.get("duplicate_row_count", 0),
        "columns": selected_structure.get("columns", []),
        "mappings": list(mapped_reports.values()),
        "unmapped_columns": unmapped_columns,
        "formula_cell_count": total_formula_cells,
        "transformations": [
            {
                "operation": "serialize_source_cells_to_jsonl",
                "parameters": {
                    "file_format": dataset.file_format,
                    "worksheet": header.sheet_name,
                    "formula_policy": "preserve_formula_and_cached_value_without_evaluation",
                    "value_conversion": "none",
                },
                "output_version": 1,
                "output_sha256": artifact_hash,
            },
            {
                "operation": "apply_explicit_column_mapping_metadata",
                "parameters": {"mapping_count": len(mappings), "mappings": [
                    mapping.model_dump(mode="json") for mapping in mappings
                ]},
                "output_version": 1,
                "output_sha256": artifact_hash,
            },
        ],
        "warnings": warnings,
    }
    return {
        "artifact_filename": artifact_filename,
        "artifact_path": artifact_path,
        "source_sha256": source_hash,
        "artifact_sha256": artifact_hash,
        "row_count": source_row_count,
        "column_count": len(header.names),
        "status": "completed_with_warnings" if warnings else "completed",
        "report": report,
        "steps": [
            {
                "sequence": 1,
                "operation": "serialize_source_cells_to_jsonl",
                "parameters": {
                    "file_format": dataset.file_format,
                    "worksheet": header.sheet_name,
                    "formula_policy": "preserve_formula_and_cached_value_without_evaluation",
                    "value_conversion": "none",
                },
                "output_sha256": artifact_hash,
            },
            {
                "sequence": 2,
                "operation": "apply_explicit_column_mapping_metadata",
                "parameters": {
                    "mapping_count": len(mappings),
                    "mappings": [mapping.model_dump(mode="json") for mapping in mappings],
                },
                "output_sha256": artifact_hash,
            },
        ],
    }


def read_processed_row(
    settings: Settings,
    artifact_filename: str,
    expected_sha256: str,
    source_row_number: int,
) -> dict[str, Any]:
    artifact_path = get_processed_artifact_path(settings, artifact_filename)
    try:
        digest = hashlib.sha256()
        with artifact_path.open("rb") as binary_file:
            for block in iter(lambda: binary_file.read(1024 * 1024), b""):
                digest.update(block)
        if digest.hexdigest() != expected_sha256:
            raise DatasetStorageError("The processed artifact hash does not match its registry record.")
        with artifact_path.open("r", encoding="utf-8") as file_handle:
            for line in file_handle:
                item = json.loads(line)
                if (
                    item.get("record_type") == "source_row"
                    and item.get("source_row_number") == source_row_number
                ):
                    return item
    except (OSError, json.JSONDecodeError) as error:
        raise DatasetStorageError("The processed dataset artifact could not be read.") from error
    raise ScientificPipelineError("The requested source row is not present in this processed version.")
