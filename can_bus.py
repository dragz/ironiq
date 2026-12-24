import CAN  # type: ignore[reportMissingImports]

RX_QUEUE_LENGTH = 1024


def _to_signed32(value):
    value &= 0xFFFFFFFF
    if value & 0x80000000:
        return value - 0x100000000
    return value


class CanBus:
    def __init__(self, tx_pin=17, rx_pin=21, bitrate=500000):
        self._dev = CAN(
            0,
            extframe=False,
            tx=tx_pin,
            rx=rx_pin,
            mode=CAN.NORMAL,
            bitrate=bitrate,
            auto_restart=False,
            rx_queue=RX_QUEUE_LENGTH,
        )
        self._handlers = {}
        self._any_handlers = []
        self._monitor_all_traffic = False

    @property
    def device(self):
        return self._dev

    def register_handler(self, frame_id, callback):
        callbacks = self._handlers.get(frame_id)
        if callbacks is None:
            callbacks = []
            self._handlers[frame_id] = callbacks
        callbacks.append(callback)

    def unregister_handler(self, frame_id, callback):
        callbacks = self._handlers.get(frame_id)
        if callbacks is None:
            return
        if callback in callbacks:
            callbacks.remove(callback)
        if len(callbacks) == 0:
            self._handlers.pop(frame_id)

    def register_any_handler(self, callback):
        self._any_handlers.append(callback)

    def unregister_any_handler(self, callback):
        if callback in self._any_handlers:
            self._any_handlers.remove(callback)

    def send(self, payload, frame_id):
        # Driver expects list/tuple payloads.
        return self._dev.send(list(payload), frame_id)

    def enable_all_frame_monitoring(self):
        # Keep the hardware filter open for background and active-view listeners.
        self.allow_all()
        self._monitor_all_traffic = True

    def poll(self):
        if not self._dev.any():
            return False

        frame_id, is_extended, is_rtr, payload = self._dev.recv()
        callbacks = list(self._handlers.get(frame_id, ()))
        for callback in self._any_handlers:
            if callback not in callbacks:
                callbacks.append(callback)
        for callback in callbacks:
            callback(frame_id, is_extended, is_rtr, payload)
        return True

    def set_raw_single(self, filt_id, filt_mask):
        if self._monitor_all_traffic:
            return
        raw_code = (filt_id & 0x7FF) << 21
        id_mask = (~filt_mask) & 0x7FF
        raw_mask = (id_mask << 21) | 0x001FFFFF

        # Some MicroPython/native builds reject -2147483648 when converting to a
        # machine word. For single-filter mode, low 21 code bits are don't-care,
        # so nudging bit 0 keeps filter semantics unchanged.
        if raw_code == 0x80000000:
            raw_code |= 0x00000001

        args = [_to_signed32(raw_code), _to_signed32(raw_mask)]
        try:
            self._dev.set_filters(0, CAN.FILTER_RAW_SINGLE, args)
        except TypeError:
            self._dev.set_filters(0, CAN.FILTER_RAW_SINGLE, args, False, False)

    def set_raw_dual_exact(self, id1, id2):
        self.set_raw_dual(id1, 0x7FF, id2, 0x7FF)

    def set_raw_dual(self, id1, mask1, id2, mask2):
        if self._monitor_all_traffic:
            return
        # Filter 1 compares ID bits 31..21, filter 2 bits 15..5; set mask bits are
        # don't-care, so the RTR/data bits below each ID are ignored.
        raw_code = (id1 & 0x7FF) << 21 | (id2 & 0x7FF) << 5
        raw_mask = ((~mask1) & 0x7FF) << 21 | 0x001F0000 | ((~mask2) & 0x7FF) << 5 | 0x0000001F
        args = [_to_signed32(raw_code), _to_signed32(raw_mask)]
        try:
            self._dev.set_filters(0, CAN.FILTER_RAW_DUAL, args)
        except TypeError:
            self._dev.set_filters(0, CAN.FILTER_RAW_DUAL, args, False, False)

    def allow_all(self):
        self.set_raw_single(0x000, 0x000)
