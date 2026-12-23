# Precond scene self-check on the unix LVGL port, from this directory: ../upy_lvgl tests/precond_view.py [dump.raw]
import sys
sys.path[:0] = ["", "unix", "../playground"]
import lvgl as lv
import hw
sys.modules["lvgl"] = hw.Lvgl()  # the unix build lacks some fonts
from lv_sdl import LvDisplay
disp = LvDisplay()
import precond_view as d


class FakeCan:
    def __init__(self):
        self.filters = []

    def set_raw_dual_exact(self, *args):
        self.filters.append(args)

    def set_raw_single(self, *args):
        self.filters.append(args)


scr = lv.screen_active()
can = FakeCan()
mod = d.PrecondSceneModule(can)
mod.build_view(lv.obj(scr))
assert not mod.use_software_filter()
mod.configure_filter(can)
assert can.filters[-1] == (0x2AD, 0x4ED)  # BMU + NAV
filters_before = len(can.filters)
mod.on_background_frame(0x152, False, False, bytes((7, 9)))
assert len(can.filters) == filters_before  # passive updates must not change CAN filters
assert mod._temp_text.get() == "7/9°C"
assert mod._eta_text.get() == "~42 min to 21C"
mod.on_enter()
mod.on_frame(0x152, False, False, bytes((7, 9)))  # coldest/hottest cell, a third of the way to 21 C
assert can.filters[-1] == (0x2AD, 0x4ED)  # back to BMU after the temp frame
mod.on_frame(0x2AD, False, False, bytes((0, 0x15)))  # precond active
lv.refr_now(None)
b = lv.snapshot_take(scr, lv.COLOR_FORMAT.RGB565)
st = b.header.stride
mv = bytes(b.data.__dereference__(st * b.header.h))
px = lambda x, y: mv[y * st + 2 * x] | mv[y * st + 2 * x + 1] << 8
x, y, w, h = d.BATT
cx = x + 10
fill = mod._fill.get_style_bg_color(0).to_u16()
assert px(x + 1, y + h // 2) == d.BATT_LINE.to_u16()
assert px(cx, y + h - 8) == fill  # filled at the bottom
assert px(cx, y + 10) == 0  # empty at the top
assert abs(sum(px(cx, j) == fill for j in range(y, y + h)) - (h - 10) // 3) <= 2  # a third full
assert not mod._heat.has_flag(lv.obj.FLAG.HIDDEN)  # heat icon while active
assert any(px(i, j) == 0xFFFF for j in range(36, 70) for i in range(34, 136))  # cell temps on the bonnet
assert mod._bmu_text.get() == "Active"
assert any(px(i, j) == mod._bmu_color.get().to_u16() for j in range(d.STATUS_Y, d.STATUS_Y + 22) for i in range(20, 150))
if len(sys.argv) > 1:  # dump the screen as raw RGB565 for a look
    open(sys.argv[1], "wb").write(mv)
print("precond view OK")
