# Heater view self-check on the unix LVGL port, from this directory: ../upy_lvgl tests/heater_view.py
import sys
sys.path[:0] = ["", "../playground"]
import lvgl as lv
from lv_sdl import LvDisplay
disp = LvDisplay()
import seat_and_steering_wheel_warmer as m
scr = lv.screen_active()
mod = m.SeatAndSteeringWheelWarmerModule(None)
mod.build_view(lv.obj(scr))
mod.on_enter()
mod.on_frame(0x496, False, False, b"\x46")      # FL high
mod.on_frame(0x438, False, False, b"\x31")      # RL low
mod.on_frame(0x418, False, False, b"\0\0\0\x01")  # wheel on
mod.on_frame(0x475, False, False, b"\x99")      # FR unknown -> ignored
b = lv.snapshot_take(scr, lv.COLOR_FORMAT.RGB565)
st = b.header.stride
mv = bytes(b.data.__dereference__(st * b.header.h))
px = lambda x, y: mv[y * st + 2 * x] | mv[y * st + 2 * x + 1] << 8
u = lambda c: c.to_u16()
x, y, w, h = m.SEATS["FL"]
assert px(x, y + h // 2) == u(m.LEVEL[3])
x, y, w, h = m.SEATS["RL"]
assert px(x, y + h // 2) == u(m.LEVEL[1])
x, y, w, h = m.SEATS["FR"]
assert px(x, y + h // 2) == u(m.SEAT_EDGE)
p = m.ASSETS["wheel"][3]
assert px(m.WHEEL[0] + p[0], m.WHEEL[1] + p[1]) == u(m.WHEEL_ON)
mod.on_exit()
print("heater view OK")
