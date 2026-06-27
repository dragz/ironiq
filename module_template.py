import lvgl as lv

from module_base import ViewModule
from ui_subjects import Subject, LabelBinding, color


class TemplateModule(ViewModule):
    title = "Template"

    def __init__(self, can_bus):
        super().__init__(can_bus)
        self._root = None

        self._headline_text = Subject("Template view")
        self._headline_color = Subject(color(180, 200, 220))
        self._status_text = Subject("Waiting...")
        self._status_color = Subject(color(165, 190, 215))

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

        headline = lv.label(self._root)
        headline.set_style_text_font(lv.font_montserrat_20, 0)
        headline.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        headline.set_width(lv.pct(100))

        status_label = lv.label(self._root)
        status_label.set_style_text_font(lv.font_montserrat_20, 0)
        status_label.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        status_label.set_width(lv.pct(100))

        hint = lv.label(self._root)
        hint.set_style_text_font(lv.font_montserrat_16, 0)
        hint.set_style_text_color(color(130, 150, 170), 0)
        hint.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        hint.set_width(lv.pct(100))
        hint.set_text("Customize this module")

        LabelBinding(headline, self._headline_text, self._headline_color)
        LabelBinding(status_label, self._status_text, self._status_color)

        self._set_visible(False)

    def _set_visible(self, is_visible):
        self.set_view_visible(self._root, is_visible, lv.obj.FLAG.HIDDEN)

    def frame_ids(self):
        # Replace with the CAN frame IDs this module needs.
        # Example: return (0x123, 0x456)
        return ()

    # Optional: choose explicit hardware filter mode.
    # def hardware_filter(self):
    #     return ("dual", 0x123, 0x456)
    #
    # def hardware_filter(self):
    #     # With "single", the module receives all hardware-matched frames and
    #     # should filter to the desired IDs in on_frame().
    #     return ("single", 0x400, 0x700)

    # Optional: override when you need custom filter logic beyond default behavior.
    # def configure_filter(self, can_bus):
    #     can_bus.set_raw_single(0x123, 0x7FF)

    def on_enter(self):
        self._set_visible(True)
        self._headline_text.set("Template view")
        self._headline_color.set(color(180, 200, 220))
        self._status_text.set("Ready")
        self._status_color.set(color(165, 190, 215))

    def on_exit(self):
        self._set_visible(False)

    def on_action(self):
        self._status_text.set("BOT pressed")
        self._status_color.set(color(255, 184, 77))

    def on_frame(self, frame_id, is_extended, is_rtr, payload):
        self._status_text.set("Frame 0x{:03X}, {} bytes".format(frame_id, len(payload)))
        self._status_color.set(color(120, 200, 255))

    def tick(self):
        pass
