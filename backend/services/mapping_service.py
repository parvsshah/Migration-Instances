"""Deterministic EC2 candidate filtering and recommendation ranking."""
from __future__ import annotations

import math
import os
import re
from typing import Callable, Iterable, Optional

from models.server_record import EC2Instance, MappingResult, ServerRecord
from services.pricing_service import get_on_demand_price, normalize_operating_system
from services.sizing_service import calculate_requirements
from utils.constants import MAX_ALTERNATIVES

VALID_STRATEGIES = {"standard", "performance", "performance_optimized", "cost", "cost_optimized"}
DEFAULT_MAX_PRICED_CANDIDATES = int(os.getenv("MAPPER_MAX_PRICED_CANDIDATES", "40"))


class MappingError(ValueError):
    """Raised when the mapping request cannot be evaluated."""


def _strategy_name(value: str) -> str:
    key = (value or "standard").strip().lower().replace(" ", "_").replace("-", "_")
    aliases = {
        "standard": "standard",
        "balanced": "standard",
        "performance": "performance_optimized",
        "performance_optimized": "performance_optimized",
        "cost": "cost_optimized",
        "cost_optimized": "cost_optimized",
    }
    if key not in aliases:
        raise MappingError(f"Unsupported optimization strategy: {value}")
    return aliases[key]


def _network_rank(value: str) -> int:
    """Coarse ordering only; AWS network labels are not benchmark scores."""
    text = (value or "").strip().lower()
    if text in {"very high", "200 gigabit", "100 gigabit", "50 gigabit"}:
        return 5
    if text in {"up to 100 gigabit", "up to 50 gigabit", "up to 25 gigabit"}:
        return 4
    if text in {"25 gigabit", "20 gigabit", "15 gigabit", "12 gigabit", "10 gigabit"}:
        return 3
    if text in {"up to 10 gigabit", "up to 5 gigabit", "5 gigabit"}:
        return 2
    if text in {"moderate", "low"}:
        return 1
    match = re.search(r"(\d+(?:\.\d+)?)\s*(?:gbit|gigabit)", text)
    if match:
        bandwidth = float(match.group(1))
        if bandwidth >= 50:
            return 5
        if bandwidth >= 25:
            return 4
        if bandwidth >= 10:
            return 3
        if bandwidth >= 5:
            return 2
        return 1
    return 0


def _fit_metrics(instance: EC2Instance, required_vcpu: float, required_memory: float) -> dict:
    cpu_ratio = instance.vcpu / required_vcpu
    memory_ratio = instance.memory_gb / required_memory
    return {
        "cpu_capacity_ratio": round(cpu_ratio, 3),
        "memory_capacity_ratio": round(memory_ratio, 3),
        "cpu_surplus": round(max(0.0, cpu_ratio - 1.0), 3),
        "memory_surplus": round(max(0.0, memory_ratio - 1.0), 3),
        "capacity_waste_score": round((cpu_ratio - 1.0) + (memory_ratio - 1.0), 4),
    }


def _price_fields(quote) -> dict:
    if quote is None:
        return {"pricing_available": False, "hourly_price": None, "monthly_price": None, "currency": None,
                "pricing_reason": "Pricing was not retrieved."}
    if isinstance(quote, dict):
        data = quote
    else:
        data = quote.to_dict()
    return {
        "pricing_available": bool(data.get("available")),
        "hourly_price": data.get("hourly_price"),
        "monthly_price": data.get("monthly_price"),
        "currency": data.get("currency") if data.get("available") else None,
        "pricing_reason": data.get("reason"),
    }


def _pre_price_order(instance: EC2Instance, req: dict) -> tuple:
    fit = _fit_metrics(instance, req["required_vcpu"], req["required_memory_gb"])
    return (
        fit["capacity_waste_score"],
        not instance.current_generation,
        instance.vcpu + instance.memory_gb,
        instance.instance_type,
    )


