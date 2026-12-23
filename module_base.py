class ViewModule:
    title = "Module"

    def __init__(self, can_bus):
        self._can = can_bus

    def build_view(self, parent):
        raise NotImplementedError()

    def frame_ids(self):
        return ()

    def background_frame_ids(self):
        # Passive listeners remain registered while another view is active.
        return ()

    def hardware_filter(self):
        # Return one of:
        #   ("dual", frame_id_1, frame_id_2)
        #   ("single", filter_frame_id, filter_bitmap)
        # Return None to use automatic behavior based on frame_ids().
        return None

    def use_software_filter(self):
        spec = self.hardware_filter()
        if spec is None:
            return False
        return len(spec) > 0 and spec[0] == "single"

    def configure_filter(self, can_bus):
        spec = self.hardware_filter()
        if spec is not None:
            mode = spec[0]
            if mode == "dual":
                can_bus.set_raw_dual_exact(spec[1], spec[2])
                return
            if mode == "single":
                can_bus.set_raw_single(spec[1], spec[2])
                return
            raise ValueError("Unsupported hardware filter mode: {}".format(mode))

        ids = tuple(self.frame_ids())
        ids = tuple(dict.fromkeys(ids))
        if len(ids) == 0:
            can_bus.allow_all()
            return
        if len(ids) == 1:
            can_bus.set_raw_single(ids[0], 0x7FF)
            return
        if len(ids) == 2:
            can_bus.set_raw_dual_exact(ids[0], ids[1])
            return

        # Current TWAI helper exposes one hardware bank; when more than two IDs
        # are needed, avoid dropping IDs by opening the filter.
        can_bus.allow_all()

    def set_view_visible(self, view, is_visible, hidden_flag):
        if view is None:
            return
        if is_visible:
            clear_flag = getattr(view, "clear_flag", None)
            if clear_flag is not None:
                clear_flag(hidden_flag)
                return
            remove_flag = getattr(view, "remove_flag", None)
            if remove_flag is not None:
                remove_flag(hidden_flag)
                return
            raise AttributeError("LVGL view object has no clear_flag/remove_flag method")
        view.add_flag(hidden_flag)

    def on_enter(self):
        pass

    def on_exit(self):
        pass

    def on_action(self):
        pass

    def on_frame(self, frame_id, is_extended, is_rtr, payload):
        pass

    def on_background_frame(self, frame_id, is_extended, is_rtr, payload):
        pass

    def tick(self):
        pass
