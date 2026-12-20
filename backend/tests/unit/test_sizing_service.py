import pytest

from models.server_record import ServerRecord
from services.sizing_service import calculate_requirements


def make_record(cpu_p95=None, memory_p95=None):
    return ServerRecord(
        server_id="server-1",
        allocated_vcpu=8,
        allocated_memory_gb=32,
        operating_system="Linux",
        cpu_p95_percent=cpu_p95,
        memory_p95_percent=memory_p95,
    )


def test_p95_requirements_are_calculated_independently_with_headroom():
    result = calculate_requirements(make_record(50, 75), headroom=0.2)
    assert result["required_vcpu"] == 4.8
    assert result["required_memory_gb"] == 28.8
    assert result["min_vcpu_integer"] == 5
    assert result["p95_used"] is True


def test_missing_p95_uses_allocated_capacity_plus_headroom_per_resource():
    result = calculate_requirements(make_record(cpu_p95=50), headroom=0.25)
    assert result["required_vcpu"] == 5.0
    assert result["required_memory_gb"] == 40.0
    assert result["p95_used"] is True


def test_no_p95_uses_allocated_capacity_plus_headroom():
    result = calculate_requirements(make_record(), headroom=0.2)
    assert result["required_vcpu"] == 9.6
    assert result["required_memory_gb"] == 38.4
    assert result["p95_used"] is False


def test_zero_p95_is_floored_to_minimum_sensible_resource():
    result = calculate_requirements(make_record(0, 0), headroom=0)
    assert result["required_vcpu"] == 0.5
    assert result["required_memory_gb"] == 0.5


@pytest.mark.parametrize("headroom", [-0.01, 1.01, float("nan"), float("inf"), "0.2"])
def test_invalid_headroom_is_rejected(headroom):
    with pytest.raises(ValueError, match="headroom"):
        calculate_requirements(make_record(), headroom=headroom)


def test_default_headroom_is_twenty_percent():
    result = calculate_requirements(make_record())
    assert result["headroom_applied"] == 0.2
