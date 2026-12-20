import math
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from models.server_record import ServerRecord
from utils.constants import DEFAULT_HEADROOM

def calculate_requirements(record: ServerRecord, headroom: float = DEFAULT_HEADROOM) -> dict:
    """
    Calculate resource requirements from a ServerRecord.
    
    If P95 values present (percentage 0-100):
      required_vcpu = allocated_vcpu * (cpu_p95_percent/100) * (1 + headroom)
      required_memory_gb = allocated_memory_gb * (memory_p95_percent/100) * (1 + headroom)
    
    If P95 missing:
      required_vcpu = allocated_vcpu * (1 + headroom)
      required_memory_gb = allocated_memory_gb * (1 + headroom)
    
    CPU and memory P95 are treated independently.
    """
    if not isinstance(headroom, (int, float)) or not math.isfinite(headroom) or not 0 <= headroom <= 1:
        raise ValueError("headroom must be a finite fraction between 0 and 1 (0% to 100%)")

    p95_used = False

    if record.cpu_p95_percent is not None:
        required_vcpu = record.allocated_vcpu * (record.cpu_p95_percent / 100.0) * (1 + headroom)
        p95_used = True
    else:
        required_vcpu = record.allocated_vcpu * (1 + headroom)
    
    if record.memory_p95_percent is not None:
        required_memory_gb = record.allocated_memory_gb * (record.memory_p95_percent / 100.0) * (1 + headroom)
        p95_used = True
    else:
        required_memory_gb = record.allocated_memory_gb * (1 + headroom)
    
    # Ensure minimum sensible values
    required_vcpu = max(0.5, round(required_vcpu, 2))
    required_memory_gb = max(0.5, round(required_memory_gb, 2))
    
    # Minimum vCPUs needed for EC2 (round up to nearest whole CPU)
    min_vcpu_whole = math.ceil(required_vcpu)
    
    return {
        "required_vcpu": required_vcpu,
        "required_memory_gb": required_memory_gb,
        "min_vcpu_integer": min_vcpu_whole,
        "headroom_applied": headroom,
        "p95_used": p95_used,
        "allocated_vcpu": record.allocated_vcpu,
        "allocated_memory_gb": record.allocated_memory_gb,
        "cpu_p95_percent": record.cpu_p95_percent,
        "memory_p95_percent": record.memory_p95_percent,
    }
