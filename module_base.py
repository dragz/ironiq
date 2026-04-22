class ViewModule:
    title = "Module"

    def __init__(self, can_bus):
        self._can = can_bus

    def build_view(self, parent):
        raise NotImplementedError()

    def frame_ids(self):
        return ()

    def configure_filter(self, can_bus):
        ids = tuple(self.frame_ids())
        if len(ids) == 0:
            can_bus.allow_all()
            return
        if len(ids) == 1:
            can_bus.set_raw_single(ids[0], 0x7FF)
            return
        can_bus.set_raw_dual_exact(ids[0], ids[1])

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

    def tick(self):
        pass
