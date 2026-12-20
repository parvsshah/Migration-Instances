HOURS_PER_MONTH = 730
DEFAULT_HEADROOM = 0.20
DEFAULT_REGION = "ap-south-1"
PRICING_API_REGION = "us-east-1"
MAX_ALTERNATIVES = 3

SUPPORTED_OPERATING_SYSTEMS = ["Linux", "Windows", "RHEL", "SUSE", "Ubuntu Pro"]

OS_TO_PRICING_MAP = {
    "Linux": "Linux",
    "linux": "Linux",
    "Ubuntu": "Linux",
    "ubuntu": "Linux",
    "debian": "Linux",
    "Debian": "Linux",
    "centos": "Linux",
    "CentOS": "Linux",
    "Windows": "Windows",
    "windows": "Windows",
    "Windows Server": "Windows",
    "RHEL": "RHEL",
    "rhel": "RHEL",
    "Red Hat": "RHEL",
    "SUSE": "SUSE",
    "suse": "SUSE",
    "Ubuntu Pro": "Ubuntu Pro",
}

REGION_TO_LOCATION = {
    "us-east-1": "US East (N. Virginia)",
    "us-east-2": "US East (Ohio)",
    "us-west-1": "US West (N. California)",
    "us-west-2": "US West (Oregon)",
    "ap-south-1": "Asia Pacific (Mumbai)",
    "ap-northeast-1": "Asia Pacific (Tokyo)",
    "ap-northeast-2": "Asia Pacific (Seoul)",
    "ap-northeast-3": "Asia Pacific (Osaka)",
    "ap-southeast-1": "Asia Pacific (Singapore)",
    "ap-southeast-2": "Asia Pacific (Sydney)",
    "eu-west-1": "Europe (Ireland)",
    "eu-west-2": "Europe (London)",
    "eu-west-3": "Europe (Paris)",
    "eu-central-1": "Europe (Frankfurt)",
    "eu-north-1": "Europe (Stockholm)",
    "ca-central-1": "Canada (Central)",
    "sa-east-1": "South America (Sao Paulo)",
    "me-south-1": "Middle East (Bahrain)",
    "af-south-1": "Africa (Cape Town)",
}

COLUMN_ALIASES = {
    "server_id": ["server_id", "id", "serverId", "server-id", "vm_id", "vmId", "instance_id", "instanceId"],
    "server_name": ["server_name", "name", "serverName", "hostname", "vm_name", "vmName", "host"],
    "source_provider": ["source_provider", "provider", "cloud", "sourceProvider", "cloud_provider", "cloudProvider"],
    "source_instance_type": ["source_instance_type", "instance_type", "vm_size", "vmSize", "instanceType", "source_type", "sourceType", "vm_type"],
    "allocated_vcpu": ["allocated_vcpu", "vcpu", "vCPU", "cpu", "cores", "num_cpu", "numCPU", "cpu_count", "cpuCount", "num_cores", "numCores"],
    "allocated_memory_gb": ["allocated_memory_gb", "memory_gb", "memory", "ram_gb", "ramGB", "ram", "memoryGB", "memory_gib", "memoryGiB", "ram_gib"],
    "operating_system": ["operating_system", "os", "OS", "operatingSystem", "platform", "os_type", "osType"],
    "cpu_p95_percent": ["cpu_p95_percent", "cpu_p95", "cpuP95", "cpu_utilization_p95", "p95_cpu", "p95cpu", "cpu_p95_utilization"],
    "memory_p95_percent": ["memory_p95_percent", "mem_p95", "memP95", "memory_utilization_p95", "p95_mem", "p95_memory", "p95memory", "mem_p95_percent"],
    "measurement_period_days": ["measurement_period_days", "period_days", "measurement_period", "observation_days", "monitoring_days"],
}
