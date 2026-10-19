# Dashboard self-check on the unix LVGL port, from this directory: ../upy_lvgl tests/dashboard_view.py
import sys
sys.path[:0] = ["", "../playground"]
import lvgl as lv
from lv_sdl import LvDisplay
disp = LvDisplay()
import dashboard as d
import seat_and_steering_wheel_warmer as h


class FakeCan:
    def __init__(self):
        self.filters = []

    def set_raw_dual(self, *args):
        self.filters.append(args)


scr = lv.screen_active()
can = FakeCan()
mod = d.DashboardModule(can)
mod.build_view(lv.obj(scr))
assert mod.use_software_filter()
mod.configure_filter(can)
assert can.filters[-1] == (0x400, 0x700, 0x2AD, 0x7FF)  # heaters + BMU
mod._filter_temp()
assert can.filters[-1] == (0x400, 0x700, 0x152, 0x7FF)  # heaters + battery temp
mod.on_enter()
mod.on_frame(0x152, False, False, bytes((3, 9)))  # coldest/hottest cell
assert can.filters[-1][2] == 0x2AD  # back to BMU after the temp frame
mod.on_frame(0x2AD, False, False, bytes((0, 0x15)))  # precond active
mod.on_frame(0x496, False, False, b"\x46")  # FL heater high
lv.refr_now(None)
b = lv.snapshot_take(scr, lv.COLOR_FORMAT.RGB565)
st = b.header.stride
mv = bytes(b.data.__dereference__(st * b.header.h))
px = lambda x, y: mv[y * st + 2 * x] | mv[y * st + 2 * x + 1] << 8
u = lambda c: c.to_u16()
x, y, w, hh = h.SEATS["FL"]
assert px(x, y + hh // 2) == u(h.LEVEL[3])
x, y, w, hh = d.BATT
assert px(x, y + hh // 2) == u(d.BATT_LINE)
lit = [(i, j) for j in range(y, y + hh) for i in range(x, x + w) if px(i, j) == 0xFFFF]
assert lit and all(x + 2 < i < x + w - 2 for i, _ in lit)  # cell temps inside the battery
assert any(px(i, j) == 0xFFFF for j in range(y + hh, 98) for i in range(34, 136))  # heating time below it
assert mod._bmu_text.get() == "Active"
assert any(px(i, j) == u(mod._bmu_color.get()) for j in range(d.STATUS_Y, d.STATUS_Y + 17) for i in range(20, 150))
if len(sys.argv) > 1:  # dump the screen as raw RGB565 for a look
    open(sys.argv[1], "wb").write(mv)
print("dashboard OK")
