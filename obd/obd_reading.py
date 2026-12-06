from dataclasses import dataclass
from typing import FrozenSet, Optional


@dataclass(frozen=True)
class ObdReading:
    pid: int
    name: str
    value: float
    ecu_id: Optional[int] = None


@dataclass(frozen=True)
class SupportedPids:
    """Answer to a "PIDs supported" request (Mode 01 PID 0x00, 0x20, 0x40...)."""
    base: int
    pids: FrozenSet[int]
    ecu_id: Optional[int] = None
