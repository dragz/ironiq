import lvgl as lv

from module_base import ViewModule
from ui_subjects import Subject, color
from assets import car_assets
from assets.car_assets import ASSETS

# Raw CAN byte -> heater level 0..3 (negative levels are ventilation, shown as a snowflake).
FRONT_SEAT_WARMER_STATES = {0x46: 3, 0x3E: 2, 0x36: 1, 0x16: 0}
REAR_SEAT_WARMER_STATES = {0x41: 2, 0x31: 1, 0x11: 0}
STEERING_WHEEL_WARMER_STATES = {0x1: True, 0x0: False}
# Fill these constants with the correct CAN frame IDs and payload byte indexes.
FRONT_LEFT_SEAT_WARMER = {'frame_id': 0x496, 'byte_index': 0,
                            'states': FRONT_SEAT_WARMER_STATES}
FRONT_RIGHT_SEAT_WARMER = {'frame_id': 0x475, 'byte_index': 0,
                            'states': FRONT_SEAT_WARMER_STATES}
REAR_LEFT_SEAT_WARMER = {'frame_id': 0x438, 'byte_index': 0,
                            'states': REAR_SEAT_WARMER_STATES}
REAR_RIGHT_SEAT_WARMER = {'frame_id': 0x453, 'byte_index': 0,
                            'states': REAR_SEAT_WARMER_STATES}
STEERING_WHEEL_WARMER = {'frame_id': 0x418, 'byte_index': 3,
                            'states': STEERING_WHEEL_WARMER_STATES}
WARMERS = {"FL": FRONT_LEFT_SEAT_WARMER, "FR": FRONT_RIGHT_SEAT_WARMER, "RL": REAR_LEFT_SEAT_WARMER,
           "RR": REAR_RIGHT_SEAT_WARMER, "SW": STEERING_WHEEL_WARMER}

# Hardware filter config for single ID + bitmap mode.
# This can pass a frame-ID range to reduce bus load.
HEATER_FILTER_FRAME_ID = 0x400
HEATER_FILTER_BITMAP = 0x700

ASSET_DIR = car_assets.__file__.rsplit("/", 1)[0]


def mix(a, b, t):  # a*t + b*(1-t), RGB tuples
    return tuple(int(x * t + y * (1 - t)) for x, y in zip(a, b))


SEAT_TOP, SEAT_BOTTOM = (46, 52, 62), (30, 34, 41)
SEAT_EDGE = color(66, 74, 86)
PILL_OFF = color(58, 64, 74)
WHEEL_OFF, WHEEL_ON = color(138, 147, 160), color(255, 138, 61)
LEVEL_RGB = {-2: (47, 128, 255), -1: (100, 210, 255), 1: (255, 181, 71), 2: (255, 138, 61), 3: (255, 77, 58)}
LEVEL = {k: color(*v) for k, v in LEVEL_RGB.items()}

# Layout matches the 170x320 artwork: cabin x 36..134, y 136..254.
SEATS = {"FL": (44, 156, 36, 30), "FR": (90, 156, 36, 30), "RL": (41, 214, 28, 22), "RR": (101, 214, 28, 22)}
RM = (71, 214, 28, 22)  # rear middle, no heater
WHEEL = (44, 142)  # steering wheel image, top-left

HIDDEN = lv.obj.FLAG.HIDDEN
_keep = []  # image data and descriptors: LVGL holds raw pointers to them


def show(o, on):
    o.remove_flag(HIDDEN) if on else o.add_flag(HIDDEN)


def image(parent, name, x, y):
    w, h, fmt, _ = ASSETS[name]
    data = open("%s/%s.%s" % (ASSET_DIR, name, "rgb565" if fmt == "RGB565" else "argb"), "rb").read()
    dsc = lv.image_dsc_t({"header": {"magic": lv.IMAGE_HEADER_MAGIC, "cf": getattr(lv.COLOR_FORMAT, fmt), "w": w, "h": h,
                                     "stride": w * (2 if fmt == "RGB565" else 4)}, "data_size": len(data), "data": data})
    _keep.append((data, dsc))
    img = lv.image(parent)
    img.set_src(dsc)
    img.set_pos(x, y)
    if fmt == "ARGB8888":  # white masks, coloured per state
        img.set_style_image_recolor_opa(lv.OPA.COVER, 0)
    return img


def box(parent, x, y, w, h, radius, color=None, border=None, top=None, bottom=None):
    o = lv.obj(parent)
    o.remove_style_all()  # no theme padding, shadow, scrollbars
    o.set_pos(x, y)
    o.set_size(w, h)
    o.set_style_radius(radius, 0)
    if color is not None:
        o.set_style_bg_color(color, 0)
        o.set_style_bg_opa(lv.OPA.COVER, 0)
    if border is not None:
        o.set_style_border_color(border, 0)
        o.set_style_border_width(1, 0)
    if top is not None:
        shade(o, top, bottom)
    return o


