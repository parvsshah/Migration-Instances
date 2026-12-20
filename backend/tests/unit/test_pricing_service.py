import json

import pytest
from botocore.exceptions import ClientError

from services.pricing_service import (
    PricingServiceError,
    _extract_hourly_terms,
    clear_price_cache,
    get_on_demand_price,
    normalize_operating_system,
)


def product(price="0.0960000000", sku="SKU-1", unit="Hrs"):
    return {
        "product": {"sku": sku},
        "terms": {
            "OnDemand": {
                "term-1": {
                    "priceDimensions": {
                        "dimension-1": {
                            "unit": unit,
                            "pricePerUnit": {"USD": price},
                        }
                    }
                }
            }
        },
    }


class FakePricing:
    def __init__(self, pages):
        self.pages = list(pages)
        self.calls = []

    def get_products(self, **kwargs):
        self.calls.append(kwargs)
        return self.pages.pop(0)


def setup_function():
    clear_price_cache()


def test_normalizes_common_operating_system_aliases():
    assert normalize_operating_system("Ubuntu  ") == "Linux"
    assert normalize_operating_system("Windows Server 2022") == "Windows"
    assert normalize_operating_system("Red Hat Enterprise Linux") == "RHEL"
    assert normalize_operating_system("SLES") == "SUSE"


def test_rejects_unknown_operating_system():
    with pytest.raises(ValueError, match="Unsupported operating system"):
        normalize_operating_system("FreeBSD")


def test_extracts_only_hourly_usd_dimensions():
    assert _extract_hourly_terms(product("0.12")) == [(0.12, "SKU-1")]
    assert _extract_hourly_terms(product("4.00", unit="GB-Mo")) == []


def test_fetches_price_and_calculates_730_hour_month():
    client = FakePricing([{"PriceList": [json.dumps(product("0.096"))]}])
    quote = get_on_demand_price("m7i.large", "ap-south-1", "Ubuntu", pricing_client=client)

    assert quote.available is True
    assert quote.hourly_price == 0.096
    assert quote.monthly_price == pytest.approx(70.08)
    assert quote.currency == "USD"
    assert quote.pricing_model == "On-Demand"
    filters = {item["Field"]: item["Value"] for item in client.calls[0]["Filters"]}
    assert filters["instanceType"] == "m7i.large"
    assert filters["location"] == "Asia Pacific (Mumbai)"
    assert filters["operatingSystem"] == "Linux"
    assert filters["tenancy"] == "Shared"
    assert filters["capacitystatus"] == "Used"
    assert filters["preInstalledSw"] == "NA"


def test_paginates_pricing_products():
    client = FakePricing([
        {"PriceList": [], "NextToken": "page-2"},
        {"PriceList": [json.dumps(product("0.25"))]},
    ])
    quote = get_on_demand_price("c7i.large", "us-east-1", "Linux", pricing_client=client)
    assert quote.hourly_price == 0.25
    assert len(client.calls) == 2
    assert client.calls[1]["NextToken"] == "page-2"


def test_missing_price_is_explicitly_unavailable_not_zero():
    quote = get_on_demand_price("unknown.large", "ap-south-1", "Linux", pricing_client=FakePricing([{"PriceList": []}]))
    assert quote.available is False
    assert quote.hourly_price is None
    assert quote.monthly_price is None
    assert "unavailable" in quote.reason.lower()


def test_different_rates_are_marked_ambiguous():
    client = FakePricing([{"PriceList": [json.dumps(product("0.10", "A")), json.dumps(product("0.20", "B"))]}])
    quote = get_on_demand_price("m7i.large", "ap-south-1", "Linux", pricing_client=client)
    assert quote.available is False
    assert "ambiguous" in quote.reason.lower()


def test_unknown_region_returns_explicit_unavailable_quote():
    quote = get_on_demand_price("m7i.large", "moon-1", "Linux", pricing_client=FakePricing([]))
    assert quote.available is False
    assert "mapping" in quote.reason.lower()


def test_invalid_instance_type_and_region_rejected():
    with pytest.raises(ValueError, match="instance type"):
        get_on_demand_price(" ", "us-east-1", "Linux", pricing_client=FakePricing([]))
    with pytest.raises(ValueError, match="region"):
        get_on_demand_price("m7i.large", " ", "Linux", pricing_client=FakePricing([]))


def test_aws_client_errors_are_wrapped():
    class BrokenPricing:
        def get_products(self, **kwargs):
            raise ClientError({"Error": {"Code": "AccessDeniedException", "Message": "denied"}}, "GetProducts")

    with pytest.raises(PricingServiceError, match="AccessDeniedException"):
        get_on_demand_price("m7i.large", "us-east-1", "Linux", pricing_client=BrokenPricing())


def test_quote_serializes_to_frontend_friendly_dictionary():
    quote = get_on_demand_price("m7i.large", "us-east-1", "Linux", pricing_client=FakePricing([{"PriceList": [json.dumps(product())]}]))
    payload = quote.to_dict()
    assert payload["available"] is True
    assert payload["hourly_price"] == 0.096
    assert payload["monthly_price"] == pytest.approx(70.08)
