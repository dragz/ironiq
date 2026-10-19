#!/usr/bin/env python3
# Car simulator for bench testing: emits the frames the app listens to on a SocketCAN device and
# answers the precond toggle like the BMU. Runs on the host (CPython), not on the board.
#   python3 tests/can_sim.py vcan0      (or can0 for a bench bus; never connect this to a car)
import socket
import struct
import sys
import time

FRAME = "=IB3x8s"  # struct can_frame: id, len, pad, data

FRONT = (0x16, 0x36, 0x3E, 0x46)  # off, L, M, H
REAR = (0x11, 0x31, 0x41)  # off, L, H
HEATERS = ((0x496, 0, FRONT), (0x475, 0, FRONT), (0x438, 0, REAR), (0x453, 0, REAR), (0x418, 3, (0, 1)))
BMU, NAV, BAT_TEMP, PRECOND_TOGGLE = 0x2AD, 0x4ED, 0x152, 0x0C7
BMU_OFF, BMU_CHECKING, BMU_ACTIVE = 0x01, 0x05, 0x15


def send(sock, frame_id, data):
    sock.send(struct.pack(FRAME, frame_id, len(data), bytes(data)))


def main(dev):
    sock = socket.socket(socket.AF_CAN, socket.SOCK_RAW, socket.CAN_RAW)
    sock.bind((dev,))
    sock.setblocking(False)
    bmu, bmu_since, temp = BMU_OFF, 0, 5.0  # the app reads cell temps as unsigned bytes
    step = 0
    while True:
        t = time.monotonic()
        while True:  # precond toggle from the app: byte 3 0x40 starts, 0x00 stops
            try:
                frame_id, n, data = struct.unpack(FRAME, sock.recv(16))
            except BlockingIOError:
                break
            if frame_id == PRECOND_TOGGLE and n > 3:
                bmu, bmu_since = (BMU_CHECKING if data[3] else BMU_OFF), t
                print("precond", "start" if data[3] else "stop")
        if bmu == BMU_CHECKING and t - bmu_since > 3:
            bmu = BMU_ACTIVE
        if bmu == BMU_ACTIVE:
            temp = min(temp + 0.1 * 15 / 45, 25)  # the app's assumed rate: 15 C per 45 min, sped up 600x
        if step % 20 == 0:  # new heater levels every 2 s, so every state shows up
            k = step // 20
            for i, (frame_id, index, states) in enumerate(HEATERS):
                data = bytearray(index + 1)
                data[index] = states[(k + i) % len(states)]
                send(sock, frame_id, data)
            print("heaters", k, "bmu 0x%02X" % bmu, "temp %.1f" % temp)
        send(sock, BMU, (0, bmu))
        send(sock, NAV, (0, 0, 0))
        send(sock, BAT_TEMP, (int(temp) & 0xFF, int(temp + 4) & 0xFF))
        step += 1
        time.sleep(0.1)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: can_sim.py <can device, e.g. vcan0 or can0>")
    try:
        main(sys.argv[1])
    except KeyboardInterrupt:
        pass
