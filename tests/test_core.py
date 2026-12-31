import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
import relay_core as core


class ValidationTests(unittest.TestCase):
    def test_ipv4(self):
        self.assertTrue(core.validate_ipv4("192.168.1.25"))
        self.assertFalse(core.validate_ipv4("192.168.1"))
        self.assertFalse(core.validate_ipv4("192.168.1.999"))
        self.assertFalse(core.validate_ipv4("phone"))

    def test_port(self):
        self.assertTrue(core.validate_port("37123"))
        self.assertFalse(core.validate_port("0"))
        self.assertFalse(core.validate_port("70000"))
        self.assertFalse(core.validate_port("abc"))

    def test_code(self):
        self.assertTrue(core.validate_pairing_code("123456"))
        self.assertFalse(core.validate_pairing_code("12345"))
        self.assertFalse(core.validate_pairing_code("12345a"))


class ParseTests(unittest.TestCase):
    def test_pair(self):
        self.assertTrue(core.pair_succeeded("Successfully paired with 192.168.1.25:37123"))
        self.assertFalse(core.pair_succeeded("error: protocol fault"))

    def test_connect(self):
        self.assertTrue(core.connect_succeeded("connected to 192.168.1.25:42001"))
        self.assertTrue(core.connect_succeeded("already connected to 192.168.1.25:42001"))
        self.assertFalse(core.connect_succeeded("failed to connect"))

    def test_devices(self):
        out = "List of devices attached\n192.168.1.25:42001\tdevice\n"
        self.assertTrue(core.device_is_connected(out, "192.168.1.25:42001"))
        out2 = "List of devices attached\n192.168.1.25:42001\toffline\n"
        self.assertFalse(core.device_is_connected(out2, "192.168.1.25:42001"))


class FakeRun:
    """Stand-in for adb: answers pair/connect/devices from a script."""
    def __init__(self, script):
        self.script = script
        self.calls = []

    def __call__(self, adb, args, timeout):
        self.calls.append(args)
        return self.script[args[0]]


class FlowTests(unittest.TestCase):
    def run_flow(self, script):
        orig = core._run
        fake = FakeRun(script)
        core._run = fake
        try:
            return core.pair_and_connect("adb", "192.168.1.25", "37123",
                                         "123456", "42001"), fake.calls
        finally:
            core._run = orig

    def test_happy_path_verifies_device(self):
        (ok, msg), calls = self.run_flow({
            "pair": (0, "Successfully paired with 192.168.1.25:37123"),
            "connect": (0, "connected to 192.168.1.25:42001"),
            "devices": (0, "List of devices attached\n192.168.1.25:42001\tdevice\n"),
        })
        self.assertTrue(ok)
        self.assertEqual([c[0] for c in calls], ["pair", "connect", "devices"])

    def test_bad_code_stops_before_connect(self):
        (ok, msg), calls = self.run_flow({
            "pair": (1, "error: protocol fault (couldn't read status)"),
        })
        self.assertFalse(ok)
        self.assertIn("Pairing did not work", msg)
        self.assertEqual([c[0] for c in calls], ["pair"])

    def test_pair_timeout_says_why(self):
        (ok, msg), calls = self.run_flow({"pair": (None, "timed out")})
        self.assertFalse(ok)
        self.assertIn("timed out", msg)

    def test_connect_but_not_ready_is_not_success(self):
        (ok, msg), calls = self.run_flow({
            "pair": (0, "Successfully paired"),
            "connect": (0, "connected to 192.168.1.25:42001"),
            "devices": (0, "List of devices attached\n"),
        })
        self.assertFalse(ok)
        self.assertIn("does not show as ready", msg)


if __name__ == "__main__":
    unittest.main()
