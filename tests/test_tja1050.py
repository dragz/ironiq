"""
Standalone basic TWAI/CAN test for micropython-esp32-twai.

Driver reference:
https://github.com/straga/micropython-esp32-twai

Behavior:
- Import CAN module from the driver
- Create CAN device
- Initialize at 500 kbps on rx=21, tx=17
- Listen for frames and echo them back with:
  - id = rx_id + 0x8
  - payload = same payload but last 3 bytes = 0x10, 0xA0, 0x00
"""

import time

import CAN  # type: ignore[reportMissingImports]


BITRATE = 500000
# lilygo T-display S3
# RX_PIN = 21
# TX_PIN = 17
# seeedstudio xiao s3
RX_PIN = 7
TX_PIN = 44
FILTER_ID = 0x4ED
FILTER_MASK = 0x700


def _to_bytes(payload):
	if isinstance(payload, bytes):
		return payload
	if isinstance(payload, bytearray):
		return bytes(payload)
	return bytes(payload)


def _build_reply_payload(payload):
	data = bytearray(_to_bytes(payload))
	while len(data) < 3:
		data.append(0x00)
	data[-3:] = b"\x10\xA0\x00"
	return data


def _to_signed32(value):
	value &= 0xFFFFFFFF
	if value & 0x80000000:
		return value - 0x100000000
	return value


def _configure_filter(dev, filt_id, filt_mask):
	# FILTER_RAW_SINGLE expects raw SJA1000 acceptance register values.
	# For standard 11-bit IDs in single-filter mode:
	# - acceptance code keeps ID at bits 31..21
	# - acceptance mask uses inverse polarity (0=compare, 1=don't care)
	raw_code = (filt_id & 0x7FF) << 21
	id_mask = (~filt_mask) & 0x7FF
	raw_mask = (id_mask << 21) | 0x001FFFFF
	raw_code_signed = _to_signed32(raw_code)
	raw_mask_signed = _to_signed32(raw_mask)

	# Driver builds in the wild expose either 3-arg or 5-arg set_filters.
	try:
		dev.set_filters(0, CAN.FILTER_RAW_SINGLE, [raw_code_signed, raw_mask_signed])
		print(
			"CAN hardware filter configured: logical id=0x{:03X} mask=0x{:03X} -> raw code=0x{:08X} mask=0x{:08X}".format(
				filt_id,
				filt_mask,
				raw_code,
				raw_mask,
			)
		)
		return
	except TypeError:
		try:
			dev.set_filters(0, CAN.FILTER_RAW_SINGLE, [raw_code_signed, raw_mask_signed], False, False)
			print(
				"CAN hardware filter configured: logical id=0x{:03X} mask=0x{:03X} -> raw code=0x{:08X} mask=0x{:08X}".format(
					filt_id,
					filt_mask,
					raw_code,
					raw_mask,
				)
			)
			return
		except Exception as exc:
			raise RuntimeError(
				"CAN hardware filter setup failed ({}) for id=0x{:03X} mask=0x{:03X}".format(
					exc,
					filt_id,
					filt_mask,
				)
			)
	except Exception as exc:
		raise RuntimeError(
			"CAN hardware filter setup failed ({}) for id=0x{:03X} mask=0x{:03X}".format(
				exc,
				filt_id,
				filt_mask,
			)
		)


def main():
	print("Import OK: CAN")

	dev = CAN(
		0,
		extframe=False,
		tx=TX_PIN,
		rx=RX_PIN,
		mode=CAN.NORMAL,
		bitrate=BITRATE,
		auto_restart=False,
	)
	print("CAN init OK:", dev)
	_configure_filter(dev, FILTER_ID, FILTER_MASK)

	i = 1
	while True:
		if not dev.any():
			time.sleep_ms(10)
			continue

		# recv() returns: (identifier, extended, rtr, data)
		frame_id, is_extended, is_rtr, payload = dev.recv()
		print(
			"Frame nr {:04d} RX id=0x{:03X} ex={} rtr={} data={}".format(
				i,
				frame_id,
				is_extended,
				is_rtr,
				list(_to_bytes(payload)),
			)
		)
		i = i + 1
		if is_rtr:
			# Do not echo Remote Transmission Request frames.
			continue

		tx_id = (frame_id + 0x8) & 0x7FF
		tx_data = list(_build_reply_payload(payload))

		# Driver API from README: send(data, id)
		dev.send(tx_data, tx_id)
		print("TX id=0x{:03X} data={}".format(tx_id, list(tx_data)))


main()