def _rank_key(candidate: dict, strategy: str, cheapest_price: Optional[float] = None) -> tuple:
    fit = candidate["fit"]
    price = candidate["price"]
    price_available = price["pricing_available"]
    price_value = price["hourly_price"] if price_available else math.inf
    if strategy == "cost_optimized":
        return (not price_available, price_value, fit["capacity_waste_score"], not candidate["current_generation"], candidate["instance_type"])
    if strategy == "performance_optimized":
        # Uses catalog capacity and advertised network tier, not synthetic benchmark claims.
        return (-candidate["network_rank"],
                -(fit["cpu_capacity_ratio"] + fit["memory_capacity_ratio"]),
                price_value, candidate["instance_type"])
    # Standard: balance On-Demand price and capacity waste. Price is the first
    # discriminator when present; capacity waste prevents oversized matches.
    if price_available and cheapest_price is not None and cheapest_price > 0:
        # Standard ranking uses normalized price plus a smaller resource-waste
        # penalty, so it is not simply another lowest-price strategy.
        balanced_score = (price_value / cheapest_price) + (0.15 * max(0.0, fit["capacity_waste_score"]))
        return (0, balanced_score, price_value, fit["capacity_waste_score"], not candidate["current_generation"], candidate["instance_type"])
    return (1, fit["capacity_waste_score"], not candidate["current_generation"], candidate["instance_type"])


