# Run the app on the unix LVGL port against SocketCAN, from the project directory:
#   sudo modprobe vcan && sudo ip link add dev vcan0 type vcan && sudo ip link set up vcan0
#   ../upy_lvgl unix/main.py        (feed frames with e.g. cansend vcan0 496#46)
import sys

sys.path[:0] = ["unix", ""]
import hw

sys.modules["CAN"] = hw.CAN  # can_bus.py does `import CAN`
sys.modules["lvgl"] = hw.Lvgl()  # the unix build lacks some fonts

from app import main

main()
