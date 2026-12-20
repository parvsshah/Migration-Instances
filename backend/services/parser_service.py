import csv
import json
import io
from typing import Optional
import sys
import os
import math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.server_record import ServerRecord
from utils.constants import COLUMN_ALIASES, OS_TO_PRICING_MAP

def _find_column(headers: list, field: str) -> Optional[str]:
    """Find actual column name from headers matching field aliases."""
    aliases = COLUMN_ALIASES.get(field, [field])
    for alias in aliases:
        for h in headers:
            if str(h).strip().lower() == alias.lower():
                return h
    return None

def _extract_field(row: dict, field: str, default=None):
    """Extract field value from row using column aliases."""
    col = _find_column(list(row.keys()), field)
    if col is None:
        return default
    val = row.get(col)
    if val is None or (isinstance(val, str) and val.strip() == ""):
        return default
    return val

def _safe_float(val, field_name: str = "") -> Optional[float]:
    """Convert a supplied numeric value, rejecting malformed/non-finite values."""
    if val is None or (isinstance(val, str) and not val.strip()):
        return None
    try:
        number = float(str(val).replace(",", "").strip())
    except (ValueError, TypeError):
        label = field_name or "numeric field"
        raise ValueError(f"{label} must be a valid number, got {val!r}")
    if not math.isfinite(number):
        label = field_name or "numeric field"
        raise ValueError(f"{label} must be a finite number, got {val!r}")
    return number


def _normalize_os(value: object) -> str:
    """Normalize known operating-system labels without hiding unknown platforms."""
    raw = str(value or "Linux").strip()
    if not raw:
        return "Linux"
    lookup = {str(key).strip().casefold(): mapped for key, mapped in OS_TO_PRICING_MAP.items()}
    return lookup.get(raw.casefold(), raw)


def _validate_headers(headers: list) -> None:
    """Ensure an inventory has unique headers and the minimum required columns."""
    cleaned = [str(header).strip() if header is not None else "" for header in headers]
    if not cleaned or not any(cleaned):
        raise ValueError("Inventory is empty or missing a header row")
    normalized = [header.casefold() for header in cleaned if header]
    duplicates = sorted({header for header in normalized if normalized.count(header) > 1})
    if duplicates:
        raise ValueError(f"Duplicate column headers are not allowed: {', '.join(duplicates)}")
    for required in ("server_id", "allocated_vcpu", "allocated_memory_gb"):
        if _find_column(cleaned, required) is None:
            raise ValueError(f"Missing required column: {required}")

def normalize_record(raw: dict) -> ServerRecord:
    """Normalize a raw dict row into a ServerRecord."""
    server_id = str(_extract_field(raw, "server_id") or "").strip()
    server_name = str(_extract_field(raw, "server_name") or "").strip()
    source_provider = str(_extract_field(raw, "source_provider") or "").strip()
    source_instance_type = str(_extract_field(raw, "source_instance_type") or "").strip()
    
    allocated_vcpu = _safe_float(_extract_field(raw, "allocated_vcpu"), "allocated_vcpu")
    allocated_memory_gb = _safe_float(_extract_field(raw, "allocated_memory_gb"), "allocated_memory_gb")

    operating_system = _extract_field(raw, "operating_system") or "Linux"
    normalized_os = _normalize_os(operating_system)

    cpu_p95_raw = _extract_field(raw, "cpu_p95_percent")
    memory_p95_raw = _extract_field(raw, "memory_p95_percent")
    cpu_p95 = _safe_float(cpu_p95_raw, "cpu_p95_percent")
    memory_p95 = _safe_float(memory_p95_raw, "memory_p95_percent")
    
    measurement_days_raw = _extract_field(raw, "measurement_period_days")
    measurement_days = None
    if measurement_days_raw is not None:
        parsed_days = _safe_float(measurement_days_raw, "measurement_period_days")
        if parsed_days is not None:
            if not parsed_days.is_integer():
                raise ValueError("measurement_period_days must be a whole number")
            measurement_days = int(parsed_days)
    
    return ServerRecord(
        server_id=server_id,
        server_name=server_name,
        source_provider=source_provider,
        source_instance_type=source_instance_type,
        allocated_vcpu=allocated_vcpu,
        allocated_memory_gb=allocated_memory_gb,
        operating_system=normalized_os,
        cpu_p95_percent=cpu_p95,
        memory_p95_percent=memory_p95,
        measurement_period_days=measurement_days,
    )

