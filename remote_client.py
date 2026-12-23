#!/usr/bin/env python3
"""Send Python from stdin to an IRONIQ TLS-PSK remote execution service."""

import argparse
import getpass
import socket
import ssl
import sys

MAX_REQUEST = 4096
MAX_RESPONSE = 16404


def _read_exact(sock, size):
    chunks = bytearray()
    while len(chunks) < size:
        data = sock.recv(size - len(chunks))
        if not data:
            raise ConnectionError("connection closed before response completed")
        chunks.extend(data)
    return bytes(chunks)


def run(host, port, key, source):
    if len(key) != 32:
        raise ValueError("PSK must contain exactly 32 bytes")
    if not 1 <= len(source) <= MAX_REQUEST:
        raise ValueError("request must be between 1 and 4096 bytes")
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    if not hasattr(context, "set_psk_client_callback"):
        raise RuntimeError("Python 3.13+ with OpenSSL TLS-PSK support is required")
    # PSK authenticates the server; do not allow certificate-only ciphers.
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.maximum_version = ssl.TLSVersion.TLSv1_2
    context.set_ciphers("PSK:!aNULL:!eNULL")
    context.set_psk_client_callback(lambda hint: ("ironiq", key))
    with socket.create_connection((host, port), timeout=15) as raw:
        with context.wrap_socket(raw) as conn:
            conn.sendall(len(source).to_bytes(4, "big") + source)
            length = int.from_bytes(_read_exact(conn, 4), "big")
            if length > MAX_RESPONSE:
                raise ValueError("response too large")
            return _read_exact(conn, length)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", help="device IP address")
    parser.add_argument("--port", type=int, default=8267)
    parser.add_argument("--key-file", help="file containing the 64 hexadecimal PSK characters")
    args = parser.parse_args()
    source = sys.stdin.buffer.read(MAX_REQUEST + 1)
    try:
        if args.key_file:
            with open(args.key_file, "r", encoding="ascii") as key_file:
                key = bytes.fromhex(key_file.read().strip())
        else:
            key = bytes.fromhex(getpass.getpass("TLS-PSK (64 hex characters): "))
        output = run(args.host, args.port, key, source)
    except (ValueError, OSError, RuntimeError) as exc:
        parser.exit(1, "remote execution failed: {}\n".format(exc))
    sys.stdout.buffer.write(output)


if __name__ == "__main__":
    main()
