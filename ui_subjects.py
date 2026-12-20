import lvgl as lv


class Subject:
    def __init__(self, initial_value=None):
        self._value = initial_value
        self._observers = []

    def get(self):
        return self._value

    def set(self, value):
        if value == self._value:
            return
        self._value = value
        for callback in self._observers:
            callback(value)

    def observe(self, callback, fire_immediately=True):
        self._observers.append(callback)
        if fire_immediately:
            callback(self._value)


class LabelBinding:
    def __init__(self, label, text_subject, color_subject=None):
        self._label = label
        self._text_subject = text_subject
        self._color_subject = color_subject

        self._text_subject.observe(self._on_text)
        if self._color_subject is not None:
            self._color_subject.observe(self._on_color)

    def _on_text(self, value):
        if value is None:
            self._label.set_text("")
            return
        self._label.set_text(str(value))

    def _on_color(self, value):
        if value is None:
            return
        self._label.set_style_text_color(value, 0)


def color(r, g, b):
    return lv.color_make(r, g, b)
