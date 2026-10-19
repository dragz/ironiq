import lvgl as lv

from precond import PrecondModule, BMU_FRAME_ID, NAV_FRAME_ID, BAT_TEMP_FRAME_ID
from seat_and_steering_wheel_warmer import (SeatAndSteeringWheelWarmerModule, HEATER_FILTER_FRAME_ID,
                                            HEATER_FILTER_BITMAP, box, show)
from ui_subjects import LabelBinding, color

BLACK = color(0, 0, 0)
WHITE = color(255, 255, 255)
BATT_LINE = color(199, 205, 214)
BATT = (41, 40, 84, 32)  # battery body on the bonnet plate (x 34..136, y 32..97); 5x14 terminal on the right
STATUS_Y = 258  # BMU status and command lines in the boot, below the rear headrests


class Outlined:  # centred white text with a 1 px black outline: LVGL has none, so 4 offset black copies underneath
    def __init__(self, parent, x, y, w, font=lv.font_montserrat_14):
        self.box = lv.obj(parent)
        self.box.remove_style_all()
        self.box.set_pos(x - 1, y - 1)  # 1 px margin so the offset copies aren't clipped
        self.box.set_size(w + 2, font.get_line_height() + 2)
        self.box.set_style_text_font(font, 0)  # inherited by the labels
        self.labels = []
        for dx, dy, c in ((-1, 0, BLACK), (1, 0, BLACK), (0, -1, BLACK), (0, 1, BLACK), (0, 0, WHITE)):
            lb = lv.label(self.box)
            lb.set_pos(1 + dx, 1 + dy)
            lb.set_width(w)
            lb.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
            lb.set_style_text_color(c, 0)
            self.labels.append(lb)

    def set(self, text):  # None hides it
        show(self.box, text is not None)
        if text is not None:
            for lb in self.labels:
                lb.set_text(text)


class DashboardModule(PrecondModule):
    # Heaters and preconditioning on one car scene. The precond logic (B button, BMU/NAV handling,
    # battery cell temperatures) is inherited; the heater module supplies the scene and seat states.
    title = "Dashboard"

    def __init__(self, can_bus):
        super().__init__(can_bus)
        self._heaters = SeatAndSteeringWheelWarmerModule(can_bus)

    def build_view(self, parent):
        self._heaters.build_view(parent)
        self._root = self._heaters._root

        bx, by, bw, bh = BATT
        box(self._root, bx, by, bw, bh, 6, border=BATT_LINE).set_style_border_width(2, 0)
        box(self._root, bx + bw, by + (bh - 14) // 2, 5, 14, 2, color=BATT_LINE)  # terminal
        f16 = lv.font_montserrat_16
        self._temp_text.observe(Outlined(self._root, bx, by + (bh - f16.get_line_height()) // 2, bw, f16).set)
        self._eta_text.observe(Outlined(self._root, 20, by + bh + 4, 130).set)

        for i, (text, text_color) in enumerate(((self._bmu_text, self._bmu_color),
                                                (self._command_text, self._command_color))):
            lb = lv.label(self._root)
            lb.set_style_text_font(lv.font_montserrat_14, 0)
            lb.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
            lb.set_long_mode(lv.label.LONG_MODE.SCROLL_CIRCULAR)  # long commands scroll instead of wrapping
            lb.set_pos(20, STATUS_Y + 17 * i)
            lb.set_width(130)
            LabelBinding(lb, text, text_color)

        self._set_visible(False)

    def use_software_filter(self):
        return True  # the heater range passes far more frames than we handle

    def configure_filter(self, can_bus):
        self._filter_bmu()

    # Filter 1 always passes the heater range (it includes NAV); filter 2 alternates BMU and battery temp.
    def _filter_bmu(self):
        self._can.set_raw_dual(HEATER_FILTER_FRAME_ID, HEATER_FILTER_BITMAP, BMU_FRAME_ID, 0x7FF)

    def _filter_temp(self):
        self._can.set_raw_dual(HEATER_FILTER_FRAME_ID, HEATER_FILTER_BITMAP, BAT_TEMP_FRAME_ID, 0x7FF)

    def on_frame(self, frame_id, is_extended, is_rtr, payload):
        if frame_id in (BMU_FRAME_ID, NAV_FRAME_ID, BAT_TEMP_FRAME_ID):
            super().on_frame(frame_id, is_extended, is_rtr, payload)
        else:
            self._heaters.on_frame(frame_id, is_extended, is_rtr, payload)
