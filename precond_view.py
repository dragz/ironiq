import lvgl as lv

from precond import (PrecondModule, BAT_TARGET_TEMP_C, BAT_TEMP_COLDEST_CELL_INDEX, BMU_PRECOND_CHECKING_STATUS,
                     BMU_PRECOND_ACTIVE_STATUS)
from seat_and_steering_wheel_warmer import ASSETS, LEVEL, box, image, mix, show
from ui_subjects import LabelBinding, color

BLACK = color(0, 0, 0)
WHITE = color(255, 255, 255)
BATT_LINE = color(199, 205, 214)
BATT = (50, 116, 70, 134)  # vertical battery over windscreen and cabin (x 50..120, y 116..250); terminal on top
TERMINAL = (72, 108, 26, 8)
FILL_INSET = 5
COLD_RGB, WARM_RGB = (80, 160, 255), (80, 235, 120)  # fill colour from 0 C to the target temperature
STATUS_Y = 256  # BMU status and command lines in the boot, below the cabin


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


class PrecondSceneModule(PrecondModule):
    # Battery preconditioning on the car artwork: cell temperatures and heating time on the bonnet, a
    # battery gauge filling towards the target temperature in the cabin, BMU status and command in the boot.
    # All CAN handling and the B button are inherited from PrecondModule.

    def build_view(self, parent):
        w, h = ASSETS["car"][:2]
        self._root = box(parent.get_screen(), 0, 0, w, h, 0)
        image(self._root, "car", 0, 0)

        f28, f16 = lv.font_montserrat_28, lv.font_montserrat_16
        self._temp_text.observe(Outlined(self._root, 34, 36, 102, f28).set)
        self._eta_text.observe(Outlined(self._root, 20, 40 + f28.get_line_height(), 130, f16).set)

        bx, by, bw, bh = BATT
        box(self._root, *TERMINAL, 2, color=BATT_LINE)
        box(self._root, bx, by, bw, bh, 10, color=BLACK, border=BATT_LINE).set_style_border_width(3, 0)
        self._fill = box(self._root, bx + FILL_INSET, by + bh - FILL_INSET, bw - 2 * FILL_INSET, 0, 5, color=BLACK)
        self._heat = image(self._root, "heat20", bx + (bw - 20) // 2, by + (bh - 20) // 2)
        self._heat.set_scale(512)  # 2x, around its centre
        self._heat.set_style_image_recolor(LEVEL[2], 0)
        show(self._heat, False)

        for i, (font, text, text_color) in enumerate(((lv.font_montserrat_20, self._bmu_text, self._bmu_color),
                                                      (f16, self._command_text, self._command_color))):
            lb = lv.label(self._root)
            lb.set_style_text_font(font, 0)
            lb.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
            lb.set_long_mode(lv.label.LONG_MODE.SCROLL_CIRCULAR)  # long commands scroll instead of wrapping
            lb.set_pos(20, STATUS_Y + 24 * i)
            lb.set_width(130)
            LabelBinding(lb, text, text_color)

        self._set_visible(False)

    def _update_battery_temp(self, payload):
        super()._update_battery_temp(payload)
        if len(payload) < 2:
            return
        coldest_cell_temp = self._signed_byte(payload[BAT_TEMP_COLDEST_CELL_INDEX])
        t = max(min(coldest_cell_temp / BAT_TARGET_TEMP_C, 1), 0)
        full = BATT[3] - 2 * FILL_INSET
        fh = max(int(full * t), 4)  # a sliver stays visible when the battery is at 0 C
        self._fill.set_pos(BATT[0] + FILL_INSET, BATT[1] + FILL_INSET + full - fh)
        self._fill.set_height(fh)
        self._fill.set_style_bg_color(color(*mix(WARM_RGB, COLD_RGB, t)), 0)

    def _update_precond_status(self, payload):
        status = super()._update_precond_status(payload)
        show(self._heat, status in (BMU_PRECOND_CHECKING_STATUS, BMU_PRECOND_ACTIVE_STATUS))
        return status
