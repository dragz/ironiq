import time

try:
    from wifi_config import WIFI_NETWORKS  # type: ignore[reportMissingImports]
except ImportError:
    WIFI_NETWORKS = ()

try:
    from wifi_config import REMOTE_EXEC_PSK  # type: ignore[reportMissingImports]
except ImportError:
    REMOTE_EXEC_PSK = None

try:
    from wifi_config import REMOTE_EXEC_PORT  # type: ignore[reportMissingImports]
except ImportError:
    REMOTE_EXEC_PORT = 8267


CONNECT_TIMEOUT_MS = 15_000
RETRY_INTERVAL_MS = 30_000
_WIFI_NAMESPACE = "ironiq"
_WIFI_ENABLED_KEY = "wifi_enabled"
_WIFI_STATE_FILE = ".wifi_enabled"


def _ticks_ms():
    ticks_ms = getattr(time, "ticks_ms", None)
    if ticks_ms is not None:
        return ticks_ms()
    return int(time.monotonic() * 1000)


def _ticks_diff(newer, older):
    ticks_diff = getattr(time, "ticks_diff", None)
    if ticks_diff is not None:
        return ticks_diff(newer, older)
    return newer - older


def _ticks_add(ticks, delta):
    ticks_add = getattr(time, "ticks_add", None)
    if ticks_add is not None:
        return ticks_add(ticks, delta)
    return ticks + delta


def _load_enabled_preference():
    try:
        import esp32  # type: ignore[reportMissingImports]

        store = esp32.NVS(_WIFI_NAMESPACE)
        try:
            return bool(store.get_i32(_WIFI_ENABLED_KEY))
        except OSError:
            return True
    except (ImportError, AttributeError, OSError):
        try:
            with open(_WIFI_STATE_FILE, "r") as state_file:
                return state_file.read().strip() != "0"
        except OSError:
            return True


def _save_enabled_preference(enabled):
    try:
        import esp32  # type: ignore[reportMissingImports]

        store = esp32.NVS(_WIFI_NAMESPACE)
        store.set_i32(_WIFI_ENABLED_KEY, 1 if enabled else 0)
        store.commit()
        return
    except (ImportError, AttributeError, OSError):
        with open(_WIFI_STATE_FILE, "w") as state_file:
            state_file.write("1" if enabled else "0")


class WiFiManager:
    """Reconnect to configured station networks without blocking the app loop."""

    def __init__(self, networks=None):
        configured = WIFI_NETWORKS if networks is None else networks
        self._networks = tuple((ssid, password) for ssid, password in configured if ssid)
        self._enabled = _load_enabled_preference()
        self._wlan = None
        self._next_network = 0
        self._connecting = False
        self._was_connected = False
        self._attempt_started_ms = 0
        self._retry_at_ms = 0
        self._status = "Not started"
        self._remote_exec = None

    @property
    def enabled(self):
        return self._enabled

    @property
    def configured(self):
        return bool(self._networks)

    @property
    def status(self):
        if not self.configured:
            return "No Wi-Fi setup configured"
        if not self._enabled:
            return "Wi-Fi is off"
        return self._status

    def set_enabled(self, enabled):
        enabled = bool(enabled)
        if enabled == self._enabled:
            return

        self._enabled = enabled
        _save_enabled_preference(enabled)
        if not enabled:
            self._stop_remote_exec()
            self._connecting = False
            self._was_connected = False
            self._status = "Wi-Fi is off"
            if self._wlan is not None:
                try:
                    self._wlan.disconnect()
                except Exception:
                    pass
                self._wlan.active(False)
            return

        if self._wlan is not None:
            self._wlan.active(True)
            self._next_network = 0
            self._retry_at_ms = 0
            self._connect_next(_ticks_ms())
        else:
            self.start()

    def start(self):
        if not self._enabled:
            self._status = "Wi-Fi is off"
            return
        if not self._networks:
            print("Wi-Fi not configured; add networks to wifi_config.py")
            self._status = "No Wi-Fi setup configured"
            return

        try:
            import network  # type: ignore[reportMissingImports]
        except ImportError:
            print("Wi-Fi is unavailable on this platform")
            self._status = "Wi-Fi unavailable on this platform"
            return

        self._wlan = network.WLAN(network.STA_IF)
        self._wlan.active(True)
        self._status = "Connecting..."
        self._connect_next(_ticks_ms())

    def tick(self):
        if not self._enabled or self._wlan is None:
            return

        now = _ticks_ms()
        if self._wlan.isconnected():
            if not self._was_connected:
                print("Wi-Fi connected:", self._wlan.ifconfig()[0])
                self._start_remote_exec()
            self._status = "Connected: {}".format(self._wlan.ifconfig()[0])
            self._was_connected = True
            self._connecting = False
            self._next_network = 0
            if self._remote_exec is not None:
                try:
                    self._remote_exec.tick()
                except Exception as exc:
                    print("Remote execution stopped:", exc)
                    self._stop_remote_exec()
            return

        if self._was_connected:
            self._stop_remote_exec()
            print("Wi-Fi connection lost; reconnecting")
            self._status = "Connection lost; reconnecting..."
            self._was_connected = False
            self._connecting = False
            self._next_network = 0

        if self._connecting:
            if _ticks_diff(now, self._attempt_started_ms) < CONNECT_TIMEOUT_MS:
                return
            print("Wi-Fi connection timed out")
            self._status = "Connecting to next network..."
            self._connecting = False
            try:
                self._wlan.disconnect()
            except Exception:
                pass
            self._connect_next(now)
        elif _ticks_diff(now, self._retry_at_ms) >= 0:
            self._next_network = 0
            self._connect_next(now)

    def _start_remote_exec(self):
        if REMOTE_EXEC_PSK is None:
            return
        try:
            from remote_exec import RemoteExecService

            service = RemoteExecService(REMOTE_EXEC_PSK, REMOTE_EXEC_PORT)
            service.start()
            self._remote_exec = service
        except Exception as exc:
            print("Remote execution unavailable:", exc)

    def _stop_remote_exec(self):
        if self._remote_exec is not None:
            self._remote_exec.stop()
            self._remote_exec = None

    def _connect_next(self, now):
        while self._next_network < len(self._networks):
            ssid, password = self._networks[self._next_network]
            self._next_network += 1
            try:
                self._wlan.connect(ssid, password)
            except Exception as exc:
                print("Wi-Fi connect failed for {}: {}".format(ssid, exc))
                continue

            print("Connecting to approved Wi-Fi network:", ssid)
            self._status = "Connecting: {}".format(ssid)
            self._attempt_started_ms = now
            self._connecting = True
            return

        print("No approved Wi-Fi network connected; retrying shortly")
        self._status = "No network connected; retrying"
        self._retry_at_ms = _ticks_add(now, RETRY_INTERVAL_MS)