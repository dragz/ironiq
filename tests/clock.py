from micropython import const
import lcd_bus
import lvgl as lv
import time
import wifi_config

NTP_HOST = "pool.ntp.org"
UTC_OFFSET = 3600  # seconds offset from UTC, e.g. 3600 for UTC+1

_WIDTH = const(320)
_HEIGHT = const(170)

# ---------------------------------------------------------------------------
# Display init — ESP32 (s3lcd_lvgl) or Unix SDL2
# ---------------------------------------------------------------------------
try:
    import s3lcd_lvgl
    disp = s3lcd_lvgl.init(rotation=1)
    _sdl = False
except ImportError:
    bus = lcd_bus.SDLBus(flags=0)
    buf1 = bus.allocate_framebuffer(_WIDTH * _HEIGHT * 3, 0)
    import sdl_display
    display = sdl_display.SDLDisplay(
        data_bus=bus,
        display_width=_WIDTH,
        display_height=_HEIGHT,
        frame_buffer1=buf1,
        color_space=lv.COLOR_FORMAT.RGB888
    )
    display.init()
    import sdl_pointer
    mouse = sdl_pointer.SDLPointer()
    _sdl = True

import task_handler
th = task_handler.TaskHandler(duration=5)

# ---------------------------------------------------------------------------
# WiFi + NTP (ESP32 only)
# ---------------------------------------------------------------------------
def connect_wifi(ssid, password, timeout_ms=15000):
    import network
    sta = network.WLAN(network.STA_IF)
    sta.active(True)
    if sta.isconnected():
        return True
    print(f"Connecting to {ssid} ...")
    sta.connect(ssid, password)
    deadline = time.ticks_add(time.ticks_ms(), timeout_ms)
    while not sta.isconnected():
        if time.ticks_diff(deadline, time.ticks_ms()) <= 0:
            print("WiFi timeout!")
            return False
        time.sleep_ms(200)
    print("WiFi connected:", sta.ifconfig()[0])
    return True

def sync_ntp():
    import ntptime
    ntptime.host = NTP_HOST
    try:
        ntptime.settime()
        print("NTP sync OK")
    except Exception as e:
        print("NTP sync failed:", e)

if not _sdl:
    if connect_wifi(wifi_config.WIFI_SSID, wifi_config.WIFI_PASSWORD):
        sync_ntp()
else:
    UTC_OFFSET = 0 # System clock is already in local time, so no offset needed    
# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------
scr = lv.screen_active()
scr.set_style_bg_color(lv.color_make(0, 0, 0), 0)

time_label = lv.label(scr)
time_label.set_style_text_font(lv.font_montserrat_24, 0)
time_label.set_style_text_color(lv.color_make(255, 255, 255), 0)
time_label.align(lv.ALIGN.CENTER, 0, -10)

date_label = lv.label(scr)
date_label.set_style_text_font(lv.font_montserrat_24, 0)
date_label.set_style_text_color(lv.color_make(180, 180, 180), 0)
date_label.align(lv.ALIGN.CENTER, 0, 40)

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

def update_clock():
    t = time.localtime(time.time() + UTC_OFFSET)
    hh, mm, ss = t[3], t[4], t[5]
    yy, mo, dd, wd = t[0], t[1], t[2], t[6]
    time_label.set_text(f"{hh:02d}:{mm:02d}:{ss:02d}")
    date_label.set_text(f"{DAYS[wd]}  {dd:02d} {MONTHS[mo-1]} {yy}")

# ---------------------------------------------------------------------------
# Main loop — TaskHandler drives LVGL ticks in the background
# ---------------------------------------------------------------------------
last_sec = -1
while True:
    t = time.localtime(time.time() + UTC_OFFSET)
    sec = t[5]
    if sec != last_sec:
        update_clock()
        last_sec = sec
    time.sleep_ms(100)
