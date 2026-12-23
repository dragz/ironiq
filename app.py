import sys
import time
import lvgl as lv

if sys.platform == "linux":  # unix port, see unix/main.py
    from hw import Pin, init_display
else:
    from machine import Pin
    from lv_tdisplay_s3 import LvDisplay  # needs tdisplay_s3.py too; both from ../playground

    def init_display():
        disp = LvDisplay(rotation=0)  # portrait 170x320; its lv_utils event loop drives LVGL
        return disp, disp.loop

from can_bus import CanBus
from can_monitor import CanMonitorModule
from nav_debug import NavDebugModule
from seat_and_steering_wheel_warmer import SeatAndSteeringWheelWarmerModule, WARMERS
from precond_view import PrecondSceneModule
from wifi_manager import WiFiManager
from wifi_settings import WiFiSettingsModule


BOT_BUTTON_PIN = 0
KEY_BUTTON_PIN = 14
DISPLAY_IDLE_TIMEOUT_MS = 60_000
CAN_POLL_BATCH_SIZE = 32


def _ticks_ms():
    ticks_ms = getattr(time, "ticks_ms", None)
    if ticks_ms is not None:
        return ticks_ms()
    return int(time.monotonic() * 1000)


def _ticks_diff(newer, older):
    ticks_diff = getattr(time, "ticks_diff", None)
    if ticks_diff is not None:
        return ticks_diff(newer, older)
    return newer - older


class IroniqApp:
    def __init__(self):
        self._display, self._task_handler = init_display()
        self._can = CanBus(tx_pin=17, rx_pin=21, bitrate=500000)
        self._can.enable_all_frame_monitoring()
        self._wifi = WiFiManager()
        self._backlight = None if sys.platform == "linux" else Pin(38, Pin.OUT, value=1)
        self._display_asleep = False
        self._last_activity_ms = _ticks_ms()
        for frame_id in set(cfg["frame_id"] for cfg in WARMERS.values()):
            self._can.register_handler(frame_id, self._on_heater_activity)

        self._bot_button = Pin(BOT_BUTTON_PIN, Pin.IN, Pin.PULL_UP)
        self._key_button = Pin(KEY_BUTTON_PIN, Pin.IN, Pin.PULL_UP)
        self._bot_was_pressed = False
        self._key_was_pressed = False

        self._modules = [
            SeatAndSteeringWheelWarmerModule(self._can),
            PrecondSceneModule(self._can),
            CanMonitorModule(self._can),
            NavDebugModule(self._can),
            WiFiSettingsModule(self._can, self._wifi),
        ]
        self._active_module_index = None
        self._active_frame_ids = ()
        self._active_uses_software_filter = False

        self._init_ui_shell()
        for module in self._modules:
            module.build_view(self._content)
            for frame_id in module.background_frame_ids():
                self._can.register_handler(frame_id, module.on_background_frame)

        self._init_footer()
        self._activate_module(0)

    def _init_ui_shell(self):
        scr = lv.screen_active()
        scr.set_style_bg_color(lv.color_make(8, 12, 18), 0)
        scr.set_style_pad_all(0, 0)

        self._content = lv.obj(scr)
        self._content.set_size(lv.pct(100), lv.pct(100))
        self._content.set_style_bg_opa(lv.OPA.TRANSP, 0)
        self._content.set_style_border_width(0, 0)

    def _init_footer(self):
        bot_indicator = lv.label(lv.screen_active())
        bot_indicator.set_style_text_font(lv.font_montserrat_20, 0)
        bot_indicator.set_style_text_color(lv.color_make(255, 184, 77), 0)
        bot_indicator.set_text("B")
        bot_indicator.align(lv.ALIGN.BOTTOM_LEFT, 8, -8)

        key_indicator = lv.label(lv.screen_active())
        key_indicator.set_style_text_font(lv.font_montserrat_20, 0)
        key_indicator.set_style_text_color(lv.color_make(120, 200, 255), 0)
        key_indicator.set_text("K")
        key_indicator.align(lv.ALIGN.BOTTOM_RIGHT, -8, -8)

        self._view_title = lv.label(lv.screen_active())
        self._view_title.set_style_text_font(lv.font_montserrat_14, 0)
        self._view_title.set_style_text_color(lv.color_make(130, 150, 170), 0)
        self._view_title.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        self._view_title.set_width(lv.pct(100))
        self._view_title.align(lv.ALIGN.BOTTOM_MID, 0, -10)

    def _activate_module(self, index):
        if self._active_module_index is not None:
            current = self._modules[self._active_module_index]
            if self._active_uses_software_filter:
                self._can.unregister_any_handler(current.on_frame)
            else:
                for frame_id in self._active_frame_ids:
                    self._can.unregister_handler(frame_id, current.on_frame)
            current.on_exit()

        self._active_module_index = index
        active = self._modules[self._active_module_index]
        self._active_frame_ids = tuple(active.frame_ids())
        self._active_uses_software_filter = active.use_software_filter()
        if self._active_uses_software_filter:
            self._can.register_any_handler(active.on_frame)
        else:
            for frame_id in self._active_frame_ids:
                self._can.register_handler(frame_id, active.on_frame)
        active.configure_filter(self._can)
        active.on_enter()
        self._view_title.set_text("View: {}".format(active.title))
        print("Active view:", active.title)

    def _next_view(self):
        next_index = (self._active_module_index + 1) % len(self._modules)
        self._activate_module(next_index)

    def _active_module(self):
        return self._modules[self._active_module_index]

    def _poll_buttons(self):
        bot_is_pressed = self._bot_button.value() == 0
        key_is_pressed = self._key_button.value() == 0
        bot_pressed = bot_is_pressed and not self._bot_was_pressed
        key_pressed = key_is_pressed and not self._key_was_pressed
        woke_display = self._display_asleep and (bot_pressed or key_pressed)

        if bot_pressed or key_pressed:
            self._last_activity_ms = _ticks_ms()
            if woke_display:
                self._set_display_awake(True)

        if bot_pressed and not woke_display:
            self._active_module().on_action()

        if key_pressed:
            self._next_view()

        self._bot_was_pressed = bot_is_pressed
        self._key_was_pressed = key_is_pressed

    def _set_display_awake(self, awake):
        if self._backlight is None:
            return False
        self._backlight.value(1 if awake else 0)
        self._display_asleep = not awake
        return True

    def _on_heater_activity(self, frame_id, is_extended, is_rtr, payload):
        if is_extended or is_rtr:
            return
        self._last_activity_ms = _ticks_ms()
        if self._display_asleep:
            self._set_display_awake(True)

    def run(self):
        print("CAN initialized, waiting for messages...")
        self._wifi.start()
        self._last_activity_ms = _ticks_ms()
        while True:
            self._poll_buttons()
            self._active_module().tick()
            self._wifi.tick()
            received = False
            for _ in range(CAN_POLL_BATCH_SIZE):
                if not self._can.poll():
                    break
                received = True
            if (
                not self._display_asleep
                and _ticks_diff(_ticks_ms(), self._last_activity_ms) >= DISPLAY_IDLE_TIMEOUT_MS
            ):
                self._set_display_awake(False)
            if not received:
                time.sleep_ms(1)


def main():
    app = IroniqApp()
    app.run()
