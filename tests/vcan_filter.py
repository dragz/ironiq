# TWAI filter encoding (can_bus.py) against the unix emulation (unix/hw.py), needs vcan0 up:
#   ../upy_lvgl tests/vcan_filter.py
import sys
sys.path[:0] = ["unix", ""]
import hw
sys.modules["CAN"] = hw.CAN
from can_bus import CanBus

bus = CanBus()
acc = lambda *ids: [i for i in ids if bus.device._accepts(i, False)]
IDS = (0x152, 0x2AD, 0x400, 0x418, 0x496, 0x4ED, 0x7FF, 0x123)
bus.set_raw_dual(0x400, 0x700, 0x2AD, 0x7FF)
assert acc(*IDS) == [0x2AD, 0x400, 0x418, 0x496, 0x4ED]  # mask 0x700: 0x400..0x4FF
bus.set_raw_dual_exact(0x2AD, 0x4ED)
assert acc(*IDS) == [0x2AD, 0x4ED]
bus.set_raw_single(0x152, 0x7FF)
assert acc(*IDS) == [0x152]
bus.set_raw_single(0x400, 0x700)
assert acc(*IDS) == [0x400, 0x418, 0x496, 0x4ED]
bus.allow_all()
assert acc(*IDS) == list(IDS)
print("vcan filter OK")
