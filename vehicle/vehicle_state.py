import time
from dataclasses import dataclass, field, fields
from threading import Lock
from typing import FrozenSet, Optional

@dataclass
class VehicleSnapshot:
    rpm: Optional[float] = None
    speed: Optional[float] = None
    coolant_temp: Optional[float] = None
    throttle_position: Optional[float] = None
    engine_load: Optional[float] = None
    intake_temp: Optional[float] = None
    fuel_level: Optional[float] = None
    control_voltage: Optional[float] = None
    ambient_temp: Optional[float] = None
    oil_temp: Optional[float] = None
    maf: Optional[float] = None
    ignition_timing: Optional[float] = None
    engine_runtime: Optional[float] = None
    fuel_rate: Optional[float] = None
    # Names of the values above that have not been refreshed recently.
    stale: FrozenSet[str] = field(default_factory=frozenset)

READING_NAMES = frozenset(f.name for f in fields(VehicleSnapshot)) - {"stale"}
DEFAULT_MAX_AGE = 3.0

class VehicleState:
    def __init__(self, max_age=None, clock=time.monotonic):
        self._lock = Lock()
        self._clock = clock
        self._max_age = dict(max_age or {})
        self._values = {}  # name -> (value, last update time)
        self._supported_pids = set()

    def update(self, name, value):
        if name not in READING_NAMES:
            return
        with self._lock:
            self._values[name] = (value, self._clock())

    def add_supported_pids(self, pids):
        with self._lock:
            self._supported_pids.update(pids)

    def supported_pids(self):
        with self._lock:
            return frozenset(self._supported_pids)

    def snapshot(self):
        with self._lock:
            now = self._clock()
            values = {name: value for name, (value, _) in self._values.items()}
            stale = frozenset(
                name for name, (_, updated) in self._values.items()
                if now - updated > self._max_age.get(name, DEFAULT_MAX_AGE)
            )
        return VehicleSnapshot(**values, stale=stale)
