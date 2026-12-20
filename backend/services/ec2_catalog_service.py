"""EC2 instance catalog retrieval and normalization.

The catalog is read from the target-region EC2 API. Instance offerings are
checked separately because an instance family can exist in EC2 metadata but
not be offered in every region.
"""
from __future__ import annotations

import os
import time
from typing import Any, Optional

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from models.server_record import EC2Instance

_CACHE_TTL_SECONDS = int(os.getenv("EC2_CATALOG_CACHE_TTL_SECONDS", "1800"))
_CATALOG_CACHE: dict[str, tuple[float, list[EC2Instance]]] = {}
_PAGE_SIZE = 100


class EC2CatalogError(RuntimeError):
    """Raised when the EC2 catalog cannot be retrieved or interpreted."""


def _as_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "yes", "supported", "1"}


def normalize_instance_type(raw: dict[str, Any]) -> EC2Instance:
    """Convert one DescribeInstanceTypes response item into our model."""
    try:
        vcpu = raw["VCpuInfo"]["DefaultVCpus"]
        memory_mib = raw["MemoryInfo"]["SizeInMiB"]
        instance_type = raw["InstanceType"]
    except (KeyError, TypeError) as exc:
        raise EC2CatalogError(f"EC2 returned an incomplete instance type record: {exc}") from exc

    processor = raw.get("ProcessorInfo") or {}
    network = raw.get("NetworkInfo") or {}
    ebs = raw.get("EbsInfo") or {}
    gpu_info = raw.get("GpuInfo") or {}
    gpu_count = sum(
        int(gpu.get("Count", 0) or 0)
        for gpu in gpu_info.get("Gpus", [])
        if isinstance(gpu, dict)
    )

    return EC2Instance(
        instance_type=instance_type,
        vcpu=int(vcpu),
        memory_gb=round(float(memory_mib) / 1024.0, 3),
        arch=list(processor.get("SupportedArchitectures") or []),
        network_performance=str(network.get("NetworkPerformance") or "Unknown"),
        ebs_optimized=str(ebs.get("EbsOptimizedSupport", "unsupported")).lower() in {"default", "supported", "true"},
        instance_family=instance_type.split(".", 1)[0],
        gpu_count=gpu_count,
        current_generation=_as_bool(raw.get("CurrentGeneration"), default=False),
        bare_metal=_as_bool(raw.get("BareMetal"), default=False),
    )


def _fetch_all_instance_types(ec2_client, page_size: int = _PAGE_SIZE) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    token: Optional[str] = None
    while True:
        params: dict[str, Any] = {"MaxResults": page_size}
        if token:
            params["NextToken"] = token
        response = ec2_client.describe_instance_types(**params)
        items.extend(response.get("InstanceTypes", []))
        token = response.get("NextToken")
        if not token:
            break
    return items


def _fetch_region_offerings(ec2_client, region: str, page_size: int = 1000) -> set[str]:
    offerings: set[str] = set()
    token: Optional[str] = None
    while True:
        params: dict[str, Any] = {
            "LocationType": "region",
            "Filters": [{"Name": "location", "Values": [region]}],
            "MaxResults": page_size,
        }
        if token:
            params["NextToken"] = token
        response = ec2_client.describe_instance_type_offerings(**params)
        offerings.update(
            item["InstanceType"]
            for item in response.get("InstanceTypeOfferings", [])
            if item.get("InstanceType")
        )
        token = response.get("NextToken")
        if not token:
            break
    return offerings


def get_instance_catalog(
    region: str,
    *,
    ec2_client=None,
    refresh: bool = False,
    include_unavailable: bool = False,
) -> list[EC2Instance]:
    """Return normalized instance types offered in ``region``.

    A short in-process cache avoids repeatedly paging the same catalog during
    warm Lambda invocations. Set ``refresh=True`` to bypass it. Pass a client
    explicitly in tests; production creates a regional Boto3 client.
    """
    if not isinstance(region, str) or not region.strip():
        raise ValueError("A valid AWS region is required")
    region = region.strip()

    if ec2_client is None and not refresh and not include_unavailable:
        cached = _CATALOG_CACHE.get(region)
        if cached and time.time() - cached[0] < _CACHE_TTL_SECONDS:
            return list(cached[1])

    client = ec2_client or boto3.client("ec2", region_name=region)
    try:
        raw_items = _fetch_all_instance_types(client)
        if include_unavailable:
            offered_types = None
        else:
            offered_types = _fetch_region_offerings(client, region)

        normalized: list[EC2Instance] = []
        for raw in raw_items:
            instance = normalize_instance_type(raw)
            if offered_types is None or instance.instance_type in offered_types:
                normalized.append(instance)

        normalized.sort(key=lambda item: (item.vcpu, item.memory_gb, item.instance_type))
        if not include_unavailable and ec2_client is None:
            _CATALOG_CACHE[region] = (time.time(), normalized)
        return normalized
    except (ClientError, BotoCoreError) as exc:
        error_code = "AWS_ERROR"
        if isinstance(exc, ClientError):
            error_code = exc.response.get("Error", {}).get("Code", error_code)
        raise EC2CatalogError(
            f"Unable to retrieve the EC2 catalog for {region} ({error_code}). "
            "Check the Lambda region, IAM permissions, and EC2 API availability."
        ) from exc


def clear_catalog_cache() -> None:
    """Clear the in-process catalog cache (primarily useful for tests)."""
    _CATALOG_CACHE.clear()
