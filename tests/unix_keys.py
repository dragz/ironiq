# Window keys as T-Display buttons on the unix port: ../upy_lvgl tests/unix_keys.py
import sys
sys.path[:0] = ["unix", ""]
import lvgl as lv
import hw

hw.init_display()
script = [(ord("k"), True), (ord("k"), False), (ord("x"), True), (ord("x"), False)]


def read(indev, data):  # a keypad that types k, then x, standing in for the SDL keyboard
    key, pressed = script.pop(0) if script else (0, False)
    data.key = key
    data.state = lv.INDEV_STATE.PRESSED if pressed else lv.INDEV_STATE.RELEASED


keypad = lv.indev_create()
keypad.set_type(lv.INDEV_TYPE.KEYPAD)
keypad.set_read_cb(read)
hw.listen_keys(keypad)
bot, key = hw.Pin(0), hw.Pin(14)
import time
time.sleep_ms(300)  # lv_utils' event loop reads the keypad every 33 ms
assert (bot.value(), key.value()) == (1, 0)  # k pressed once
assert (bot.value(), key.value()) == (1, 1)  # and only once
print("unix keys OK")
