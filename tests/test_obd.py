"""Round-trip tests between the simulator encoder and the OBD decoder."""

import unittest

import can

from can_simulator.__main__ import encode_pid, response_for
from can_simulator.scenarios import SCENARIOS, get_readings
from obd.obd import decode_pid, parse_obd_response
from obd.pids import PID_DEFINITIONS, PIDS_BY_NUMBER
from vehicle.vehicle_state import READING_NAMES

SAMPLE_TIMES = (0, 1.5, 7, 30, 95, 400)

# Reference frames written by hand from SAE J1979, independent of obd/pids.py.
KNOWN_VALUES = {
    0x04: (bytes([0xFF]), 100.0),
    0x05: (bytes([0x7B]), 83.0),
    0x0C: (bytes([0x1A, 0xF8]), 1726.0),
    0x0D: (bytes([0x32]), 50.0),
    0x0E: (bytes([0x80]), 0.0),
    0x0F: (bytes([0x28]), 0.0),
    0x10: (bytes([0x01, 0x2C]), 3.0),
    0x11: (bytes([0x80]), 128 * 100 / 255),
    0x1F: (bytes([0x0E, 0x10]), 3600.0),
    0x2F: (bytes([0x00]), 0.0),
    0x42: (bytes([0x37, 0x6E]), 14.19),
    0x46: (bytes([0x3C]), 20.0),
    0x5C: (bytes([0x82]), 90.0),
    0x5E: (bytes([0x00, 0xC8]), 10.0),
}


class PidTableTest(unittest.TestCase):
    def test_every_polled_pid_has_a_reference_value(self):
        self.assertEqual({d.pid for d in PID_DEFINITIONS}, set(KNOWN_VALUES))

    def test_decode_reference_values(self):
        for pid, (payload, expected) in KNOWN_VALUES.items():
            with self.subTest(pid=hex(pid)):
                self.assertAlmostEqual(decode_pid(pid, payload).value, expected, places=6)

    def test_encode_reference_values(self):
        for pid, (payload, expected) in KNOWN_VALUES.items():
            with self.subTest(pid=hex(pid)):
                self.assertEqual(PIDS_BY_NUMBER[pid].encode(expected), payload)

    def test_encode_clamps_out_of_range_values(self):
        self.assertEqual(PIDS_BY_NUMBER[0x05].encode(-100), bytes([0x00]))
        self.assertEqual(PIDS_BY_NUMBER[0x1F].encode(10**6), bytes([0xFF, 0xFF]))

    def test_vehicle_snapshot_has_a_field_per_pid(self):
        self.assertEqual(READING_NAMES, {d.name for d in PID_DEFINITIONS})


class RoundTripTest(unittest.TestCase):
    def test_encode_then_decode_returns_scenario_value(self):
        for scenario in SCENARIOS:
            for elapsed in SAMPLE_TIMES:
                readings = get_readings(scenario, elapsed)
                for definition in PID_DEFINITIONS:
                    with self.subTest(scenario=scenario, t=elapsed, pid=hex(definition.pid)):
                        payload = encode_pid(definition.pid, readings)
                        self.assertIsNotNone(payload)

                        reading = decode_pid(definition.pid, payload)
                        self.assertIsNotNone(reading)
                        self.assertEqual(reading.name, definition.name)

                        expected = readings[definition.name]
                        tolerance = definition.scale / 2 + 1e-9
                        self.assertLessEqual(abs(reading.value - expected), tolerance)

    def test_full_frame_round_trip(self):
        request = can.Message(arbitration_id=0x7DF, data=bytes([2, 1, 0x0C, 0, 0, 0, 0, 0]))
        readings = get_readings("highway", 10)
        response = response_for(request, 0x0C, encode_pid(0x0C, readings))

        self.assertEqual(response.arbitration_id, 0x7E8)
        reading = parse_obd_response(response)
        self.assertEqual(reading.name, "rpm")
        self.assertAlmostEqual(reading.value, readings["rpm"], delta=0.125)


class ParseObdResponseTest(unittest.TestCase):
    def test_known_frames(self):
        # 0x1AF8 / 4 = 1726 rpm
        rpm = parse_obd_response(can.Message(arbitration_id=0x7E8, data=bytes([4, 0x41, 0x0C, 0x1A, 0xF8, 0, 0, 0])))
        self.assertEqual((rpm.name, rpm.value), ("rpm", 1726))
        # 0x7B - 40 = 83 °C
        coolant = parse_obd_response(can.Message(arbitration_id=0x7E9, data=bytes([3, 0x41, 0x05, 0x7B, 0, 0, 0, 0])))
        self.assertEqual((coolant.name, coolant.value), ("coolant_temp", 83))

    def test_ignores_non_obd_frames(self):
        cases = {
            "request id": can.Message(arbitration_id=0x7DF, data=bytes([2, 0x01, 0x0C, 0, 0, 0, 0, 0])),
            "other mode": can.Message(arbitration_id=0x7E8, data=bytes([3, 0x43, 0x01, 0, 0, 0, 0, 0])),
            "too short": can.Message(arbitration_id=0x7E8, data=bytes([2, 0x41])),
            "truncated payload": can.Message(arbitration_id=0x7E8, data=bytes([3, 0x41, 0x0C, 0x1A])),
            "unknown pid": can.Message(arbitration_id=0x7E8, data=bytes([3, 0x41, 0x99, 0x10, 0, 0, 0, 0])),
        }
        for label, message in cases.items():
            with self.subTest(label):
                self.assertIsNone(parse_obd_response(message))


if __name__ == "__main__":
    unittest.main()
