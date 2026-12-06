"""Stale values, supported-PID discovery and request pacing."""

import unittest
from threading import Event

import can

from can_simulator.__main__ import SUPPORTED_PIDS, encode_pid
from canbus.requestor import CanRequestor, filter_supported, next_due_definition
from obd.obd import decode_supported_pids, parse_obd_response
from obd.obd_reading import SupportedPids
from obd.pids import PID_DEFINITIONS, PID_MAX_AGE
from vehicle.vehicle_service import VehicleService
from vehicle.vehicle_state import VehicleState


class FakeClock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


class StaleValuesTest(unittest.TestCase):
    def test_value_becomes_stale_after_max_age(self):
        clock = FakeClock()
        state = VehicleState(max_age={"rpm": 0.3}, clock=clock)
        state.update("rpm", 2000)

        clock.now += 0.2
        self.assertEqual(state.snapshot().stale, frozenset())

        clock.now += 0.2
        snapshot = state.snapshot()
        self.assertEqual(snapshot.rpm, 2000)  # value kept, only flagged
        self.assertEqual(snapshot.stale, {"rpm"})

        state.update("rpm", 2100)
        self.assertEqual(state.snapshot().stale, frozenset())

    def test_max_age_has_a_floor(self):
        self.assertEqual(PID_MAX_AGE["rpm"], 1.0)           # 3 x 0.1 s -> floor
        self.assertEqual(PID_MAX_AGE["fuel_level"], 6.0)    # 3 x 2 s

    def test_unknown_names_are_ignored(self):
        state = VehicleState()
        state.update("stale", 1)
        state.update("nope", 1)
        self.assertEqual(state.snapshot().stale, frozenset())


class SupportedPidsTest(unittest.TestCase):
    def test_known_bitmask(self):
        # BE 1F A8 13: typical answer to PID 0x00
        pids = decode_supported_pids(0x00, bytes([0xBE, 0x1F, 0xA8, 0x13]))
        self.assertEqual(pids, {0x01, 0x03, 0x04, 0x05, 0x06, 0x07, 0x0C, 0x0D,
                                0x0E, 0x0F, 0x10, 0x11, 0x13, 0x15, 0x1C, 0x1F, 0x20})

    def test_simulator_mask_round_trip(self):
        decoded = set()
        for base in (0x00, 0x20, 0x40):
            decoded |= decode_supported_pids(base, encode_pid(base, {}))
        self.assertEqual(decoded, SUPPORTED_PIDS | {0x20, 0x40})

    def test_simulator_supports_every_polled_pid(self):
        self.assertEqual(SUPPORTED_PIDS, {d.pid for d in PID_DEFINITIONS})

    def test_parse_frame(self):
        message = can.Message(arbitration_id=0x7E9, data=bytes([6, 0x41, 0x00, 0x80, 0, 0, 1, 0]))
        self.assertEqual(parse_obd_response(message), SupportedPids(0x00, frozenset({0x01, 0x20}), 0x7E9))

    def test_reading_keeps_ecu_id(self):
        message = can.Message(arbitration_id=0x7EA, data=bytes([3, 0x41, 0x0D, 50, 0, 0, 0, 0]))
        self.assertEqual(parse_obd_response(message).ecu_id, 0x7EA)


class FakeBus:
    def __init__(self):
        self.sent = []

    def send(self, message):
        self.sent.append(message.data[2])


class RequestorTest(unittest.TestCase):
    def test_filter_supported(self):
        filtered = filter_supported(PID_DEFINITIONS, {0x0C, 0x05, 0x20})
        self.assertEqual([d.name for d in filtered], ["rpm", "coolant_temp"])

    def test_filter_falls_back_to_all_without_answer(self):
        self.assertEqual(filter_supported(PID_DEFINITIONS, frozenset()), PID_DEFINITIONS)

    def test_discover_sends_requests_and_filters(self):
        bus, service = FakeBus(), VehicleService()
        service.update_supported_pids(SupportedPids(0x00, frozenset({0x0D, 0x11})))

        definitions = CanRequestor(bus, service, discovery_timeout=0).discover(Event())

        self.assertEqual(bus.sent, [0x00, 0x20, 0x40])
        self.assertEqual([d.pid for d in definitions], [0x0D, 0x11])

    def test_most_overdue_pid_first_one_at_a_time(self):
        definitions = PID_DEFINITIONS[:3]
        next_request = {0x0C: 5.0, 0x0D: 3.0, 0x11: 20.0}
        self.assertEqual(next_due_definition(definitions, next_request, 10.0).pid, 0x0D)
        self.assertIsNone(next_due_definition(definitions, next_request, 2.0))


if __name__ == "__main__":
    unittest.main()
