# IRONIQ ESP32 Preconditioning Helper

Small MicroPython app for ESP32 that talks to the Hyundai/Kia EV M-CAN bus and helps trigger battery preconditioning.

## What it does
- Sends the preconditioning toggle frame when the BOT button is pressed.
- Supports multiple LVGL views and switches active view using the KEY button.
- Allows each module to own its CAN listeners and filter strategy.

## Hardware and software
- ESP32 board running MicroPython.
- CAN transceiver (for example TJA1050) connected to the ESP32 CAN pins.
- `micropython-esp32-twai` driver available as `import CAN`.
- Display stack used by this project (`lvgl`, `s3lcd_lvgl`, and related board libs).

## Run
1. Copy project files to the device.
2. Ensure `main.py` imports `app.main` and calls it.
3. Reboot the board.
4. Press BOT to trigger the action for the active view.
5. Press KEY to switch views.

## Files
- `main.py`: initialization-only entry point.
- `app.py`: app orchestration, button polling, and view switching.
- `can_bus.py`: CAN wrapper, dispatcher, and filter helpers.
- `module_base.py`: shared module interface (`frame_ids`, `on_frame`, `on_action`, `tick`, and view lifecycle hooks).
- `module_template.py`: copy-ready module skeleton implementing the base interface.
- `precond_view.py`: second view, battery preconditioning on the car scene with a vertical battery gauge.
- `precond.py`: preconditioning module and view.
- `can_monitor.py`: second sample view for monitoring CAN data.
- `nav_debug.py`: sample module that listens only to NAV frames and demonstrates per-module frame/filter ownership.
- `ui_subjects.py`: Subject/Observer bindings used by UI labels.
- `assets/`: car artwork for the heater view (from playground `tools/make_car_assets.py`); copy with `mpremote cp -r assets :`.
- `ironiq.py`: backward-compatible shim to `app.main()`.
- `unix/`: run the app on the unix LVGL port (`../upy_lvgl unix/main.py`) with SocketCAN (vcan0); b/k keys in the window act as the buttons.
- `tests/`: helper scripts and experiments.

## Idle display

On the T-Display S3, the app turns off the backlight after 60 seconds without a local button press or a standard, non-RTR heater frame (`0x496`, `0x475`, `0x438`, `0x453`, or `0x418`). Those heater frames wake the backlight; other CAN traffic does not reset the idle timer or wake the display. The KEY button wakes the backlight and switches views on the same press; BOT wakes the display only, so it cannot accidentally trigger a module action. CAN reception and the app loop stay active, and the backlight is controlled independently of Wi-Fi. The CAN hardware filter remains open so BMU, navigation, temperature and other view listeners continue receiving their frames.

Because all bus traffic enters the receive queue, the app configures a 1024-frame TWAI receive buffer and processes up to 32 frames per loop iteration before servicing the UI and Wi-Fi again. A sustained high bus load or a long-running operation can still overflow the buffer; inspect the driver's `info()` receive-missed counter when diagnosing missing frames.

## Preconditioning temperature

The preconditioning view displays the coldest and hottest battery-cell temperatures from CAN ID `0x152`, and estimates the minutes for the coldest cell to reach 21°C. The estimate assumes a constant heating rate of 15°C per 45 minutes; it is not a measurement of actual heating or a guarantee that preconditioning is active. At or above 21°C, the view reports that the target has been reached. The temperature is also collected while other views are active, so a recently received reading is available when switching to preconditioning. A reading remains displayed until another valid temperature frame arrives.

## Wi-Fi setup

Copy `wifi_config.example.py` to `wifi_config.py`, then replace the sample values in `WIFI_NETWORKS` with the approved `(SSID, password)` pairs in priority order. Keep `wifi_config.py` local: it is excluded from Git so credentials are not committed. Copy that local file to the device alongside the app. At startup, the app activates the station interface and tries each listed network in order. Connection attempts are non-blocking; each has a 15-second timeout, and the list is retried every 30 seconds if none connect. The manager only calls `connect()` for entries in this list and continues retrying while the app loop runs.

Use KEY to navigate to the Wi-Fi view and BOT to toggle Wi-Fi. The ON/OFF preference is saved in ESP32 NVS and restored after reboot. If the network list is empty, the view displays a setup warning; the preference can still be changed, but there is no network to connect to.

## Optional remote execution

Remote execution is **disabled by default**. It grants anyone with the key unrestricted access to the device, including its files and CAN hardware. Use only on a trusted, isolated network; do not expose the port to the internet. Executed statements run on the app's main thread: a slow or infinite statement can stop CAN polling and the UI indefinitely. The 15-second connection timeout cannot interrupt running code. Output may also appear on the device's serial console. Do not enable this while safe operation depends on the device responding.

To enable it, generate a unique random 32-byte key with `openssl rand -hex 32`, and set `REMOTE_EXEC_PSK = bytes.fromhex("<64 hex characters>")` in the local, untracked `wifi_config.py`. Optionally set `REMOTE_EXEC_PORT` (default 8267). Copy `remote_exec.py` and the configuration to the device. Keep the key secret and rotate it if exposed. Setting Wi-Fi OFF or losing the connection closes the listener and current client; reconnecting starts it again.

The device firmware must expose `tls.SSLContext.server_psk_keys`, support `os.dupterm`, and enable compatible TLS-PSK cipher suites. The service uses the native `tls` module, not the `ssl` compatibility wrapper. If TLS-PSK is missing, the service logs an error and stays disabled; it never falls back to plaintext. Use a firmware build with TLS-PSK support. The client requires Python 3.13 or later built with OpenSSL PSK support. From Linux, for example:

````sh
printf 'print("hello")\n' | python3 remote_client.py DEVICE_IP
````

Enter the same 64 hexadecimal key characters at the hidden prompt. For multiline statements, pipe a Python source file into the client. Each connection executes one UTF-8 request in a fresh namespace and returns printed output or a traceback, not the value of an expression unless it is printed. The wire protocol is TLS-PSK with identity `ironiq`, followed by a four-byte big-endian request length and source bytes; the response uses the same length-prefix format. Requests are limited to 4096 bytes and output is truncated after 16384 bytes. It is not a sandbox, and arbitrary code can change or bypass these limits.

Alternatively, store the hexadecimal key in a local file readable only by your user (`chmod 600 .remote_exec.key`) and pass `--key-file .remote_exec.key` instead of entering it at the prompt. This file is excluded from Git. Keep it and device configuration backups private.

## Safety note
This project sends CAN traffic. Use only on hardware you understand and at your own risk.

## Local CAN integration test

From the project directory, run `.venv/bin/python tests/local_can_runner.py` on Linux with `unshare`, user namespaces and virtual CAN available. The runner creates `vcan0` in a private network namespace, runs the Unix LVGL app headlessly against the local BMU simulator, and checks the start/stop frames, BMU progress and rendered status. It never uses a vehicle CAN interface. The simulator models the expected messages; a passing test does not establish how the ESP32 driver or an actual vehicle behaves.

## Add a new module quickly
1. Copy `module_template.py` and rename the class/file.
2. Update `frame_ids()` with CAN IDs needed by the module.
3. Build your labels/widgets in `build_view()`.
4. Implement behavior in `on_action()`, `on_frame()`, and `tick()`.
5. Add the module to `_modules` in `app.py`.
