from dataclasses import dataclass, field
from typing import Optional
import uuid
from datetime import datetime

@dataclass
class ServerRecord:
    server_id: str
    allocated_vcpu: float
    allocated_memory_gb: float
    operating_system: str
    server_name: str = ""
    source_provider: str = ""
    source_instance_type: str = ""
    cpu_p95_percent: Optional[float] = None
    memory_p95_percent: Optional[float] = None
    measurement_period_days: Optional[int] = None
    region: str = "ap-south-1"
    optimization_strategy: str = "standard"
    
    def to_dict(self):
        return {
            "server_id": self.server_id,
            "server_name": self.server_name,
            "source_provider": self.source_provider,
            "source_instance_type": self.source_instance_type,
            "allocated_vcpu": self.allocated_vcpu,
            "allocated_memory_gb": self.allocated_memory_gb,
            "operating_system": self.operating_system,
            "cpu_p95_percent": self.cpu_p95_percent,
            "memory_p95_percent": self.memory_p95_percent,
            "measurement_period_days": self.measurement_period_days,
            "region": self.region,
            "optimization_strategy": self.optimization_strategy,
        }

@dataclass
class EC2Instance:
    instance_type: str
    vcpu: int
    memory_gb: float
    arch: list = field(default_factory=list)
    network_performance: str = ""
    ebs_optimized: bool = True
    instance_family: str = ""
    gpu_count: int = 0
    on_demand_price_usd: Optional[float] = None
    current_generation: bool = True
    bare_metal: bool = False
    
    def to_dict(self):
        return {
            "instance_type": self.instance_type,
            "vcpu": self.vcpu,
            "memory_gb": self.memory_gb,
            "arch": self.arch,
            "network_performance": self.network_performance,
            "ebs_optimized": self.ebs_optimized,
            "instance_family": self.instance_family,
            "gpu_count": self.gpu_count,
            "on_demand_price_usd": self.on_demand_price_usd,
            "current_generation": self.current_generation,
            "bare_metal": self.bare_metal,
        }

@dataclass
class MappingResult:
    server_id: str
    optimization_strategy: str
    requirements: dict
    recommendation: dict = field(default_factory=dict)
    alternatives: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    selection_reason: list = field(default_factory=list)
    
    def to_dict(self):
        return {
            "server_id": self.server_id,
            "optimization_strategy": self.optimization_strategy,
            "requirements": self.requirements,
            "recommendation": self.recommendation,
            "alternatives": self.alternatives,
            "warnings": self.warnings,
            "selection_reason": self.selection_reason,
        }
