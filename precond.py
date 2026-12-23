import time
import lvgl as lv

from ui_subjects import Subject, LabelBinding, color
from module_base import ViewModule


TOGGLE_PRECOND_FRAME_ID = 0x0C7
START_PRECOND_PAYLOAD = list(bytes.fromhex("FF00004003000000"))
STOP_PRECOND_PAYLOAD = list(bytes.fromhex("FF00000000000000"))

NAV_FRAME_ID = 0x4ED
NAV_SPOOF_PAYLOAD = b"\x10\xA0\x00"

BMU_FRAME_ID = 0x2AD
BMU_STATUS_INDEX = 1
BMU_PRECOND_INACTIVE_STATUS = 0x01
BMU_PRECOND_CHECKING_STATUS = 0x05
BMU_PRECOND_ACTIVE_STATUS = 0x15

BAT_TEMP_FRAME_ID = 0x152
BAT_TEMP_COLDEST_CELL_INDEX = 0
BAT_TEMP_HOTTEST_CELL_INDEX = 1
BAT_TARGET_TEMP_C = 21
BAT_HEATING_RATE = 15 / 45


class PrecondModule(ViewModule):
    title = "Precond"

    def __init__(self, can_bus):
        super().__init__(can_bus)
        self._root = None

        self._command_text = Subject("Ready")
        self._command_color = Subject(color(210, 220, 235))
        self._temp_text = Subject("Waiting...")
        self._temp_color = Subject(color(165, 190, 215))
        self._eta_text = Subject("Waiting...")
        self._eta_color = Subject(color(165, 190, 215))
        self._bmu_text = Subject("Waiting...")
        self._bmu_color = Subject(color(165, 190, 215))

        self._precond_starting = False
        self._bmu_status = None
        self._active = False
        self._last_temp_pair = None

        self._filter_temp_mode = False
        self._filter_switch_seconds = 5
        self._last_filter_switch = time.time()

    def build_view(self, parent):
        self._root = lv.obj(parent)
        self._root.set_size(lv.pct(100), lv.pct(100))
        self._root.set_style_bg_opa(lv.OPA.TRANSP, 0)
        self._root.set_style_border_width(0, 0)
        self._root.set_style_pad_top(4, 0)
        self._root.set_style_pad_bottom(8, 0)
        self._root.set_style_pad_left(10, 0)
        self._root.set_style_pad_right(10, 0)
        self._root.set_style_pad_row(4, 0)
        self._root.set_layout(lv.LAYOUT.FLEX)
        self._root.set_flex_flow(lv.FLEX_FLOW.COLUMN)
        self._root.set_flex_align(lv.FLEX_ALIGN.START, lv.FLEX_ALIGN.CENTER, lv.FLEX_ALIGN.CENTER)

        title_label = lv.label(self._root)
        title_label.set_style_text_font(lv.font_montserrat_28, 0)
        title_label.set_style_text_color(color(255, 255, 255), 0)
        title_label.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        title_label.set_width(lv.pct(100))
        title_label.set_text("IRONIQ")

        command_title = lv.label(self._root)
        command_title.set_style_text_font(lv.font_montserrat_16, 0)
        command_title.set_style_text_color(color(130, 150, 170), 0)
        command_title.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        command_title.set_width(lv.pct(100))
        command_title.set_text("Command")

        command_label = lv.label(self._root)
        command_label.set_style_text_font(lv.font_montserrat_24, 0)
        command_label.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        command_label.set_width(lv.pct(100))

        temp_title = lv.label(self._root)
        temp_title.set_style_text_font(lv.font_montserrat_20, 0)
        temp_title.set_style_text_color(color(130, 150, 170), 0)
        temp_title.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        temp_title.set_width(lv.pct(100))
        temp_title.set_text("Bat temp")

        temp_label = lv.label(self._root)
        temp_label.set_style_text_font(lv.font_montserrat_20, 0)
        temp_label.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        temp_label.set_width(lv.pct(100))

        temp_eta_label = lv.label(self._root)
        temp_eta_label.set_style_text_font(lv.font_montserrat_20, 0)
        temp_eta_label.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        temp_eta_label.set_width(lv.pct(100))

        bmu_title = lv.label(self._root)
        bmu_title.set_style_text_font(lv.font_montserrat_16, 0)
        bmu_title.set_style_text_color(color(130, 150, 170), 0)
        bmu_title.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        bmu_title.set_width(lv.pct(100))
        bmu_title.set_text("BMU status")

        bmu_label = lv.label(self._root)
        bmu_label.set_style_text_font(lv.font_montserrat_20, 0)
        bmu_label.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        bmu_label.set_width(lv.pct(100))

        LabelBinding(command_label, self._command_text, self._command_color)
        LabelBinding(temp_label, self._temp_text, self._temp_color)
        LabelBinding(temp_eta_label, self._eta_text, self._eta_color)
        LabelBinding(bmu_label, self._bmu_text, self._bmu_color)

        self._set_visible(False)

    def _set_visible(self, is_visible):
        self.set_view_visible(self._root, is_visible, lv.obj.FLAG.HIDDEN)

    def on_enter(self):
        self._active = True
        self._set_visible(True)
        self._filter_temp_mode = False
        self._filter_switch_seconds = 5
        self._last_filter_switch = time.time()
        self._command_text.set("Start precond, press B")
        self._command_color.set(color(210, 220, 235))

    def on_exit(self):
        self._active = False
        self._set_visible(False)

    def frame_ids(self):
        return (BMU_FRAME_ID, NAV_FRAME_ID, BAT_TEMP_FRAME_ID)

    def background_frame_ids(self):
        return (BAT_TEMP_FRAME_ID,)

    def on_background_frame(self, frame_id, is_extended, is_rtr, payload):
        # The active handler already processes these frames. While inactive,
        # only update temperature; never alter filters or send CAN messages.
        if self._active or is_extended or is_rtr or len(payload) < 2:
            return
        if (payload[0], payload[1]) != self._last_temp_pair:
            self._update_battery_temp(payload)

    def hardware_filter(self):
        return ("dual", BMU_FRAME_ID, NAV_FRAME_ID)

    def on_action(self):
        if self._bmu_requests_stop(self._bmu_status):
            self._send_toggle(
                STOP_PRECOND_PAYLOAD,
                "Sending STOP",
                "STOP sent",
            )
            self._precond_starting = False
            print("BOT button pressed stopping precond")
        else:
            self._precond_starting = True
            self._send_toggle(
                START_PRECOND_PAYLOAD,
                "Sending START",
                "START sent",
            )
            print("BOT button pressed starting precond")

    def tick(self):
        if time.time() - self._last_filter_switch <= self._filter_switch_seconds:
            return

        if self._filter_temp_mode:
            self._filter_bmu()
            self._filter_temp_mode = False
            self._filter_switch_seconds = 5
            print("Using dual CAN filter for BMU and NAV frames")
        else:
            self._filter_temp()
            self._filter_temp_mode = True
            self._filter_switch_seconds = 1
            print("Switched CAN filter to listen for battery temperature frames")
        self._last_filter_switch = time.time()

    def _filter_bmu(self):
        self._can.set_raw_dual_exact(BMU_FRAME_ID, NAV_FRAME_ID)

    def _filter_temp(self):
        self._can.set_raw_single(BAT_TEMP_FRAME_ID, 0x7FF)

    def _send_toggle(self, payload, pending_text, sent_text):
        self._command_text.set(pending_text)
        self._command_color.set(color(255, 184, 77))

        send_status = None
        for _ in range(3):
            send_status = self._can.send(payload, TOGGLE_PRECOND_FRAME_ID)
            time.sleep_ms(20)

        if self._send_ok(send_status):
            self._command_text.set(sent_text)
            self._command_color.set(color(120, 200, 255))
            print("Precond toggle message sent successfully")
        else:
            self._command_text.set("Command send failed")
            self._command_color.set(color(255, 96, 96))
            print("Precond toggle send failed with status:", send_status)

    def on_frame(self, frame_id, is_extended, is_rtr, payload):
        if frame_id == BMU_FRAME_ID:
            self._bmu_status = self._update_precond_status(payload)
            if self._bmu_requests_stop(self._bmu_status):
                self._command_text.set("Press B to stop precond")
                self._command_color.set(color(210, 220, 235))
            return

        if frame_id == NAV_FRAME_ID and self._precond_starting and self._bmu_is_not_active(self._bmu_status):
            spoof_payload = bytearray(payload)
            while len(spoof_payload) < 3:
                spoof_payload.append(0x00)
            spoof_payload[-3:] = bytearray(NAV_SPOOF_PAYLOAD)
            self._can.send(list(spoof_payload), NAV_FRAME_ID)
            print("Sent spoofed NAV message to maintain precond")
            return

        if frame_id == BAT_TEMP_FRAME_ID:
            if len(payload) < 2 or (payload[0], payload[1]) != self._last_temp_pair:
                self._update_battery_temp(payload)
            self._filter_bmu()
            self._filter_temp_mode = False
            self._filter_switch_seconds = 5
            self._last_filter_switch = time.time()

    def _update_precond_status(self, payload):
        if len(payload) < BMU_STATUS_INDEX + 1:
            print("Received BMU message with insufficient length:", list(bytes(payload)))
            return None

        status_byte = payload[BMU_STATUS_INDEX]
        if status_byte == BMU_PRECOND_INACTIVE_STATUS:
            self._bmu_text.set("Precond not active")
            self._bmu_color.set(color(165, 190, 215))
        elif status_byte == BMU_PRECOND_CHECKING_STATUS:
            self._bmu_text.set("Checking")
            self._bmu_color.set(color(80, 205, 255))
        elif status_byte == BMU_PRECOND_ACTIVE_STATUS:
            self._bmu_text.set("Active")
            self._bmu_color.set(color(80, 235, 120))
        else:
            self._bmu_text.set("Unknown")
            self._bmu_color.set(color(255, 150, 90))
            if status_byte != self._bmu_status:
                print("Received BMU message with unknown precond status: 0x{:02X}".format(status_byte))
        return status_byte

    def _update_battery_temp(self, payload):
        if len(payload) < 2:
            print("Received battery temperature message with insufficient length:", list(bytes(payload)))
            return

        self._last_temp_pair = (payload[0], payload[1])
        coldest_cell_temp = payload[BAT_TEMP_COLDEST_CELL_INDEX]
        hottest_cell_temp = payload[BAT_TEMP_HOTTEST_CELL_INDEX]
        coldest_cell_temp = self._signed_byte(coldest_cell_temp)
        hottest_cell_temp = self._signed_byte(hottest_cell_temp)
        self._temp_text.set("{}/{}°C".format(coldest_cell_temp, hottest_cell_temp))
        self._temp_color.set(color(255, 184, 77))

        if coldest_cell_temp >= BAT_TARGET_TEMP_C:
            self._eta_text.set("At or above {}C".format(BAT_TARGET_TEMP_C))
            self._eta_color.set(color(80, 235, 120))
        else:
            minutes_to_target = int((BAT_TARGET_TEMP_C - coldest_cell_temp) / BAT_HEATING_RATE + 0.5)
            self._eta_text.set("~{} min to {}C".format(minutes_to_target, BAT_TARGET_TEMP_C))
            self._eta_color.set(color(165, 190, 215))

        print(
            "Battery temperatures - Coldest cell: {}C, Hottest cell: {}C".format(
                coldest_cell_temp,
                hottest_cell_temp,
            )
        )

    @staticmethod
    def _signed_byte(value):
        return value - 256 if value >= 128 else value

    @staticmethod
    def _send_ok(status):
        return status is None or status is True or status == 0

    @staticmethod
    def _bmu_requests_stop(status_byte):
        return status_byte in (BMU_PRECOND_CHECKING_STATUS, BMU_PRECOND_ACTIVE_STATUS)

    @staticmethod
    def _bmu_is_not_active(status_byte):
        return status_byte not in (BMU_PRECOND_CHECKING_STATUS, BMU_PRECOND_ACTIVE_STATUS)
