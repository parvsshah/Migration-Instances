import pytest

from models.server_record import EC2Instance, ServerRecord
from services.mapping_service import map_inventory, map_server_record


def inst(name, cpu, memory, price, network="Moderate", current=True, arch=None):
    return EC2Instance(
        instance_type=name, vcpu=cpu, memory_gb=memory,
        arch=arch or ["x86_64"], network_performance=network,
        instance_family=name.split(".")[0], current_generation=current,
    )


def quote(hourly):
    return {"available": True, "hourly_price": hourly,
            "monthly_price": round(hourly * 730, 6), "currency": "USD"}


def record(strategy="standard", os="Linux", cpu=1.5, memory=6, cpu_p95=None, mem_p95=None):
    return ServerRecord(
        server_id="srv-1", allocated_vcpu=cpu, allocated_memory_gb=memory,
        operating_system=os, cpu_p95_percent=cpu_p95,
        memory_p95_percent=mem_p95, region="ap-south-1",
        optimization_strategy=strategy,
    )


@pytest.fixture
def catalog():
    return [
        inst("t3.large", 2, 8, 0.08),
        inst("m6i.large", 2, 8, 0.10, "Up to 12.5 Gigabit"),
        inst("m6i.xlarge", 4, 16, 0.20, "Up to 12.5 Gigabit"),
        inst("c6i.2xlarge", 8, 16, 0.30, "Up to 12.5 Gigabit"),
        inst("r6i.large", 2, 16, 0.13, "Up to 12.5 Gigabit"),
        inst("m7g.large", 2, 8, 0.07, arch=["arm64"]),
    ]


def test_standard_returns_smallest_cost_tie_fit_and_price(catalog):
    result = map_server_record(record(), catalog, pricing_lookup=lambda t, r, o: quote({
        "t3.large": 0.08, "m6i.large": 0.10, "m6i.xlarge": 0.20,
        "c6i.2xlarge": 0.30, "r6i.large": 0.13,
    }[t]))
    assert result.recommendation["instance_type"] == "t3.large"
    assert result.recommendation["monthly_price"] == 58.4
    assert len(result.alternatives) <= 3


def test_cost_optimized_chooses_lowest_priced_candidate(catalog):
    result = map_server_record(record("cost_optimized"), catalog,
        pricing_lookup=lambda t, r, o: quote({
            "t3.large": 0.08, "m6i.large": 0.10, "m6i.xlarge": 0.20,
            "c6i.2xlarge": 0.30, "r6i.large": 0.13,
        }[t]))
    assert result.recommendation["instance_type"] == "t3.large"
    assert "Lowest verified" in " ".join(result.selection_reason)


def test_performance_strategy_prioritizes_network_and_capacity(catalog):
    result = map_server_record(record("performance"), catalog,
        pricing_lookup=lambda t, r, o: quote(0.5))
    assert result.recommendation["instance_type"] == "c6i.2xlarge"
    assert "network tier" in " ".join(result.selection_reason)


def test_filters_instances_that_do_not_meet_both_resources(catalog):
    result = map_server_record(record(cpu=4, memory=20), catalog,
        pricing_lookup=lambda *args: quote(1.0))
    assert result.recommendation == {}
    assert any("No offered EC2" in warning for warning in result.warnings)


def test_conservative_architecture_excludes_arm_only_candidate(catalog):
    result = map_server_record(record(), catalog,
        pricing_lookup=lambda *args: quote(0.1))
    assert result.recommendation["instance_type"] != "m7g.large"
    assert any("x86_64 is assumed" in warning for warning in result.warnings)


def test_windows_pricing_os_is_passed_through(catalog):
    seen = []
    def lookup(instance_type, region, os_name):
        seen.append(os_name)
        return quote(0.2)
    map_server_record(record(os="Windows Server 2022"), catalog, pricing_lookup=lookup)
    assert seen and set(seen) == {"Windows Server 2022"}


def test_unavailable_prices_do_not_become_zero_cost(catalog):
    result = map_server_record(record("cost_optimized"), catalog,
        pricing_lookup=lambda *args: {"available": False, "reason": "not found"})
    assert result.recommendation["hourly_price"] is None
    assert any("not be guaranteed" in warning for warning in result.warnings)


def test_price_lookup_exception_falls_back_to_capacity(catalog):
    result = map_server_record(record(), catalog,
        pricing_lookup=lambda *args: (_ for _ in ()).throw(RuntimeError("pricing down")))
    assert result.recommendation["instance_type"]
    assert any("Pricing lookup failed" in warning for warning in result.warnings)


def test_candidate_pricing_is_bounded_and_warning_explains(catalog):
    calls = []
    result = map_server_record(record(), catalog,
        pricing_lookup=lambda t, r, o: calls.append(t) or quote(0.1),
        max_priced_candidates=2)
    assert len(calls) == 2
    assert any("closest-fit candidates" in warning for warning in result.warnings)


def test_p95_cpu_and_memory_are_calculated_independently(catalog):
    result = map_server_record(record(cpu_p95=50, mem_p95=90), catalog,
        headroom=0.2, pricing_lookup=lambda *args: quote(0.2))
    assert result.requirements["required_vcpu"] == 0.9
    assert result.requirements["required_memory_gb"] == 6.48
    assert any("not assumed to occur" in warning for warning in result.warnings)


def test_unknown_os_returns_row_error_in_inventory_mapping(catalog):
    rows = map_inventory([record(os="Solaris")], catalog,
                         pricing_lookup=lambda *args: quote(0.1))
    assert rows[0]["status"] == "failed"
    assert "Unsupported operating system" in rows[0]["error"]


def test_invalid_strategy_is_rejected(catalog):
    with pytest.raises(ValueError, match="Unsupported optimization"):
        map_server_record(record("random"), catalog,
                          pricing_lookup=lambda *args: quote(0.1))


def test_alternatives_are_distinct(catalog):
    result = map_server_record(record(), catalog,
        pricing_lookup=lambda t, r, o: quote(0.1))
    names = [result.recommendation["instance_type"]] + [x["instance_type"] for x in result.alternatives]
    assert len(names) == len(set(names))


def test_known_price_ranks_ahead_of_unavailable_price_for_standard(catalog):
    def lookup(instance_type, *_):
        if instance_type == "t3.large":
            return {"available": False, "reason": "not returned"}
        return quote(0.15)
    result = map_server_record(record(), catalog, pricing_lookup=lookup)
    assert result.recommendation["instance_type"] != "t3.large"
    assert result.recommendation["pricing_available"] is True
