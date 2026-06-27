import lvgl as lv

from module_base import ViewModule
from ui_subjects import Subject, LabelBinding, color

FRONT_SEAT_WARMER_STATES = {0x46: "H", 0x3E: "M", 0x36: "L", 0x16: "Off"}
REAR_SEAT_WARMER_STATES = {0x41: "H", 0x31: "L", 0x11: "Off"}
STEERING_WHEEL_WARMER_STATES = {0x1: "On", 0x0: "Off"}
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

# Hardware filter config for single ID + bitmap mode.
# This can pass a frame-ID range to reduce bus load.
HEATER_FILTER_FRAME_ID = 0x400
HEATER_FILTER_BITMAP = 0x700

COLOR_HEADLINE = color(180, 200, 220)
COLOR_LABEL_DEFAULT = color(165, 190, 215)
COLOR_TITLE = color(255, 255, 255)
COLOR_HINT = color(130, 150, 170)

COLOR_STATE_HIGH = color(255, 96, 96)
COLOR_STATE_MEDIUM = color(255, 170, 64)
COLOR_STATE_LOW = color(255, 220, 96)
COLOR_STATE_ON = color(120, 200, 255)
COLOR_STATE_OFF = color(120, 130, 140)


class SeatAndSteeringWheelWarmerModule(ViewModule):
    title = "Heaters"

    def __init__(self, can_bus):
        super().__init__(can_bus)
        self._root = None

        self._headline_text = Subject("Heaters")
        self._headline_color = Subject(COLOR_HEADLINE)

        self._front_left_text = Subject("FL: N/A")
        self._front_right_text = Subject("FR: N/A")
        self._rear_left_text = Subject("RL: N/A")
        self._rear_right_text = Subject("RR: N/A")
        self._steering_text = Subject("SW: N/A")

        self._front_left_color = Subject(COLOR_LABEL_DEFAULT)
        self._front_right_color = Subject(COLOR_LABEL_DEFAULT)
        self._rear_left_color = Subject(COLOR_LABEL_DEFAULT)
        self._rear_right_color = Subject(COLOR_LABEL_DEFAULT)
        self._steering_color = Subject(COLOR_LABEL_DEFAULT)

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
        title.set_style_text_color(COLOR_TITLE, 0)
        title.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        title.set_width(lv.pct(100))
        title.set_text("IRONIQ")

        headline = lv.label(self._root)
        headline.set_style_text_font(lv.font_montserrat_20, 0)
        headline.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        headline.set_width(lv.pct(100))

        front_left_label = lv.label(self._root)
        front_left_label.set_style_text_font(lv.font_montserrat_18, 0)
        front_left_label.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        front_left_label.set_width(lv.pct(100))

        front_right_label = lv.label(self._root)
        front_right_label.set_style_text_font(lv.font_montserrat_18, 0)
        front_right_label.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        front_right_label.set_width(lv.pct(100))

        rear_left_label = lv.label(self._root)
        rear_left_label.set_style_text_font(lv.font_montserrat_18, 0)
        rear_left_label.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        rear_left_label.set_width(lv.pct(100))

        rear_right_label = lv.label(self._root)
        rear_right_label.set_style_text_font(lv.font_montserrat_18, 0)
        rear_right_label.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        rear_right_label.set_width(lv.pct(100))

        steering_label = lv.label(self._root)
        steering_label.set_style_text_font(lv.font_montserrat_18, 0)
        steering_label.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        steering_label.set_width(lv.pct(100))

        hint = lv.label(self._root)
        hint.set_style_text_font(lv.font_montserrat_14, 0)
        hint.set_style_text_color(COLOR_HINT, 0)
        hint.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
        hint.set_width(lv.pct(100))
        hint.set_text("Fill frame IDs/indexes in seat_and_steering_wheel_warmer.py")

        LabelBinding(headline, self._headline_text, self._headline_color)
        LabelBinding(front_left_label, self._front_left_text, self._front_left_color)
        LabelBinding(front_right_label, self._front_right_text, self._front_right_color)
        LabelBinding(rear_left_label, self._rear_left_text, self._rear_left_color)
        LabelBinding(rear_right_label, self._rear_right_text, self._rear_right_color)
        LabelBinding(steering_label, self._steering_text, self._steering_color)

        self._set_visible(False)

    def _set_visible(self, is_visible):
        self.set_view_visible(self._root, is_visible, lv.obj.FLAG.HIDDEN)

    def frame_ids(self):
        ids = (
            FRONT_LEFT_SEAT_WARMER['frame_id'],
            FRONT_RIGHT_SEAT_WARMER['frame_id'],
            REAR_LEFT_SEAT_WARMER['frame_id'],
            REAR_RIGHT_SEAT_WARMER['frame_id'],
            STEERING_WHEEL_WARMER['frame_id'],
        )
        return tuple(dict.fromkeys(frame_id for frame_id in ids if frame_id is not None))

    def hardware_filter(self):
        return ("single", HEATER_FILTER_FRAME_ID, HEATER_FILTER_BITMAP)

    def on_enter(self):
        self._set_visible(True)
        default_color = COLOR_LABEL_DEFAULT
        self._front_left_color.set(default_color)
        self._front_right_color.set(default_color)
        self._rear_left_color.set(default_color)
        self._rear_right_color.set(default_color)
        self._steering_color.set(default_color)

    def on_exit(self):
        self._set_visible(False)

    def on_action(self):
        pass

    def on_frame(self, frame_id, is_extended, is_rtr, payload):
        if not self._is_target_frame(frame_id):
            return

        data = list(bytes(payload))

        front_left = self._extract_state(
            frame_id,
            data,
            FRONT_LEFT_SEAT_WARMER,
        )
        front_right = self._extract_state(
            frame_id,
            data,
            FRONT_RIGHT_SEAT_WARMER,
        )
        rear_left = self._extract_state(
            frame_id,
            data,
            REAR_LEFT_SEAT_WARMER,
        )
        rear_right = self._extract_state(
            frame_id,
            data,
            REAR_RIGHT_SEAT_WARMER,
        )
        steering = self._extract_state(
            frame_id,
            data,
            STEERING_WHEEL_WARMER,
        )

        if front_left is not None:
            self._front_left_text.set("Front left: {}".format(front_left))
            self._front_left_color.set(self._state_color_for(front_left))
        if front_right is not None:
            self._front_right_text.set("Front right: {}".format(front_right))
            self._front_right_color.set(self._state_color_for(front_right))
        if rear_left is not None:
            self._rear_left_text.set("Rear left: {}".format(rear_left))
            self._rear_left_color.set(self._state_color_for(rear_left))
        if rear_right is not None:
            self._rear_right_text.set("Rear right: {}".format(rear_right))
            self._rear_right_color.set(self._state_color_for(rear_right))
        if steering is not None:
            self._steering_text.set("Steering wheel: {}".format(steering))
            self._steering_color.set(self._state_color_for(steering))

    def _extract_state(self, incoming_frame_id, data, warmer_config):
        frame_id = warmer_config['frame_id']
        byte_index = warmer_config['byte_index']
        if frame_id is None or byte_index is None:
            return None
        if incoming_frame_id != frame_id:
            return None
        if byte_index < 0 or byte_index >= len(data):
            return None
        raw_value = data[byte_index]
        state_map = warmer_config.get('states', {})
        return state_map.get(raw_value, "0x{:02X}".format(raw_value))

    def _is_target_frame(self, frame_id):
        return frame_id in (
            FRONT_LEFT_SEAT_WARMER['frame_id'],
            FRONT_RIGHT_SEAT_WARMER['frame_id'],
            REAR_LEFT_SEAT_WARMER['frame_id'],
            REAR_RIGHT_SEAT_WARMER['frame_id'],
            STEERING_WHEEL_WARMER['frame_id'],
        )

    def _state_color_for(self, state):
        state_name = str(state).strip().lower()
        if state_name == "h":
            return COLOR_STATE_HIGH
        if state_name == "m":
            return COLOR_STATE_MEDIUM
        if state_name == "l":
            return COLOR_STATE_LOW
        if state_name == "on":
            return COLOR_STATE_ON
        if state_name == "off":
            return COLOR_STATE_OFF
        return COLOR_LABEL_DEFAULT

    def tick(self):
        pass
