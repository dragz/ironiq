# ESP32 TWAI Driver Notes

This project uses the `micropython-esp32-twai` driver.

## Driver Module

- Import the driver as `import CAN`.
- Create the interface with `CAN.CAN(tx=..., rx=..., bitrate=...)`.
- Do not look for or invent a `tja1050` Python module. The TJA1050 is only the external CAN transceiver chip.

## Core I/O API

- Use `can.any()` to check whether frames are pending.
- Use `can.recv()` to read a frame.
- Use `can.send(data, frame_id)` to transmit a frame.
- Always pass transmit payloads as Python `list` or `tuple` values. Do not pass `bytearray` to `send()`.

## Receive Shape

- Treat `recv()` as returning a structure equivalent to `(frame_id, is_extended, is_rtr, data)`.
- Standard 11-bit IDs are the default working assumption unless code explicitly enables extended frames.

## Interrupt Support

- Prefer `irq_recv(callback)` and `irq_send(callback)` when the application should react to CAN traffic without tight polling loops.
- These callbacks are scheduled back into MicroPython. They are not hard ISR-context Python callbacks.
- Keep callback handlers small and move heavier parsing or response logic into normal code paths.

## Filter API

- Hardware filtering is exposed through `set_filters(bank, mode, params)`.
- Some firmware builds also accept `set_filters(bank, mode, params, rtr, extframe)`.
- Use a compatibility helper if the project must run across multiple firmware builds.
- Only filter bank `0` is supported.
- The driver exposes these mode constants:
  - `CAN.FILTER_RAW_SINGLE`
  - `CAN.FILTER_RAW_DUAL`
  - `CAN.FILTER_ADDRESS`

## Filter Caveats

- `FILTER_RAW_SINGLE` and `FILTER_RAW_DUAL` use raw TWAI acceptance register values, not plain logical 11-bit CAN IDs.
- Do not assume `[id, mask]` passed to `set_filters()` uses normal software-filter semantics.
- Hardware filter behavior must be validated on the actual firmware build and hardware.
- `FILTER_ADDRESS` was not trustworthy in the tested driver revision and should not be used without re-validation.
- Some builds accept only the 3-argument `set_filters()` form.
- Some raw filter values may need signed 32-bit conversion before being passed from MicroPython.

## Hardware Filter Strategy

- Use `FILTER_RAW_SINGLE` for one masked hardware filter pattern.
- Use `FILTER_RAW_DUAL` when trying to match two distinct standard IDs in one hardware bank.
- The Python API exposes only one hardware filter bank, not multiple independent banks.
- If exact filtering is important, create a dedicated hardware-filter validation script early in the project.

## Agent Guidance

- Prefer the README and driver source over guessing the API.
- Do not infer TWAI driver behavior from unrelated files in the repository.
- When writing new code, add a small compatibility layer around driver setup, send, receive, and filter configuration.
- If hardware filters are used, document the exact tested firmware build and the verified filter encoding.