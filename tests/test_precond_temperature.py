"""Exercise preconditioning temperature delivery through app view changes."""

import importlib
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


class FakeCAN:
    NORMAL = 0
    FILTER_RAW_SINGLE = 1
    FILTER_RAW_DUAL = 2

    def __init__(self, *args, **kwargs):
        self.frames = []
        self.sent = []
        self.filters = []
        self.rx_queue = kwargs.get("rx_queue", 1)
        self.missed = 0

    def enqueue(self, frame_id, data, extended=False, rtr=False):
        if len(self.frames) >= self.rx_queue:
            self.missed += 1
        else:
            self.frames.append((frame_id, extended, rtr, bytes(data)))

    def set_filters(self, *args):
        self.filters.append(args)

    def any(self):
        return bool(self.frames)

    def recv(self):
        return self.frames.pop(0)

    def send(self, payload, frame_id):
        self.sent.append((frame_id, payload))


class TemperatureViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        lv = types.ModuleType("lvgl")
        lv.color_make = lambda r, g, b: (r, g, b)
        lv.obj = types.SimpleNamespace(FLAG=types.SimpleNamespace(HIDDEN=1))
        lv.font_montserrat_14 = object()
        hw = types.ModuleType("hw")
        hw.Pin = mock.Mock(IN=0, PULL_UP=0)
        hw.init_display = lambda: (None, None)
        cls.module_patch = mock.patch.dict(sys.modules, {"lvgl": lv, "CAN": FakeCAN, "hw": hw})
        cls.module_patch.start()
        cls.app_module = importlib.import_module("app")
        cls.precond_module = importlib.import_module("precond")
        cls.monitor_module = importlib.import_module("can_monitor")
        cls.base_module = importlib.import_module("module_base")

    @classmethod
    def tearDownClass(cls):
        cls.module_patch.stop()
        for name in ("app", "precond", "precond_view", "can_monitor", "can_bus",
                     "module_base", "ui_subjects", "seat_and_steering_wheel_warmer"):
            sys.modules.pop(name, None)

    def setUp(self):
        base = self.base_module.ViewModule

        class EmptyView(base):
            title = "Empty"

            def __init__(self, can_bus, *args):
                super().__init__(can_bus)

            def build_view(self, parent):
                pass

        def shell(app):
            app._content = None

        def footer(app):
            app._view_title = mock.Mock()

        patchers = [
            mock.patch.object(self.app_module, "SeatAndSteeringWheelWarmerModule", EmptyView),
            mock.patch.object(self.app_module, "PrecondSceneModule", self.precond_module.PrecondModule),
            mock.patch.object(self.app_module, "NavDebugModule", EmptyView),
            mock.patch.object(self.app_module, "WiFiSettingsModule", EmptyView),
            mock.patch.object(self.app_module, "WiFiManager", return_value=mock.Mock()),
            mock.patch.object(self.app_module.IroniqApp, "_init_ui_shell", shell),
            mock.patch.object(self.app_module.IroniqApp, "_init_footer", footer),
            mock.patch.object(self.precond_module.PrecondModule, "build_view", lambda self, parent: None),
            mock.patch.object(self.monitor_module.CanMonitorModule, "build_view", lambda self, parent: None),
        ]
        for patcher in patchers:
            patcher.start()
            self.addCleanup(patcher.stop)
        self.app = self.app_module.IroniqApp()
        self.precond = self.app._modules[1]
        self.monitor = self.app._modules[2]

    def receive(self, frame_id, data):
        self.app._can.device.enqueue(frame_id, data)
        self.assertTrue(self.app._can.poll())

    def test_monitor_shows_negative_temperatures(self):
        self.app._activate_module(2)
        self.receive(0x152, (0xFB, 0xFE))
        self.assertEqual(self.monitor._temp_text.get(), "BAT -5C / -2C")

    def test_temperature_and_eta_survive_view_switches(self):
        self.app._activate_module(2)
        self.receive(0x152, (7, 9))
        self.assertEqual(self.monitor._temp_text.get(), "BAT 7C / 9C")
        self.app._activate_module(1)
        self.assertEqual(self.precond._temp_text.get(), "7/9°C")
        self.assertEqual(self.precond._eta_text.get(), "~42 min to 21C")
        self.receive(0x152, (21, 23))
        self.assertEqual(self.precond._temp_text.get(), "21/23°C")
        self.assertEqual(self.precond._eta_text.get(), "At or above 21C")
        self.assertEqual(self.app._can.device.sent, [])

    def test_negative_temperature_and_short_frames(self):
        self.receive(0x152, (0xFB, 2))
        self.app._activate_module(1)
        self.assertEqual(self.precond._temp_text.get(), "-5/2°C")
        self.assertEqual(self.precond._eta_text.get(), "~78 min to 21C")
        self.receive(0x152, (1,))
        self.assertEqual(self.precond._temp_text.get(), "-5/2°C")
        self.assertEqual(self.app._can.device.sent, [])

    def test_background_listener_is_passive_and_not_duplicated(self):
        self.precond._precond_starting = True
        initial_filters = list(self.app._can.device.filters)
        with mock.patch.object(self.precond, "_update_battery_temp", wraps=self.precond._update_battery_temp) as update:
            self.receive(0x152, (7, 9))
            self.receive(0x152, (7, 9))
            self.receive(0x152, (7,))
            self.receive(0x4ED, (0, 0, 0))
            self.assertEqual(update.call_count, 1)
        self.assertEqual(self.app._can.device.filters, initial_filters)
        self.assertEqual(self.app._can.device.sent, [])
        for _ in range(2):
            self.app._activate_module(1)
            self.app._activate_module(2)
        self.assertEqual(
            self.app._can._handlers[0x152].count(self.precond.on_background_frame), 1
        )

    def test_bmu_progress_survives_burst_of_other_frames(self):
        self.app._activate_module(1)
        can = self.app._can.device
        for i in range(60):
            can.enqueue(0x100 + i, (0,))
        can.enqueue(0x2AD, (0, 0x05))
        while can.any():
            self.app._can.poll()
        self.assertEqual(can.missed, 0)
        self.assertEqual(self.precond._bmu_text.get(), "Checking")
        self.assertEqual(self.precond._command_text.get(), "Press B to stop")
        self.receive(0x2AD, (0, 0x15))
        self.assertEqual(self.precond._bmu_text.get(), "Active")
        self.receive(0x2AD, (0, 0x01))
        self.assertEqual(self.precond._bmu_text.get(), "Not active")
        self.assertEqual(can.sent, [])

    def test_repeated_bmu_frames_do_not_log_each_frame(self):
        self.app._activate_module(1)
        with mock.patch("builtins.print") as output:
            self.receive(0x2AD, (0, 0x05))
            for _ in range(10):
                self.receive(0x2AD, (0, 0x05))
        self.assertLessEqual(output.call_count, 1)

    def test_application_drains_bounded_batch(self):
        can = self.app._can.device
        for i in range(40):
            can.enqueue(0x100 + i, (0,))
        with mock.patch.object(self.app, "_poll_buttons", side_effect=[None, RuntimeError("stop")]):
            with self.assertRaisesRegex(RuntimeError, "stop"):
                self.app.run()
        self.assertEqual(len(can.frames), 8)
        self.app._wifi.tick.assert_called_once()
        self.assertEqual(can.sent, [])

    def test_only_heater_frames_refresh_activity_and_wake_display(self):
        can = self.app._can.device
        self.app._backlight = mock.Mock()
        self.app._display_asleep = True
        self.app._last_activity_ms = 10
        with mock.patch.object(self.app_module, "_ticks_ms", return_value=100):
            for frame_id in (0x152, 0x2AD, 0x4ED, 0x400):
                self.receive(frame_id, (0, 1))
            for extended, rtr in ((True, False), (False, True)):
                can.enqueue(0x496, (0x16,), extended=extended, rtr=rtr)
                self.assertTrue(self.app._can.poll())
            self.assertTrue(self.app._display_asleep)
            self.assertEqual(self.app._last_activity_ms, 10)
            self.app._backlight.value.assert_not_called()
            for frame_id in (0x496, 0x475, 0x438, 0x453, 0x418):
                self.app._last_activity_ms = 10
                self.receive(frame_id, (0, 0, 0, 0))
                self.assertEqual(self.app._last_activity_ms, 100)
        self.assertFalse(self.app._display_asleep)
        self.app._backlight.value.assert_called_once_with(1)
        self.assertEqual(can.sent, [])

    def test_non_heater_traffic_does_not_prevent_timeout(self):
        self.app._activate_module(1)
        self.app._backlight = mock.Mock()
        self.app._display_asleep = False
        can = self.app._can.device
        can.enqueue(0x2AD, (0, 0x05))
        with mock.patch.object(self.app_module, "_ticks_ms", side_effect=[1000, 61000]), \
             mock.patch.object(self.app, "_poll_buttons", side_effect=[None, RuntimeError("stop")]):
            with self.assertRaisesRegex(RuntimeError, "stop"):
                self.app.run()
        self.assertTrue(self.app._display_asleep)
        self.app._backlight.value.assert_called_once_with(0)
        self.assertEqual(self.precond._bmu_text.get(), "Checking")
        self.assertEqual(can.sent, [])


if __name__ == "__main__":
    unittest.main()
