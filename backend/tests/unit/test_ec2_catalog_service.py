import pytest

from services.ec2_catalog_service import (
    EC2CatalogError,
    clear_catalog_cache,
    get_instance_catalog,
    normalize_instance_type,
)


class FakeEC2:
    def __init__(self):
        self.describe_calls = []
        self.offering_calls = []

    def describe_instance_types(self, **kwargs):
        self.describe_calls.append(kwargs)
        if "NextToken" not in kwargs:
            return {
                "InstanceTypes": [
                    {
                        "InstanceType": "m7i.large",
                        "VCpuInfo": {"DefaultVCpus": 2},
                        "MemoryInfo": {"SizeInMiB": 8192},
                        "ProcessorInfo": {"SupportedArchitectures": ["x86_64"]},
                        "NetworkInfo": {"NetworkPerformance": "Up to 12.5 Gigabit"},
                        "EbsInfo": {"EbsOptimizedSupport": "default"},
                        "CurrentGeneration": True,
                        "BareMetal": False,
                    }
                ],
                "NextToken": "page-2",
            }
        return {
            "InstanceTypes": [
                {
                    "InstanceType": "r7g.large",
                    "VCpuInfo": {"DefaultVCpus": 2},
                    "MemoryInfo": {"SizeInMiB": 16384},
                    "ProcessorInfo": {"SupportedArchitectures": ["arm64"]},
                    "GpuInfo": {"Gpus": [{"Count": 1}]},
                    "CurrentGeneration": True,
                    "BareMetal": False,
                }
            ]
        }

    def describe_instance_type_offerings(self, **kwargs):
        self.offering_calls.append(kwargs)
        if "NextToken" not in kwargs:
            return {
                "InstanceTypeOfferings": [{"InstanceType": "m7i.large"}],
                "NextToken": "offerings-2",
            }
        return {"InstanceTypeOfferings": [{"InstanceType": "r7g.large"}]}


def test_normalizes_instance_metadata_and_mib_to_gib():
    instance = normalize_instance_type({
        "InstanceType": "m7i.large",
        "VCpuInfo": {"DefaultVCpus": 2},
        "MemoryInfo": {"SizeInMiB": 8192},
        "ProcessorInfo": {"SupportedArchitectures": ["x86_64"]},
        "NetworkInfo": {"NetworkPerformance": "Up to 12.5 Gigabit"},
        "EbsInfo": {"EbsOptimizedSupport": "default"},
        "CurrentGeneration": True,
        "BareMetal": False,
    })
    assert instance.instance_type == "m7i.large"
    assert instance.vcpu == 2
    assert instance.memory_gb == 8
    assert instance.arch == ["x86_64"]
    assert instance.instance_family == "m7i"
    assert instance.current_generation is True


def test_catalog_paginates_instance_types_and_region_offerings():
    client = FakeEC2()
    catalog = get_instance_catalog("ap-south-1", ec2_client=client)
    assert [item.instance_type for item in catalog] == ["m7i.large", "r7g.large"]
    assert len(client.describe_calls) == 2
    assert len(client.offering_calls) == 2
    assert client.offering_calls[0]["Filters"] == [
        {"Name": "location", "Values": ["ap-south-1"]}
    ]
    assert catalog[1].memory_gb == 16
    assert catalog[1].gpu_count == 1


def test_catalog_excludes_types_not_offered_in_target_region():
    class OneOffering(FakeEC2):
        def describe_instance_type_offerings(self, **kwargs):
            return {"InstanceTypeOfferings": [{"InstanceType": "m7i.large"}]}

    catalog = get_instance_catalog("ap-south-1", ec2_client=OneOffering())
    assert [item.instance_type for item in catalog] == ["m7i.large"]


def test_include_unavailable_skips_offering_filter():
    client = FakeEC2()
    catalog = get_instance_catalog(
        "ap-south-1", ec2_client=client, include_unavailable=True
    )
    assert len(catalog) == 2
    assert client.offering_calls == []


def test_invalid_region_is_rejected_before_api_call():
    with pytest.raises(ValueError, match="region"):
        get_instance_catalog(" ", ec2_client=FakeEC2())


def test_incomplete_ec2_response_is_reported():
    with pytest.raises(EC2CatalogError, match="incomplete"):
        normalize_instance_type({"InstanceType": "m7i.large"})
