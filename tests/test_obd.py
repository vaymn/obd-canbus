"""Round-trip tests between the simulator encoder and the OBD decoder."""

import unittest

import can

from can_simulator.__main__ import encode_pid, response_for
from can_simulator.scenarios import SCENARIOS, get_readings
from obd.obd import decode_pid, parse_obd_response
from obd.pids import PID_DEFINITIONS

# Smallest step representable by each PID encoding (SAE J1979 scaling).
RESOLUTION = {
    0x04: 100 / 255,
    0x05: 1,
    0x0C: 0.25,
    0x0D: 1,
    0x0E: 0.5,
    0x0F: 1,
    0x10: 0.01,
    0x11: 100 / 255,
    0x1F: 1,
    0x2F: 100 / 255,
    0x42: 0.001,
    0x46: 1,
    0x5C: 1,
    0x5E: 0.05,
}

SAMPLE_TIMES = (0, 1.5, 7, 30, 95, 400)


class PidCoverageTest(unittest.TestCase):
    def test_every_polled_pid_has_a_resolution(self):
        polled = {definition.pid for definition in PID_DEFINITIONS}
        self.assertEqual(polled, set(RESOLUTION))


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
                        tolerance = RESOLUTION[definition.pid] / 2 + 1e-9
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