def shade(o, top, bottom):  # vertical gradient from RGB tuples
    o.set_style_bg_color(color(*top), 0)
    o.set_style_bg_grad_color(color(*bottom), 0)
    o.set_style_bg_grad_dir(lv.GRAD_DIR.VER, 0)
    o.set_style_bg_opa(lv.OPA.COVER, 0)


class Seat:
    def __init__(self, parent, x, y, w, h, heated=True):
        front = w > 30
        self.cushion = box(parent, x, y, w, h, 8 if front else 6, border=SEAT_EDGE, top=SEAT_TOP, bottom=SEAT_BOTTOM)
        bh = 12 if front else 10
        self.back = box(parent, x, y + h + 2, w, bh, 5, border=SEAT_EDGE, top=SEAT_TOP, bottom=SEAT_BOTTOM)
        hw = 18 if front else 14
        box(parent, x + (w - hw) // 2, y + h + bh + 4, hw, 5 if front else 4, 2, border=SEAT_EDGE, top=SEAT_TOP, bottom=SEAT_BOTTOM)  # headrest
        self.pills, self.icons = [], {}
        if not heated:
            return
        s = 20 if front else 16
        for kind in ("heat", "snow"):
            self.icons[kind] = image(parent, "%s%d" % (kind, s), x + (w - s) // 2, y + (h - s) // 2)
        pw, gap = (8, 3) if front else (6, 2)
        px = x + (w - 3 * pw - 2 * gap) // 2
        for i in range(3):  # level pills in the backrest, so the level reads without colour too
            self.pills.append(box(parent, px + i * (pw + gap), y + h + 2 + (bh - 4) // 2, pw, 4, 2, color=PILL_OFF))

    def set(self, level):
        on = level != 0
        c = LEVEL.get(level, SEAT_EDGE)
        tint = mix(LEVEL_RGB[level], SEAT_TOP, 0.35) if on else SEAT_TOP
        for part in (self.cushion, self.back):
            shade(part, tint, SEAT_BOTTOM)
            part.set_style_border_color(c, 0)
        for kind, ic in self.icons.items():
            show(ic, (kind == "heat" and level > 0) or (kind == "snow" and level < 0))
            ic.set_style_image_recolor(c, 0)
        for i, p in enumerate(self.pills):
            p.set_style_bg_color(c if i < abs(level) else PILL_OFF, 0)


class SeatAndSteeringWheelWarmerModule(ViewModule):
    title = "Heaters"

    def __init__(self, can_bus):
        super().__init__(can_bus)
        self._root = None
        self._states = {name: Subject(0) for name in SEATS}
        self._states["SW"] = Subject(False)

    def build_view(self, parent):
        # The artwork is drawn in screen pixels, so sit on the screen rather than in the padded content box.
        w, h = ASSETS["car"][:2]
        self._root = box(parent.get_screen(), 0, 0, w, h, 0)
        image(self._root, "car", 0, 0)  # creation order is drawing order
        for name, r in SEATS.items():
            self._states[name].observe(Seat(self._root, *r).set)
        Seat(self._root, *RM, heated=False)
        wheel = image(self._root, "wheel", *WHEEL)
        self._states["SW"].observe(lambda on: wheel.set_style_image_recolor(WHEEL_ON if on else WHEEL_OFF, 0))
        self._set_visible(False)

    def _set_visible(self, is_visible):
        self.set_view_visible(self._root, is_visible, lv.obj.FLAG.HIDDEN)

    def frame_ids(self):
        return tuple(dict.fromkeys(cfg['frame_id'] for cfg in WARMERS.values()))

    def hardware_filter(self):
        return ("single", HEATER_FILTER_FRAME_ID, HEATER_FILTER_BITMAP)

    def on_enter(self):
        self._set_visible(True)

    def on_exit(self):
        self._set_visible(False)

    def on_action(self):
        pass

    def on_frame(self, frame_id, is_extended, is_rtr, payload):
        data = bytes(payload)
        for name, cfg in WARMERS.items():
            if cfg['frame_id'] != frame_id or cfg['byte_index'] >= len(data):
                continue
            raw_value = data[cfg['byte_index']]
            state = cfg['states'].get(raw_value)
            if state is None:
                print("{}: unknown warmer state 0x{:02X}".format(name, raw_value))
            else:
                self._states[name].set(state)

    def tick(self):
        pass
