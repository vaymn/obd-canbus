import can
from dataclasses import replace
from typing import Optional, Union
from .obd_reading import ObdReading, SupportedPids
from .pids import PIDS_BY_NUMBER, SUPPORTED_PIDS_REQUESTS

def parse_obd_response(msg: can.Message) -> Optional[Union[ObdReading, SupportedPids]]:
    if not (0x7E8 <= msg.arbitration_id <= 0x7EF):
        return None

    data = msg.data

    if len(data) < 3:
        return None

    length = data[0]
    mode = data[1]

    # Response to Mode 01 = 0x41
    if mode != 0x41:
        return None

    pid = data[2]

    payload_length = max(0, length - 2)
    payload = bytes(data[3:3 + payload_length])

    if pid in SUPPORTED_PIDS_REQUESTS:
        pids = decode_supported_pids(pid, payload)
        if pids is None:
            return None
        return SupportedPids(pid, pids, msg.arbitration_id)

    reading = decode_pid(pid, payload)
    if reading is None:
        return None
    return replace(reading, ecu_id=msg.arbitration_id)


def decode_supported_pids(base: int, data: bytes):
    """Decode the 32-bit bitmask: the MSB is PID base+1, the LSB PID base+32."""
    if len(data) < 4:
        return None
    mask = int.from_bytes(data[:4], "big")
    return frozenset(base + bit + 1 for bit in range(32) if mask & (1 << (31 - bit)))

def decode_pid(pid: int, data: bytes) -> Optional[ObdReading]:
    definition = PIDS_BY_NUMBER.get(pid)
    if definition is None:
        return None
    value = definition.decode(data)
    if value is None:
        return None
    return ObdReading(pid, definition.name, value)
