import lvgl as lv

from module_base import ViewModule
from ui_subjects import Subject, LabelBinding, color
from precond import NAV_FRAME_ID


class NavDebugModule(ViewModule):
    title = "NAV"

    def __init__(self, can_bus):
        super().__init__(can_bus)
        self._root = None
        self._count = 0

        self._headline_text = Subject("NAV debug")
        self._headline_color = Subject(color(180, 200, 220))
        self._count_text = Subject("Frames: 0")
        self._count_color = Subject(color(165, 190, 215))
        self._last_text = Subject("Last payload: waiting...")
        self._last_color = Subject(color(165, 190, 215))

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

        count_label = lv.label(self._root)
        count_label.set_style_text_font(lv.font_montserrat_20, 0)
        count_label.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        count_label.set_width(lv.pct(100))

        last_label = lv.label(self._root)
        last_label.set_style_text_font(lv.font_montserrat_18, 0)
        last_label.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        last_label.set_width(lv.pct(100))

        hint = lv.label(self._root)
        hint.set_style_text_font(lv.font_montserrat_16, 0)
        hint.set_style_text_color(color(130, 150, 170), 0)
        hint.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        hint.set_width(lv.pct(100))
        hint.set_text("BOT clears counters")

        LabelBinding(headline, self._headline_text, self._headline_color)
        LabelBinding(count_label, self._count_text, self._count_color)
        LabelBinding(last_label, self._last_text, self._last_color)

        self._set_visible(False)

    def _set_visible(self, is_visible):
        self.set_view_visible(self._root, is_visible, lv.obj.FLAG.HIDDEN)

    def frame_ids(self):
        return (NAV_FRAME_ID,)

    def on_enter(self):
        self._set_visible(True)
        self._headline_text.set("NAV debug")
        self._headline_color.set(color(180, 200, 220))

    def on_exit(self):
        self._set_visible(False)

    def on_action(self):
        self._count = 0
        self._count_text.set("Frames: 0")
        self._count_color.set(color(165, 190, 215))
        self._last_text.set("Last payload: cleared")
        self._last_color.set(color(255, 184, 77))

    def on_frame(self, frame_id, is_extended, is_rtr, payload):
        if frame_id != NAV_FRAME_ID:
            return

        self._count += 1
        self._count_text.set("Frames: {}".format(self._count))
        self._count_color.set(color(80, 235, 120))

        data = list(bytes(payload))
        tail = data[-3:] if len(data) >= 3 else data
        self._last_text.set("Last payload tail: {}".format(tail))
        self._last_color.set(color(120, 200, 255))
