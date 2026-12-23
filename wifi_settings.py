import lvgl as lv  # type: ignore[reportMissingImports]

from module_base import ViewModule
from ui_subjects import color


class WiFiSettingsModule(ViewModule):
    title = "Wi-Fi"

    def __init__(self, can_bus, wifi_manager):
        super().__init__(can_bus)
        self._wifi = wifi_manager
        self._root = None
        self._state_label = None
        self._status_label = None
        self._setup_label = None
        self._shown_enabled = None
        self._shown_status = None

    def build_view(self, parent):
        self._root = lv.obj(parent)
        self._root.set_size(lv.pct(100), lv.pct(100))
        self._root.set_style_bg_opa(lv.OPA.TRANSP, 0)
        self._root.set_style_border_width(0, 0)
        self._root.set_style_pad_top(20, 0)
        self._root.set_style_pad_bottom(12, 0)
        self._root.set_style_pad_left(12, 0)
        self._root.set_style_pad_right(12, 0)
        self._root.set_style_pad_row(10, 0)
        self._root.set_layout(lv.LAYOUT.FLEX)
        self._root.set_flex_flow(lv.FLEX_FLOW.COLUMN)
        self._root.set_flex_align(lv.FLEX_ALIGN.CENTER, lv.FLEX_ALIGN.CENTER, lv.FLEX_ALIGN.CENTER)

        title = lv.label(self._root)
        title.set_style_text_font(lv.font_montserrat_28, 0)
        title.set_style_text_color(color(255, 255, 255), 0)
        title.set_text("Wi-Fi")

        self._state_label = lv.label(self._root)
        self._state_label.set_style_text_font(lv.font_montserrat_24, 0)
        self._state_label.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        self._state_label.set_width(lv.pct(100))

        self._status_label = lv.label(self._root)
        self._status_label.set_style_text_font(lv.font_montserrat_16, 0)
        self._status_label.set_style_text_color(color(165, 190, 215), 0)
        self._status_label.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        self._status_label.set_width(lv.pct(100))

        self._setup_label = lv.label(self._root)
        self._setup_label.set_style_text_font(lv.font_montserrat_14, 0)
        self._setup_label.set_style_text_color(color(255, 184, 77), 0)
        self._setup_label.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        self._setup_label.set_width(lv.pct(100))
        if not self._wifi.configured:
            self._setup_label.set_text("No Wi-Fi setup configured.\nAdd networks to wifi_config.py")
        else:
            self._setup_label.set_text("")

        hint = lv.label(self._root)
        hint.set_style_text_font(lv.font_montserrat_16, 0)
        hint.set_style_text_color(color(130, 150, 170), 0)
        hint.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        hint.set_width(lv.pct(100))
        hint.set_text("BOT: toggle Wi-Fi\nKEY: next module")

        self._refresh()
        self._set_visible(False)

    def _refresh(self):
        enabled = self._wifi.enabled
        if enabled != self._shown_enabled:
            self._state_label.set_text("Wi-Fi: {}".format("ON" if enabled else "OFF"))
            self._state_label.set_style_text_color(
                color(80, 235, 120) if enabled else color(165, 190, 215), 0
            )
            self._shown_enabled = enabled

        status = self._wifi.status
        if status != self._shown_status:
            self._status_label.set_text(status)
            self._shown_status = status

    def _set_visible(self, is_visible):
        self.set_view_visible(self._root, is_visible, lv.obj.FLAG.HIDDEN)

    def on_enter(self):
        self._set_visible(True)
        self._refresh()

    def on_exit(self):
        self._set_visible(False)

    def on_action(self):
        self._wifi.set_enabled(not self._wifi.enabled)
        self._refresh()

    def tick(self):
        if self._root is not None and not self._root.has_flag(lv.obj.FLAG.HIDDEN):
            self._refresh()
