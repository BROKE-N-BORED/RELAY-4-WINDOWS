import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
import relay_core as core  # noqa: E402

MDNS_SAMPLE = """List of discovered mdns services
adb-R5CR30ABCDE\t_adb-tls-connect._tcp\t192.168.1.5:37111
adb-R5CR30ABCDE\t_adb-tls-pairing._tcp\t192.168.1.5:40222
studio-xyz\t_androidStudio._tcp\t192.168.1.9:5555
garbage line
adb-BAD\t_adb-tls-connect._tcp\tnot-an-address
"""

DEVICES_SAMPLE = """List of devices attached
192.168.1.5:37111\tdevice
emulator-5554\tdevice
R5CR30ABCDE\toffline
"""


class MdnsParseTests(unittest.TestCase):
    def test_parses_connect_and_pairing(self):
        found = core.parse_mdns_services(MDNS_SAMPLE)
        kinds = {(k, e) for (_n, k, e) in found}
        self.assertIn(("connect", "192.168.1.5:37111"), kinds)
        self.assertIn(("pairing", "192.168.1.5:40222"), kinds)

    def test_ignores_other_services_and_garbage(self):
        found = core.parse_mdns_services(MDNS_SAMPLE)
        self.assertEqual(len(found), 2)

    def test_empty_output(self):
        self.assertEqual(core.parse_mdns_services(""), [])
        self.assertEqual(core.parse_mdns_services("List of services\n"), [])


class ConnectedSerialsTests(unittest.TestCase):
    def test_only_ready_devices(self):
        self.assertEqual(core.connected_serials(DEVICES_SAMPLE),
                         ["192.168.1.5:37111", "emulator-5554"])

    def test_empty(self):
        self.assertEqual(core.connected_serials(""), [])


if __name__ == "__main__":
    unittest.main()
