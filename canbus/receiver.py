import can
from obd import obd
from obd.obd_reading import SupportedPids
from threading import Event
from vehicle.vehicle_service import VehicleService

class CanReceiver:

    def __init__(self, bus, vehicle_service: VehicleService):
        self._bus = bus
        self._vehicle_service = vehicle_service

    def run(self, stop_signal: Event):
        while not stop_signal.is_set():
            try: 
                msg = self._bus.recv(timeout=1.0)

                if msg is None:
                    continue

                response = obd.parse_obd_response(msg)

                if isinstance(response, SupportedPids):
                    self._vehicle_service.update_supported_pids(response)
                elif response is not None:
                    self._vehicle_service.update_reading(response)

            except can.CanError as e:
                print(f"CAN error: {e}")
