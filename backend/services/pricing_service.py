"""AWS EC2 On-Demand pricing lookup through the AWS Pricing API.

The Pricing API is queried in its own endpoint region (normally us-east-1),
while ``region`` identifies the EC2 deployment region being priced.
Only shared-tenancy, used-capacity, On-Demand hourly rates are returned.
Missing or ambiguous prices are represented explicitly; this module never
substitutes estimates or guessed prices.
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass
from typing import Any, Optional

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from utils.constants import HOURS_PER_MONTH, PRICING_API_REGION, REGION_TO_LOCATION

_PRICE_CACHE_TTL_SECONDS = int(os.getenv("EC2_PRICE_CACHE_TTL_SECONDS", "3600"))
_PRICE_CACHE: dict[tuple[str, str, str], tuple[float, "PricingQuote"]] = {}
_PAGE_SIZE = 100


class PricingServiceError(RuntimeError):
    """Raised when the AWS Pricing API cannot be queried."""


@dataclass(frozen=True)
class PricingQuote:
    instance_type: str
    region: str
    operating_system: str
    available: bool
    hourly_price: Optional[float] = None
    monthly_price: Optional[float] = None
    currency: str = "USD"
    unit: str = "Hrs"
    pricing_model: str = "On-Demand"
    reason: Optional[str] = None
    product_sku: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def normalize_operating_system(value: str) -> str:
    """Normalize inventory OS labels to AWS Pricing API product attributes."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Operating system is required for pricing")
    key = " ".join(value.strip().lower().replace("_", " ").split())
    aliases = {
        "linux": "Linux",
        "ubuntu": "Linux",
        "ubuntu server": "Linux",
        "debian": "Linux",
        "centos": "Linux",
        "amazon linux": "Linux",
        "amazon linux 2": "Linux",
        "amazon linux 2023": "Linux",
        "windows": "Windows",
        "windows server": "Windows",
        "windows server 2012": "Windows",
        "windows server 2016": "Windows",
        "windows server 2019": "Windows",
        "windows server 2022": "Windows",
        "windows server 2025": "Windows",
        "rhel": "RHEL",
        "red hat": "RHEL",
        "red hat enterprise linux": "RHEL",
        "suse": "SUSE",
        "sles": "SUSE",
        "suse linux enterprise server": "SUSE",
    }
    if key not in aliases:
        raise ValueError(f"Unsupported operating system for EC2 pricing: {value}")
    return aliases[key]


def _filters(instance_type: str, region: str, operating_system: str) -> list[dict[str, str]]:
    try:
        location = REGION_TO_LOCATION[region]
    except KeyError as exc:
        raise ValueError(
            f"Pricing location mapping is not configured for AWS region '{region}'"
        ) from exc

    return [
        {"Type": "TERM_MATCH", "Field": "instanceType", "Value": instance_type},
        {"Type": "TERM_MATCH", "Field": "location", "Value": location},
        {"Type": "TERM_MATCH", "Field": "operatingSystem", "Value": operating_system},
        {"Type": "TERM_MATCH", "Field": "tenancy", "Value": "Shared"},
        {"Type": "TERM_MATCH", "Field": "capacitystatus", "Value": "Used"},
        {"Type": "TERM_MATCH", "Field": "preInstalledSw", "Value": "NA"},
    ]


def _extract_hourly_terms(product_blob: str | dict[str, Any]) -> list[tuple[float, str]]:
    """Return all USD/Hrs On-Demand rates and their SKU identifiers."""
    product = json.loads(product_blob) if isinstance(product_blob, str) else product_blob
    sku = (product.get("product") or {}).get("sku")
    terms = product.get("terms") or {}
    on_demand = terms.get("OnDemand") or {}
    rates: list[tuple[float, str]] = []

    for term in on_demand.values():
        for dimension in (term.get("priceDimensions") or {}).values():
            if dimension.get("unit") != "Hrs":
                continue
            usd = (dimension.get("pricePerUnit") or {}).get("USD")
            if usd is None:
                continue
            try:
                amount = float(usd)
            except (TypeError, ValueError):
                continue
            if amount < 0:
                continue
            rates.append((amount, str(sku or "")))
    return rates