def validate_record(record: ServerRecord, index: int = 0) -> list:
    """Validate a single ServerRecord. Returns list of error strings."""
    errors = []
    prefix = f"Record {index+1} (id={record.server_id!r})"
    
    if not record.server_id:
        errors.append(f"{prefix}: server_id is required and must be non-empty")
    
    if record.allocated_vcpu is None:
        errors.append(f"{prefix}: allocated_vcpu is required")
    elif record.allocated_vcpu <= 0:
        errors.append(f"{prefix}: allocated_vcpu must be > 0, got {record.allocated_vcpu}")
    
    if record.allocated_memory_gb is None:
        errors.append(f"{prefix}: allocated_memory_gb is required")
    elif record.allocated_memory_gb <= 0:
        errors.append(f"{prefix}: allocated_memory_gb must be > 0, got {record.allocated_memory_gb}")
    
    if record.cpu_p95_percent is not None:
        if not (0 <= record.cpu_p95_percent <= 100):
            errors.append(f"{prefix}: cpu_p95_percent must be between 0 and 100, got {record.cpu_p95_percent}")
    
    if record.memory_p95_percent is not None:
        if not (0 <= record.memory_p95_percent <= 100):
            errors.append(f"{prefix}: memory_p95_percent must be between 0 and 100, got {record.memory_p95_percent}")

    if record.measurement_period_days is not None and record.measurement_period_days <= 0:
        errors.append(f"{prefix}: measurement_period_days must be > 0, got {record.measurement_period_days}")

    if not record.operating_system or not record.operating_system.strip():
        errors.append(f"{prefix}: operating_system must be non-empty")

    return errors

def validate_records(records: list) -> tuple:
    """Validate all records. Returns (valid_records, error_messages)."""
    valid_records = []
    all_errors = []
    
    for i, record in enumerate(records):
        errors = validate_record(record, i)
        if errors:
            all_errors.extend(errors)
        else:
            valid_records.append(record)
    
    return valid_records, all_errors

def parse_csv(file_content: bytes) -> list:
    """Parse CSV file content and return list of normalized ServerRecords."""
    try:
        text = file_content.decode("utf-8-sig")  # Handle BOM
    except UnicodeDecodeError as exc:
        raise ValueError("CSV must be UTF-8 encoded") from exc
    reader = csv.DictReader(io.StringIO(text))
    _validate_headers(reader.fieldnames or [])
    records = []
    for row_number, row in enumerate(reader, start=2):
        if not row or all(value is None or str(value).strip() == "" for value in row.values()):
            continue
        if None in row:
            raise ValueError(f"CSV row {row_number} has more values than the header")
        try:
            record = normalize_record(dict(row))
            records.append(record)
        except Exception as e:
            raise ValueError(f"Failed to parse CSV row {row_number}: {e}") from e
    if not records:
        raise ValueError("CSV contains a header but no server records")
    return records

def parse_xlsx(file_content: bytes) -> list:
    """Parse XLSX file content and return list of normalized ServerRecords."""
    try:
        import openpyxl
    except ImportError:
        raise ImportError("openpyxl is required for XLSX parsing. Install with: pip install openpyxl")
    
    try:
        wb = openpyxl.load_workbook(io.BytesIO(file_content), read_only=True, data_only=True)
    except Exception as exc:
        raise ValueError("Invalid XLSX workbook") from exc
    try:
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            raise ValueError("XLSX workbook is empty")

        headers = [str(h).strip() if h is not None else "" for h in rows[0]]
        _validate_headers(headers)
        records = []

        for row_number, row in enumerate(rows[1:], start=2):
            if all(v is None or str(v).strip() == "" for v in row):
                continue
            row_dict = {headers[i]: row[i] for i in range(len(headers)) if i < len(row)}
            try:
                record = normalize_record(row_dict)
                records.append(record)
            except Exception as exc:
                raise ValueError(f"Failed to parse XLSX row {row_number}: {exc}") from exc

        if not records:
            raise ValueError("XLSX workbook contains a header but no server records")
        return records
    finally:
        wb.close()

def parse_json(file_content: bytes) -> list:
    """Parse JSON file content and return list of normalized ServerRecords."""
    data = json.loads(file_content.decode("utf-8"))
    if isinstance(data, dict):
        data = [data]
    
    if not isinstance(data, list):
        raise ValueError("JSON must be an array of objects or a single object")
    if not data:
        raise ValueError("JSON inventory must contain at least one server record")

    records = []
    for item in data:
        if not isinstance(item, dict):
            raise ValueError(f"Each JSON item must be an object, got {type(item).__name__}")
        try:
            record = normalize_record(item)
            records.append(record)
        except Exception as e:
            raise ValueError(f"Failed to parse JSON item: {e}")
    
    return records

def parse_file(file_content: bytes, file_name: str) -> list:
    """Auto-detect format and parse file."""
    ext = file_name.lower().rsplit(".", 1)[-1] if "." in file_name else ""

    if ext == "xls":
        raise ValueError("Legacy .xls files are not supported. Save the workbook as .xlsx and upload it again.")
    if ext == "csv":
        return parse_csv(file_content)
    elif ext == "xlsx":
        return parse_xlsx(file_content)
    elif ext == "json":
        return parse_json(file_content)
    else:
        raise ValueError(f"Unsupported file format: .{ext}. Supported: csv, xlsx, json")
