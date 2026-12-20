# Unix-port stand-ins for the T-Display S3 hardware: SDL window for the panel, b/k keys for the
# buttons and SocketCAN (vcan0 by default, IRONIQ_CAN=can0 for a real adapter) for the TWAI driver.
import os
import select
import socket
import struct
import sys
import lvgl as lv
import lv_utils

AF_CAN, CAN_RAW = 29, 1
CAN_EFF_FLAG, CAN_RTR_FLAG = 0x80000000, 0x40000000
FRAME = "<IB3x8s"  # struct can_frame: id, len, pad, data


class Lvgl:  # lvgl with each missing font_montserrat_N served by the largest built-in size below N
    def __getattr__(self, name):
        if name.startswith("font_montserrat_") and not hasattr(lv, name):
            n = int(name[16:])
            name = "font_montserrat_%d" % max([s for s in (14, 16, 24) if s <= n] or [14])
        return getattr(lv, name)


def init_display():
    disp = lv.sdl_window_create(170, 320)
    lv.sdl_window_set_zoom(disp, 2)  # the 170x320 panel is tiny on a desktop
    return disp, (lv.sdl_mouse_create(), listen_keys(lv.sdl_keyboard_create()), lv_utils.event_loop())


def listen_keys(keypad):  # key presses on keypad (the SDL window) count as button presses
    group = lv.group_create()
    keypad.set_group(group)
    sink = lv.obj(lv.layer_sys())  # invisible, always-focused receiver for the key events
    sink.remove_style_all()
    sink.set_size(0, 0)
    group.add_obj(sink)
    sink.add_event_cb(lambda e: _pressed.add(chr(e.get_key()).lower()), lv.EVENT.KEY, None)
    return keypad, group, sink


class CAN:  # same calls as the micropython-esp32-twai driver that can_bus.py uses
    NORMAL = 0
    FILTER_RAW_SINGLE = 0
    FILTER_RAW_DUAL = 1

    def __init__(self, bus, **_):
        name = os.getenv("IRONIQ_CAN") or "vcan0"
        self._sock = socket.socket(AF_CAN, socket.SOCK_RAW, CAN_RAW)
        self._sock.bind(struct.pack("<H2xi16x", AF_CAN, int(open("/sys/class/net/%s/ifindex" % name).read())))
        self._sock.setblocking(False)
        self._filter = None  # (mode, code, mask); None accepts everything, like the driver before set_filters
        self._pending = None
        print("CAN on", name)

    def set_filters(self, bank, mode, params, *_):
        self._filter = (mode, params[0] & 0xFFFFFFFF, params[1] & 0xFFFFFFFF)

    def _accepts(self, frame_id, rtr):
        # ponytail: compares ID and RTR bits only; the data-byte bits are don't-care in every filter can_bus.py sets.
        if self._filter is None:
            return True
        mode, code, mask = self._filter
        bits = frame_id << 21 | rtr << 20
        if not (bits ^ code) & ~mask & 0xFFF00000:
            return True
        return mode == CAN.FILTER_RAW_DUAL and not ((bits >> 16) ^ code) & ~mask & 0xFFF0

    def any(self):
        while self._pending is None:
            try:
                raw_id, n, data = struct.unpack(FRAME, self._sock.recv(16))
            except OSError:  # EAGAIN: nothing queued
                return False
            frame_id, rtr = raw_id & 0x7FF, bool(raw_id & CAN_RTR_FLAG)
            if not raw_id & CAN_EFF_FLAG and self._accepts(frame_id, rtr):
                self._pending = (frame_id, False, rtr, data[:n])
        return True

    def recv(self):
        self.any()
        frame, self._pending = self._pending, None
        return frame

    def send(self, data, frame_id):
        self._sock.send(struct.pack(FRAME, frame_id, len(data), bytes(data)))


_KEYS = {0: "b", 14: "k"}  # app.py's BOT and KEY pins
_pressed = set()
_stdin = select.poll()
_stdin.register(sys.stdin, select.POLLIN)


class Pin:  # press b or k in the SDL window, or type it + Enter in the terminal
    IN = PULL_UP = 0

    def __init__(self, pin, *_):
        self._key = _KEYS[pin]

    def value(self):
        if _stdin.poll(0):
            _pressed.update(sys.stdin.readline().strip().lower())
        if self._key in _pressed:
            _pressed.discard(self._key)
            return 0  # pressed (pull-up)
        return 1
