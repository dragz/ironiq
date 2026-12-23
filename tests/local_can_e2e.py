"""Exercise the actual Unix app against can_sim on an isolated vcan0.

Use local_can_runner.py; never run the simulator against a vehicle CAN bus.
"""

import sys
import time
import io
import os

sys.path[:0] = ["", "unix", "../playground"]
import hw
import lvgl as lv

# /sys is mounted from the host, so its CAN interfaces do not reflect the
# isolated network namespace. The runner passes the private vcan0 index.
original_open = open
def namespace_open(path, *args):
    if path == "/sys/class/net/vcan0/ifindex":
        return io.StringIO(os.getenv("IRONIQ_TEST_CAN_IFINDEX"))
    return original_open(path, *args)

hw.open = namespace_open
sys.modules["CAN"] = hw.CAN
sys.modules["lvgl"] = hw.Lvgl()
import app
import precond_view
from precond import BMU_PRECOND_ACTIVE_STATUS, BMU_PRECOND_CHECKING_STATUS, BMU_PRECOND_INACTIVE_STATUS


class TestPin:
    def __init__(self):
        self.pressed = False

    def value(self):
        return 0 if self.pressed else 1


application = app.IroniqApp()
application._activate_module(1)
view = application._active_module()
button = TestPin()
application._bot_button = button
application._key_button = TestPin()
status_history = []
command_history = []
view._bmu_text.observe(status_history.append)
view._command_text.observe(command_history.append)
original_poll_buttons = application._poll_buttons
started = time.ticks_ms()
phase = 0
checked_render = False


def assert_status_rendered():
    lv.refr_now(None)
    snapshot = lv.snapshot_take(lv.screen_active(), lv.COLOR_FORMAT.RGB565)
    stride = snapshot.header.stride
    pixels = bytes(snapshot.data.__dereference__(stride * snapshot.header.h))
    target = view._bmu_color.get().to_u16()
    y = precond_view.STATUS_Y
    assert any(
        pixels[j * stride + 2 * i] | pixels[j * stride + 2 * i + 1] << 8 == target
        for j in range(y, y + 22) for i in range(20, 150)
    ), "BMU status text not rendered"
    assert not view._heat.has_flag(lv.obj.FLAG.HIDDEN), "Heating icon not visible"


def drive_buttons():
    global phase, checked_render
    if time.ticks_diff(time.ticks_ms(), started) > 15000:
        raise RuntimeError("Timed out; phase={} BMU={} statuses={} commands={}".format(
            phase, view._bmu_status, status_history, command_history
        ))

    if phase == 0 and view._bmu_status == BMU_PRECOND_INACTIVE_STATUS:
        button.pressed = True
        phase = 1
    elif phase == 1:
        button.pressed = False
        phase = 2
    elif phase == 2 and view._bmu_status == BMU_PRECOND_CHECKING_STATUS and not checked_render:
        assert_status_rendered()
        checked_render = True
        print("Checking status rendered")
    elif phase == 2 and view._bmu_status == BMU_PRECOND_ACTIVE_STATUS:
        assert "Checking" in status_history, status_history
        assert checked_render, "Checking was never rendered"
        assert_status_rendered()
        print("Active status rendered")
        assert view._command_text.get() == "Press B to stop precond", command_history
        button.pressed = True
        phase = 3
    elif phase == 3:
        button.pressed = False
        phase = 4
    elif phase == 4 and view._bmu_status == BMU_PRECOND_INACTIVE_STATUS:
        assert "Checking" in status_history, status_history
        assert "Active" in status_history, status_history
        assert view._temp_text.get() != "Waiting...", view._temp_text.get()
        print("BMU status history:", status_history)
        print("Command history:", command_history)
        print("Battery temperature:", view._temp_text.get(), view._eta_text.get())
        print("LOCAL_CAN_E2E_OK")
        raise SystemExit(0)

    original_poll_buttons()


application._poll_buttons = drive_buttons
application.run()