def map_server_record(
    record: ServerRecord,
    catalog: Iterable[EC2Instance],
    *,
    headroom: float = 0.20,
    pricing_lookup: Optional[Callable] = None,
    max_priced_candidates: int = DEFAULT_MAX_PRICED_CANDIDATES,
    max_alternatives: int = MAX_ALTERNATIVES,
) -> MappingResult:
    """Map one source server to an EC2 recommendation.

    The candidate shortlist is bounded before Pricing API calls to control
    latency and cost. The shortlist is based on the closest resource fit; the
    result explicitly reports this search limitation.
    """
    if not isinstance(record, ServerRecord):
        raise MappingError("record must be a ServerRecord")
    if max_priced_candidates < 1:
        raise MappingError("max_priced_candidates must be at least 1")
    if max_alternatives < 0:
        raise MappingError("max_alternatives cannot be negative")

    strategy = _strategy_name(record.optimization_strategy)
    requirements = calculate_requirements(record, headroom=headroom)
    try:
        pricing_os = normalize_operating_system(record.operating_system)
    except ValueError as exc:
        raise MappingError(str(exc)) from exc

    catalog_items = list(catalog or [])
    warnings: list[str] = []
    if not catalog_items:
        warnings.append("The EC2 catalog returned no instance types for the selected region.")

    # No source architecture is present in the current inventory schema. Use
    # x86_64 conservatively to avoid recommending Graviton for an unknown app.
    required_arch = "x86_64"
    if pricing_os == "Windows":
        required_arch = "x86_64"

    eligible: list[EC2Instance] = []
    excluded_arch = 0
    for item in catalog_items:
        if item.vcpu < requirements["required_vcpu"] or item.memory_gb < requirements["required_memory_gb"]:
            continue
        architectures = item.arch or []
        if required_arch not in architectures:
            excluded_arch += 1
            continue
        eligible.append(item)

    if excluded_arch:
        warnings.append(
            f"Excluded {excluded_arch} otherwise size-compatible instance type(s) without confirmed x86_64 support. "
            "The inventory has no source CPU architecture field, so x86_64 is assumed conservatively."
        )
    if not eligible:
        warnings.append("No offered EC2 instance type satisfies both the calculated vCPU and memory requirements and the assumed architecture.")
        return MappingResult(
            server_id=record.server_id,
            optimization_strategy=strategy,
            requirements=requirements,
            warnings=warnings,
            selection_reason=["No compatible candidate met both CPU and memory requirements."],
        )

    eligible.sort(key=lambda item: _pre_price_order(item, requirements))
    shortlist = eligible[:max_priced_candidates]
    if len(eligible) > len(shortlist):
        warnings.append(
            f"Pricing was requested for the {len(shortlist)} closest-fit candidates out of {len(eligible)} eligible types. "
            "A cheaper instance outside this bounded shortlist may exist. Increase MAPPER_MAX_PRICED_CANDIDATES for a broader search."
        )

    lookup = pricing_lookup or get_on_demand_price
    candidates: list[dict] = []
    pricing_errors = 0
    for instance in shortlist:
        try:
            quote = lookup(instance.instance_type, record.region, record.operating_system)
            price = _price_fields(quote)
        except Exception as exc:  # keep a valid capacity match even when pricing is temporarily unavailable
            pricing_errors += 1
            price = _price_fields(None)
            price["pricing_reason"] = f"Pricing lookup failed: {type(exc).__name__}"
        fit = _fit_metrics(instance, requirements["required_vcpu"], requirements["required_memory_gb"])
        candidates.append({
            **instance.to_dict(),
            "fit": fit,
            "price": price,
            "network_rank": _network_rank(instance.network_performance),
        })

    if pricing_errors:
        warnings.append(f"Pricing lookup failed for {pricing_errors} candidate(s); those prices are unavailable.")
    available_prices = sum(1 for item in candidates if item["price"]["pricing_available"])
    if available_prices == 0:
        warnings.append("No candidate has a verified On-Demand price. Recommendations are capacity-based, not cost-optimized.")
        if strategy == "cost_optimized":
            warnings.append("Cost-optimized ranking cannot be guaranteed while all candidate prices are unavailable.")

    priced_values = [item["price"]["hourly_price"] for item in candidates if item["price"]["pricing_available"]]
    cheapest_price = min(priced_values) if priced_values else None
    candidates.sort(key=lambda item: _rank_key(item, strategy, cheapest_price))
    selected = candidates[0]

    def public_candidate(item: dict) -> dict:
        return {
            "instance_type": item["instance_type"],
            "vcpu": item["vcpu"],
            "memory_gb": item["memory_gb"],
            "architecture": item["arch"],
            "network_performance": item["network_performance"],
            "instance_family": item["instance_family"],
            "gpu_count": item["gpu_count"],
            "current_generation": item["current_generation"],
            "bare_metal": item["bare_metal"],
            "fit": item["fit"],
            **item["price"],
        }

    reasons = [
        f"Meets the calculated minimum of {requirements['required_vcpu']} vCPU and {requirements['required_memory_gb']} GiB memory.",
        f"Selected using the {strategy.replace('_', ' ')} strategy.",
    ]
    if strategy == "cost_optimized" and selected["price"]["pricing_available"]:
        reasons.append("Lowest verified On-Demand hourly price among the priced shortlist; capacity waste breaks price ties.")
    elif strategy == "performance_optimized":
        reasons.append("Prioritizes advertised network tier and additional CPU/memory capacity; AWS network labels are indicative, not benchmark measurements.")
    elif selected["price"]["pricing_available"]:
        reasons.append("Balances verified On-Demand hourly price with resource fit; capacity waste breaks price ties.")
    else:
        reasons.append("Pricing is unavailable, so the recommendation is based on resource fit and instance generation only.")

    if not selected["current_generation"]:
        warnings.append("The selected instance type is not marked as current generation by the EC2 catalog.")
    if selected["gpu_count"]:
        warnings.append("The selected instance includes GPU hardware; verify that the workload can use it before choosing this type.")
    if selected["bare_metal"]:
        warnings.append("The selected instance is bare metal; verify operating-system and licensing requirements.")
    if record.cpu_p95_percent is not None and record.memory_p95_percent is not None:
        warnings.append("CPU P95 and memory P95 are calculated independently and are not assumed to occur at the same time.")

    return MappingResult(
        server_id=record.server_id,
        optimization_strategy=strategy,
        requirements=requirements,
        recommendation=public_candidate(selected),
        alternatives=[public_candidate(item) for item in candidates[1:1 + max_alternatives]],
        warnings=warnings,
        selection_reason=reasons,
    )


def map_inventory(
    records: Iterable[ServerRecord],
    catalog: Iterable[EC2Instance],
    *,
    headroom: float = 0.20,
    pricing_lookup: Optional[Callable] = None,
    max_priced_candidates: int = DEFAULT_MAX_PRICED_CANDIDATES,
) -> list[dict]:
    """Map each inventory row; return row-level errors without losing other rows."""
    catalog_items = list(catalog or [])
    results = []
    for record in records:
        try:
            results.append(map_server_record(
                record, catalog_items, headroom=headroom,
                pricing_lookup=pricing_lookup,
                max_priced_candidates=max_priced_candidates,
            ).to_dict())
        except (MappingError, ValueError) as exc:
            results.append({
                "server_id": getattr(record, "server_id", "unknown"),
                "status": "failed",
                "error": str(exc),
            })
    return results
