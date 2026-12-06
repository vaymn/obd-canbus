from obd.obd_reading import ObdReading, SupportedPids
from obd.pids import PID_MAX_AGE
from vehicle.vehicle_state import VehicleState

class VehicleService:
    def __init__(self, vehicle_state=None):
        self._vehicle_state = vehicle_state or VehicleState(max_age=PID_MAX_AGE)

    def get_vehicle_snapshot(self):
        return self._vehicle_state.snapshot()

    def update_reading(self, reading: ObdReading):
        self._vehicle_state.update(reading.name, reading.value)

    def update_supported_pids(self, supported: SupportedPids):
        self._vehicle_state.add_supported_pids(supported.pids)

    def supported_pids(self):
        return self._vehicle_state.supported_pids()
