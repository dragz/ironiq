import lvgl as lv

from ui_subjects import Subject, LabelBinding, color
from precond import BMU_FRAME_ID, BAT_TEMP_FRAME_ID, PrecondModule
from module_base import ViewModule


class CanMonitorModule(ViewModule):
    title = "Monitor"

    def __init__(self, can_bus):
        super().__init__(can_bus)
        self._root = None

        self._subtitle_text = Subject("CAN monitor")
        self._subtitle_color = Subject(color(180, 200, 220))
        self._bmu_text = Subject("BMU: waiting...")
        self._bmu_color = Subject(color(165, 190, 215))
        self._temp_text = Subject("BAT: waiting...")
        self._temp_color = Subject(color(165, 190, 215))

    def build_view(self, parent):
        self._root = lv.obj(parent)
        self._root.set_size(lv.pct(100), lv.pct(100))
        self._root.set_style_bg_opa(lv.OPA.TRANSP, 0)
        self._root.set_style_border_width(0, 0)
        self._root.set_style_pad_top(4, 0)
        self._root.set_style_pad_bottom(8, 0)
        self._root.set_style_pad_left(10, 0)
        self._root.set_style_pad_right(10, 0)
        self._root.set_style_pad_row(6, 0)
        self._root.set_layout(lv.LAYOUT.FLEX)
        self._root.set_flex_flow(lv.FLEX_FLOW.COLUMN)
        self._root.set_flex_align(lv.FLEX_ALIGN.START, lv.FLEX_ALIGN.CENTER, lv.FLEX_ALIGN.CENTER)

        title = lv.label(self._root)
        title.set_style_text_font(lv.font_montserrat_28, 0)
        title.set_style_text_color(color(255, 255, 255), 0)
        title.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        title.set_width(lv.pct(100))
        title.set_text("IRONIQ")

        subtitle = lv.label(self._root)
        subtitle.set_style_text_font(lv.font_montserrat_20, 0)
        subtitle.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        subtitle.set_width(lv.pct(100))

        bmu_label = lv.label(self._root)
        bmu_label.set_style_text_font(lv.font_montserrat_20, 0)
        bmu_label.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        bmu_label.set_width(lv.pct(100))

        temp_label = lv.label(self._root)
        temp_label.set_style_text_font(lv.font_montserrat_20, 0)
        temp_label.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        temp_label.set_width(lv.pct(100))

        hint = lv.label(self._root)
        hint.set_style_text_font(lv.font_montserrat_16, 0)
        hint.set_style_text_color(color(130, 150, 170), 0)
        hint.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        hint.set_width(lv.pct(100))
        hint.set_text("Press KEY to switch view")

        LabelBinding(subtitle, self._subtitle_text, self._subtitle_color)
        LabelBinding(bmu_label, self._bmu_text, self._bmu_color)
        LabelBinding(temp_label, self._temp_text, self._temp_color)

        self._set_visible(False)

    def _set_visible(self, is_visible):
        self.set_view_visible(self._root, is_visible, lv.obj.FLAG.HIDDEN)

    def on_enter(self):
        self._set_visible(True)
        self._subtitle_text.set("CAN monitor")
        self._subtitle_color.set(color(180, 200, 220))

    def on_exit(self):
        self._set_visible(False)

    def frame_ids(self):
        return (BMU_FRAME_ID, BAT_TEMP_FRAME_ID)

    def on_action(self):
        self._subtitle_text.set("Action: BOT pressed")
        self._subtitle_color.set(color(255, 184, 77))

    def tick(self):
        pass

    def on_frame(self, frame_id, is_extended, is_rtr, payload):
        if frame_id == BMU_FRAME_ID:
            if len(payload) > 1:
                self._bmu_text.set("BMU status byte: 0x{:02X}".format(payload[1]))
                self._bmu_color.set(color(120, 200, 255))
            else:
                self._bmu_text.set("BMU frame too short")
                self._bmu_color.set(color(255, 96, 96))
            return

        if frame_id == BAT_TEMP_FRAME_ID:
            if len(payload) > 1:
                self._temp_text.set("BAT {}C / {}C".format(
                    PrecondModule._signed_byte(payload[0]), PrecondModule._signed_byte(payload[1])))
                self._temp_color.set(color(80, 235, 120))
            else:
                self._temp_text.set("BAT frame too short")
                self._temp_color.set(color(255, 96, 96))
