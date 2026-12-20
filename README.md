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

On the T-Display S3, the app turns off the backlight after 60 seconds without any received CAN frame or local button press. A CAN frame or button press wakes the backlight; the first button press after sleep only wakes the display, so a second press is needed to trigger an action. CAN reception and the app loop stay active, and the backlight is controlled independently of Wi-Fi. To detect silence across the bus, the app keeps the CAN hardware filter open and dispatches frames to registered handlers in software. This app does not configure Wi-Fi or provide a remote-access service; those must be set up separately.

## Safety note
This project sends CAN traffic. Use only on hardware you understand and at your own risk.

## Add a new module quickly
1. Copy `module_template.py` and rename the class/file.
2. Update `frame_ids()` with CAN IDs needed by the module.
3. Build your labels/widgets in `build_view()`.
4. Implement behavior in `on_action()`, `on_frame()`, and `tick()`.
5. Add the module to `_modules` in `app.py`.