def _fetch_products(client, filters: list[dict[str, str]]) -> list[str | dict[str, Any]]:
    products: list[str | dict[str, Any]] = []
    token: Optional[str] = None
    while True:
        params: dict[str, Any] = {
            "ServiceCode": "AmazonEC2",
            "FormatVersion": "aws_v1",
            "Filters": filters,
            "MaxResults": _PAGE_SIZE,
        }
        if token:
            params["NextToken"] = token
        response = client.get_products(**params)
        products.extend(response.get("PriceList", []))
        token = response.get("NextToken")
        if not token:
            break
    return products


def get_on_demand_price(
    instance_type: str,
    region: str,
    operating_system: str,
    *,
    pricing_client=None,
    refresh: bool = False,
) -> PricingQuote:
    """Look up one EC2 instance's On-Demand hourly and 730-hour monthly price.

    ``pricing_client`` is injectable for tests. If omitted, the client is
    created in ``PRICING_API_REGION`` (not the target EC2 region).
    """
    if not isinstance(instance_type, str) or not instance_type.strip():
        raise ValueError("A valid EC2 instance type is required")
    if not isinstance(region, str) or not region.strip():
        raise ValueError("A valid target AWS region is required")

    instance_type = instance_type.strip()
    region = region.strip()
    os_name = normalize_operating_system(operating_system)
    cache_key = (instance_type, region, os_name)

    if pricing_client is None and not refresh:
        cached = _PRICE_CACHE.get(cache_key)
        if cached and time.time() - cached[0] < _PRICE_CACHE_TTL_SECONDS:
            return cached[1]

    if region not in REGION_TO_LOCATION:
        return PricingQuote(
            instance_type, region, os_name, False,
            reason=f"No AWS Pricing location mapping is configured for {region}.",
        )

    client = pricing_client or boto3.client(
        "pricing", region_name=PRICING_API_REGION
    )
    try:
        products = _fetch_products(client, _filters(instance_type, region, os_name))
        rates: list[tuple[float, str]] = []
        for product in products:
            rates.extend(_extract_hourly_terms(product))

        # Different SKUs can represent the same offer. Collapse identical
        # rates, but do not silently choose between genuinely different rates.
        unique_rates: dict[float, str] = {}
        for amount, sku in rates:
            unique_rates.setdefault(round(amount, 10), sku)

        if not unique_rates:
            quote = PricingQuote(
                instance_type, region, os_name, False,
                reason="AWS returned no matching On-Demand USD hourly price. The price is unavailable, not zero.",
            )
        elif len(unique_rates) > 1:
            quote = PricingQuote(
                instance_type, region, os_name, False,
                reason="AWS returned multiple different On-Demand hourly rates; the result is ambiguous and was not selected.",
            )
        else:
            hourly, sku = next(iter(unique_rates.items()))
            quote = PricingQuote(
                instance_type=instance_type,
                region=region,
                operating_system=os_name,
                available=True,
                hourly_price=hourly,
                monthly_price=round(hourly * HOURS_PER_MONTH, 6),
                currency="USD",
                product_sku=sku or None,
            )

        if pricing_client is None:
            _PRICE_CACHE[cache_key] = (time.time(), quote)
        return quote
    except (ClientError, BotoCoreError) as exc:
        code = "AWS_ERROR"
        if isinstance(exc, ClientError):
            code = exc.response.get("Error", {}).get("Code", code)
        raise PricingServiceError(
            f"Unable to retrieve EC2 On-Demand pricing ({code}). Check Pricing API access and endpoint-region availability."
        ) from exc


def clear_price_cache() -> None:
    """Clear the in-process price cache (primarily useful for tests)."""
    _PRICE_CACHE.clear()
