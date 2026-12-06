from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class PidDefinition:
    """Mode 01 PID: valeur physique = brut * scale + offset (SAE J1979)."""
    pid: int
    name: str
    interval: float
    size: int
    scale: float
    offset: float
    unit: str

    def decode(self, data: bytes) -> Optional[float]:
        if len(data) < self.size:
            return None
        raw = int.from_bytes(data[:self.size], "big")
        return raw * self.scale + self.offset

    def encode(self, value: float) -> bytes:
        raw = round((value - self.offset) / self.scale)
        raw = max(0, min(raw, (1 << (8 * self.size)) - 1))
        return raw.to_bytes(self.size, "big")


PERCENT = 100 / 255

# Fréquences adaptées à un combiné d'instruments : les valeurs dynamiques
# sont interrogées plus souvent que les températures et les niveaux.
PID_DEFINITIONS = (
    #            pid   nom                  intervalle octets échelle  décalage unité
    PidDefinition(0x0C, "rpm",               0.10, 2, 0.25,    0,   "tr/min"),
    PidDefinition(0x0D, "speed",             0.10, 1, 1,       0,   "km/h"),
    PidDefinition(0x11, "throttle_position", 0.20, 1, PERCENT, 0,   "%"),
    PidDefinition(0x04, "engine_load",       0.50, 1, PERCENT, 0,   "%"),
    PidDefinition(0x10, "maf",               0.50, 2, 0.01,    0,   "g/s"),
    PidDefinition(0x0E, "ignition_timing",   0.50, 1, 0.5,     -64, "°"),
    PidDefinition(0x05, "coolant_temp",      1.00, 1, 1,       -40, "°C"),
    PidDefinition(0x0F, "intake_temp",       1.00, 1, 1,       -40, "°C"),
    PidDefinition(0x42, "control_voltage",   1.00, 2, 0.001,   0,   "V"),
    PidDefinition(0x5C, "oil_temp",          1.00, 1, 1,       -40, "°C"),
    PidDefinition(0x2F, "fuel_level",        2.00, 1, PERCENT, 0,   "%"),
    PidDefinition(0x46, "ambient_temp",      2.00, 1, 1,       -40, "°C"),
    PidDefinition(0x1F, "engine_runtime",    2.00, 2, 1,       0,   "s"),
    PidDefinition(0x5E, "fuel_rate",         1.00, 2, 0.05,    0,   "L/h"),
)

PIDS_BY_NUMBER = {definition.pid: definition for definition in PID_DEFINITIONS}
PIDS_BY_NAME = {definition.name: definition for definition in PID_DEFINITIONS}

# Requêtes « PIDs supportés » : chaque réponse couvre les 32 PIDs suivants.
SUPPORTED_PIDS_REQUESTS = (0x00, 0x20, 0x40)

# Une valeur est considérée périmée si elle n'a pas été rafraîchie depuis
# STALE_FACTOR fois son intervalle d'interrogation (au minimum MIN_STALE_AGE).
STALE_FACTOR = 3
MIN_STALE_AGE = 1.0

PID_MAX_AGE = {
    definition.name: max(MIN_STALE_AGE, STALE_FACTOR * definition.interval)
    for definition in PID_DEFINITIONS
}
