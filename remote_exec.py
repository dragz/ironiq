"""Opt-in, single-client TLS-PSK remote execution service.

The transport is non-blocking, but executing a request runs synchronously on the
application thread. Only enable this service on a trusted device and network.
"""

import io
import os
import socket
import sys
import time

try:
    if getattr(sys.implementation, "name", "") == "micropython":
        import tls as ssl
    else:
        import ssl
except ImportError:
    ssl = None

try:
    import errno
except ImportError:
    import uerrno as errno


MAX_REQUEST = 4096
MAX_OUTPUT = 16384
CLIENT_TIMEOUT_MS = 15_000
PSK_IDENTITY = b"ironiq"


def _ticks_ms():
    if hasattr(time, "ticks_ms"):
        return time.ticks_ms()
    return int(time.monotonic() * 1000)


def _ticks_diff(a, b):
    if hasattr(time, "ticks_diff"):
        return time.ticks_diff(a, b)
    return a - b


def _would_block(exc):
    if ssl is not None:
        for name in ("SSLWantReadError", "SSLWantWriteError"):
            error_type = getattr(ssl, name, None)
            if error_type is not None and isinstance(exc, error_type):
                return True
    return bool(exc.args) and exc.args[0] in (
        errno.EAGAIN, getattr(errno, "EWOULDBLOCK", errno.EAGAIN),
        getattr(errno, "EINPROGRESS", -1)
    )


# MicroPython's sys.stdout is a native stream, so capture its output via
# dupterm. On CPython, which has no dupterm, use sys.stdout instead.
_BaseStream = getattr(io, "IOBase", object)


class _Capture(_BaseStream):
    def __init__(self):
        self.data = bytearray()
        self.truncated = False

    def write(self, data):
        if isinstance(data, str):
            data = data.encode("utf-8")
        remaining = MAX_OUTPUT - len(self.data)
        self.data.extend(data[:remaining])
        if len(data) > remaining:
            self.truncated = True
        return len(data)

    def readinto(self, buf):
        return None

    def flush(self):
        pass


def _execute(source):
    capture = _Capture()
    dupterm = getattr(os, "dupterm", None)
    if dupterm is not None:
        previous = dupterm(capture)
    else:
        previous = sys.stdout
        sys.stdout = capture
    try:
        try:
            exec(source, {"__name__": "__remote__"})
        except BaseException as exc:
            if hasattr(sys, "print_exception"):
                sys.print_exception(exc, capture)
            else:
                import traceback
                traceback.print_exc(file=capture)
    finally:
        if dupterm is not None:
            dupterm(previous)
        else:
            sys.stdout = previous
    result = bytes(capture.data)
    if capture.truncated:
        result += b"\n[output truncated]\n"
    return result


class RemoteExecService:
    """TLS-PSK server using a four-byte big-endian length and UTF-8 payload."""

    def __init__(self, psk, port=8267):
        if not isinstance(psk, bytes) or len(psk) != 32:
            raise ValueError("REMOTE_EXEC_PSK must be 32 random bytes")
        if not isinstance(port, int) or not 1 <= port <= 65535:
            raise ValueError("invalid remote execution port")
        if getattr(sys.implementation, "name", "") == "micropython" and not hasattr(os, "dupterm"):
            raise RuntimeError("firmware does not support output capture via dupterm")
        if ssl is None:
            raise RuntimeError("TLS unavailable")
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        # Check before assignment: Python compatibility wrappers may accept an
        # arbitrary attribute without actually enabling PSK authentication.
        if not hasattr(context, "server_psk_keys"):
            raise RuntimeError("firmware does not support TLS-PSK")
        try:
            context.server_psk_keys = {PSK_IDENTITY: psk}
        except AttributeError:
            raise RuntimeError("firmware does not support TLS-PSK")
        self._context = context
        self._port = port
        self._listener = None
        self._client = None
        self._started_ms = 0
        self._input = bytearray()
        self._length = None
        self._output = None
        self._sent = 0

    def start(self):
        if self._listener is not None:
            return
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            address = socket.getaddrinfo("0.0.0.0", self._port, socket.AF_INET, socket.SOCK_STREAM)[0][-1]
            listener.bind(address)
            listener.listen(1)
            listener.setblocking(False)
        except Exception:
            listener.close()
            raise
        self._listener = listener
        print("Remote execution listening on port", self._port)

    def stop(self):
        self._close_client()
        if self._listener is not None:
            self._listener.close()
            self._listener = None

    def _close_client(self):
        if self._client is not None:
            try:
                self._client.close()
            except OSError:
                pass
        self._client = None
        self._input = bytearray()
        self._length = None
        self._output = None
        self._sent = 0

    def tick(self):
        if self._listener is None:
            return
        if self._client is None:
            try:
                client, _ = self._listener.accept()
            except OSError as exc:
                if not _would_block(exc):
                    raise
                return
            try:
                client.setblocking(False)
                self._client = self._context.wrap_socket(
                    client, server_side=True, do_handshake_on_connect=False
                )
                self._started_ms = _ticks_ms()
            except Exception:
                client.close()
                return
        if _ticks_diff(_ticks_ms(), self._started_ms) >= CLIENT_TIMEOUT_MS:
            self._close_client()
            return
        try:
            if self._output is not None:
                sent = self._client.write(self._output[self._sent:])
                if sent:
                    self._sent += sent
                    if self._sent == len(self._output):
                        self._close_client()
                return
            needed = 4 if self._length is None else self._length
            data = self._client.read(needed - len(self._input))
            if data is None:
                return
            if not data:
                self._close_client()
                return
            self._input.extend(data)
            if len(self._input) != needed:
                return
            if self._length is None:
                self._length = int.from_bytes(self._input, "big")
                self._input = bytearray()
                if not 1 <= self._length <= MAX_REQUEST:
                    self._close_client()
                return
            try:
                source = self._input.decode("utf-8")
                result = _execute(source)
            except UnicodeError:
                result = b"Invalid UTF-8 request\n"
            self._output = len(result).to_bytes(4, "big") + result
            self._input = bytearray()
        except OSError as exc:
            if not _would_block(exc):
                self._close_client()
        except Exception:
            self._close_client()
