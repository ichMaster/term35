"""The Bluetooth page logic against a fake BlueZ on a private bus. Needs python3-gi,
python3-dbus and dbus-daemon, so it runs on the device and is skipped elsewhere."""

import os
import shutil
import subprocess
import sys
import time
import unittest
from pathlib import Path

try:
    import dbus  # noqa: F401
    from gi.repository import GLib
    MISSING = not shutil.which("dbus-daemon")
except ImportError:
    MISSING = True


@unittest.skipIf(MISSING, "needs python3-gi, python3-dbus and dbus-daemon")
class BluetoothTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.daemon = subprocess.Popen(["dbus-daemon", "--session", "--nofork", "--print-address"],
                                      stdout=subprocess.PIPE, text=True)
        address = cls.daemon.stdout.readline().strip()
        os.environ["DBUS_SYSTEM_BUS_ADDRESS"] = address
        cls.fake = subprocess.Popen([sys.executable, str(Path(__file__).with_name("fake_bluez.py")), address],
                                    stdout=subprocess.PIPE, text=True)
        assert cls.fake.stdout.readline() == "ready\n"
        from bluetooth_page.bluez import Bluetooth
        cls.messages = []
        cls.page = Bluetooth(lambda: None, cls.messages.append)
        cls.page.start(cls.page.search)

    @classmethod
    def tearDownClass(cls):
        for process in (cls.fake, cls.daemon):
            process.terminate()
            process.wait()
            process.stdout.close()

    def wait(self, condition, what):
        end = time.time() + 5
        while not condition():
            if time.time() > end:
                self.fail(f"{what}; messages: {self.messages}")
            GLib.MainContext.default().iteration(False)
            time.sleep(0.005)

    def named(self, name):
        return next((d for d in self.page.devices() if d.name == name), None)

    def press(self, name):
        self.page.activate(self.named(name).path)
        self.wait(lambda: self.page.busy is None, f"{name} did not finish")

    def setUp(self):
        self.messages.clear()
        self.page.search()
        self.wait(lambda: self.page.searching() and self.named("Refuses"), "search did not start")

    def test_adapter_is_switched_on_and_nameless_devices_are_hidden(self):
        self.assertTrue(self.page.powered())
        self.assertEqual({d.name for d in self.page.devices()}, {"AirPods", "Keys", "Refuses"})

    def test_pair_disconnect_connect_forget(self):
        self.press("AirPods")
        self.wait(lambda: self.named("AirPods").connected, "not connected")
        self.assertTrue(self.named("AirPods").paired)
        self.assertEqual(self.page.devices()[0].name, "AirPods")
        self.assertFalse(self.page.searching())
        self.press("AirPods")
        self.wait(lambda: not self.named("AirPods").connected, "still connected")
        self.press("AirPods")
        self.wait(lambda: self.named("AirPods").connected, "not connected again")
        self.page.forget(self.named("AirPods").path)
        self.wait(lambda: self.named("AirPods") is None, "still listed")
        self.assertIn("AirPods: forgotten", self.messages)

    def test_keyboard_code_is_shown(self):
        self.press("Keys")
        self.assertIn("Type 001234 on the device, then Enter", self.messages)

    def test_refusal_is_explained(self):
        self.press("Refuses")
        self.assertEqual(self.messages[-1], "Refuses refused pairing. Put it in pairing mode and try again.")
        self.assertFalse(self.named("Refuses").paired)


if __name__ == "__main__":
    unittest.main()
