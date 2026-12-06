import can
import time
from threading import Event
from obd.pids import PID_DEFINITIONS, SUPPORTED_PIDS_REQUESTS

# Délai minimal entre deux requêtes : évite de saturer l'ECU ou l'adaptateur
# (certains adaptateurs slcan perdent des trames envoyées en rafale).
MIN_REQUEST_GAP = 0.01
# Temps laissé aux ECU pour répondre aux requêtes « PIDs supportés ».
DISCOVERY_TIMEOUT = 1.0


def next_due_definition(definitions, next_request, now):
    """Return the most overdue PID definition, or None if none is due yet."""
    due = [d for d in definitions if now >= next_request[d.pid]]
    if not due:
        return None
    return min(due, key=lambda d: next_request[d.pid])


def filter_supported(definitions, supported):
    """Keep the PIDs the vehicle supports; keep all if nothing was reported."""
    if not supported:
        return tuple(definitions)
    return tuple(d for d in definitions if d.pid in supported)


class CanRequestor:

    def __init__(self, bus, vehicle_service, discovery_timeout=DISCOVERY_TIMEOUT):
        self._bus = bus
        self._vehicle_service = vehicle_service
        self._discovery_timeout = discovery_timeout

    def request_pid(self, pid):
        data = bytes([
            0x02, # length
            0x01, # mode 01
            pid,
            0, 0, 0, 0, 0
        ])

        message = can.Message(
            arbitration_id=0x7DF,
            data=data,
            is_extended_id=False
        )

        self._bus.send(message)

    def _send(self, pid):
        try:
            self.request_pid(pid)
        except can.CanError as error:
            print(f"CAN error lors de l'envoi du PID 0x{pid:02X}: {error}")

    def discover(self, stop_signal: Event):
        """Ask which PIDs are supported and return the definitions to poll."""
        for base in SUPPORTED_PIDS_REQUESTS:
            self._send(base)
            stop_signal.wait(MIN_REQUEST_GAP)
        stop_signal.wait(self._discovery_timeout)

        supported = self._vehicle_service.supported_pids()
        if not supported:
            print("Aucune réponse aux PIDs supportés : interrogation de tous les PIDs.")
        definitions = filter_supported(PID_DEFINITIONS, supported)

        skipped = [d.name for d in PID_DEFINITIONS if d not in definitions]
        if skipped:
            print(f"PIDs non supportés ignorés : {', '.join(skipped)}")
        return definitions

    def run(self, stop_signal: Event):
        definitions = self.discover(stop_signal)
        if not definitions:
            print("Aucun PID connu n'est supporté par le véhicule.")
            return

        next_request = {definition.pid: 0.0 for definition in definitions}

        while not stop_signal.is_set():
            now = time.monotonic()
            definition = next_due_definition(definitions, next_request, now)

            if definition is not None:
                # Une seule requête à la fois, espacée de MIN_REQUEST_GAP.
                self._send(definition.pid)
                next_request[definition.pid] = now + definition.interval
                stop_signal.wait(MIN_REQUEST_GAP)
                continue

            next_due = min(next_request.values())
            stop_signal.wait(max(MIN_REQUEST_GAP, min(0.10, next_due - now)))
