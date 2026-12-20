import json

import pytest
from io import BytesIO
import openpyxl

from services.parser_service import (
    normalize_record,
    parse_csv,
    parse_file,
    parse_json,
    validate_record,
    validate_records,
)


def test_normalize_record_supports_aliases_and_os_case_insensitive():
    record = normalize_record({
        "id": "vm-01",
        "vCPU": "4",
        "memoryGiB": "16",
        "OS": "uBuNtU",
        "cpuP95": "65",
        "memP95": "70",
    })

    assert record.server_id == "vm-01"
    assert record.allocated_vcpu == 4
    assert record.allocated_memory_gb == 16
    assert record.operating_system == "Linux"
    assert record.cpu_p95_percent == 65
    assert record.memory_p95_percent == 70


def test_normalize_record_defaults_os_to_linux():
    record = normalize_record({"server_id": "a", "allocated_vcpu": 2, "allocated_memory_gb": 8})
    assert record.operating_system == "Linux"


@pytest.mark.parametrize("field,value", [
    ("allocated_vcpu", "four"),
    ("allocated_memory_gb", "sixteen"),
    ("cpu_p95_percent", "unknown"),
    ("memory_p95_percent", "unknown"),
    ("allocated_vcpu", "NaN"),
    ("allocated_memory_gb", "inf"),
])
def test_normalize_record_rejects_invalid_numeric_values(field, value):
    raw = {"server_id": "vm-1", "allocated_vcpu": 2, "allocated_memory_gb": 8}
    raw[field] = value
    with pytest.raises(ValueError, match=field):
        normalize_record(raw)


@pytest.mark.parametrize("field,value", [
    ("allocated_vcpu", 0),
    ("allocated_memory_gb", -1),
    ("cpu_p95_percent", -0.1),
    ("cpu_p95_percent", 100.1),
    ("memory_p95_percent", -1),
    ("memory_p95_percent", 101),
    ("measurement_period_days", 0),
])
def test_validate_record_rejects_out_of_range_values(field, value):
    raw = {"server_id": "vm-1", "allocated_vcpu": 2, "allocated_memory_gb": 8}
    raw[field] = value
    errors = validate_record(normalize_record(raw))
    assert any(field in error for error in errors)


def test_validate_records_separates_valid_and_invalid_records():
    valid = normalize_record({"server_id": "ok", "allocated_vcpu": 2, "allocated_memory_gb": 8})
    invalid = normalize_record({"server_id": "bad", "allocated_vcpu": 0, "allocated_memory_gb": 8})
    good, errors = validate_records([valid, invalid])
    assert good == [valid]
    assert len(errors) == 1
    assert "bad" in errors[0]


def test_parse_csv_supports_utf8_bom_and_skips_blank_rows():
    content = b"\xef\xbb\xbfserver_id,vcpu,memory_gb,os\nvm-1,2,8,Ubuntu\n,,,\n"
    records = parse_csv(content)
    assert len(records) == 1
    assert records[0].server_id == "vm-1"
    assert records[0].operating_system == "Linux"


def test_parse_csv_rejects_missing_required_header():
    with pytest.raises(ValueError, match="Missing required column: allocated_vcpu"):
        parse_csv(b"server_id,memory_gb\nvm-1,8\n")


def test_parse_csv_rejects_duplicate_headers():
    with pytest.raises(ValueError, match="Duplicate column headers"):
        parse_csv(b"server_id,server_id,vcpu,memory_gb\na,b,2,8\n")


def test_parse_csv_rejects_empty_inventory():
    with pytest.raises(ValueError, match="no server records"):
        parse_csv(b"server_id,vcpu,memory_gb\n")


def test_parse_csv_rejects_malformed_numeric_row_with_row_number():
    with pytest.raises(ValueError, match="CSV row 2.*allocated_vcpu"):
        parse_csv(b"server_id,vcpu,memory_gb\nvm-1,nope,8\n")


def test_parse_csv_rejects_non_utf8():
    with pytest.raises(ValueError, match="UTF-8"):
        parse_csv(b"\xff\xfe\x00")


def test_parse_json_accepts_single_object_and_list():
    single = parse_json(json.dumps({"server_id": "one", "vcpu": 2, "memory_gb": 4}).encode())
    multiple = parse_json(json.dumps([
        {"server_id": "one", "vcpu": 2, "memory_gb": 4},
        {"server_id": "two", "vcpu": 4, "memory_gb": 8},
    ]).encode())
    assert len(single) == 1
    assert len(multiple) == 2


def test_parse_json_rejects_non_object_items_and_empty_list():
    with pytest.raises(ValueError, match="Each JSON item must be an object"):
        parse_json(b"[1]")
    with pytest.raises(ValueError, match="at least one"):
        parse_json(b"[]")


def test_parse_file_rejects_legacy_xls_explicitly():
    with pytest.raises(ValueError, match="Legacy .xls"):
        parse_file(b"not really excel", "inventory.xls")


def test_parse_file_rejects_unknown_extension():
    with pytest.raises(ValueError, match="Unsupported file format"):
        parse_file(b"", "inventory.txt")


def make_xlsx(rows):
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    for row in rows:
        sheet.append(row)
    buffer = BytesIO()
    workbook.save(buffer)
    workbook.close()
    return buffer.getvalue()


def test_parse_xlsx_reads_workbook_and_skips_blank_rows():
    content = make_xlsx([
        ["server_id", "vcpu", "memory_gb", "os"],
        ["xlsx-1", 4, 16, "Windows Server"],
        [None, None, None, None],
    ])
    records = parse_file(content, "inventory.xlsx")
    assert len(records) == 1
    assert records[0].operating_system == "Windows"


def test_parse_xlsx_rejects_workbook_without_records():
    content = make_xlsx([["server_id", "vcpu", "memory_gb"]])
    with pytest.raises(ValueError, match="no server records"):
        parse_file(content, "inventory.xlsx")


def test_parse_xlsx_rejects_invalid_workbook_bytes():
    with pytest.raises(ValueError, match="Invalid XLSX"):
        parse_file(b"not-an-xlsx", "inventory.xlsx")


def test_sample_inventory_fixture_parses_three_servers():
    from pathlib import Path
    fixture = Path(__file__).parents[1] / "fixtures" / "sample_inventory.csv"
    records = parse_file(fixture.read_bytes(), fixture.name)
    assert len(records) == 3
    assert records[0].source_provider == "Azure"
    assert records[1].operating_system == "Windows"
