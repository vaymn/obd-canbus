from obd.obd_reading import ObdReading
from vehicle.vehicle_state import VehicleState

class VehicleService:
    def __init__(self):
        self._vehicle_state = VehicleState()

    def get_vehicle_snapshot(self):
        return self._vehicle_state.snapshot()

    def update_reading(self, reading: ObdReading):
        self._vehicle_state.update(reading.name, reading.value)
