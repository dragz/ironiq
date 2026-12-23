import os
import io
import socket
import ssl
import sys
import tempfile
import threading
import time
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import remote_client
import remote_exec
import wifi_manager


class ExecutionTests(unittest.TestCase):
    def test_client_key_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "key")
            with open(path, "w", encoding="ascii") as f:
                f.write("ab" * 32 + "\n")
            stdin = types.SimpleNamespace(buffer=io.BytesIO(b"print(1)"))
            stdout = types.SimpleNamespace(buffer=io.BytesIO())
            with mock.patch.object(sys, "argv", ["remote_client.py", "localhost", "--key-file", path]), \
                 mock.patch.object(sys, "stdin", stdin), \
                 mock.patch.object(sys, "stdout", stdout), \
                 mock.patch.object(remote_client, "run", return_value=b"1\n") as run, \
                 mock.patch.object(remote_client.getpass, "getpass") as prompt:
                remote_client.main()
            run.assert_called_once_with("localhost", 8267, b"\xab" * 32, b"print(1)")
            prompt.assert_not_called()
            self.assertEqual(stdout.buffer.getvalue(), b"1\n")

    def test_output_errors_and_limit(self):
        self.assertEqual(remote_exec._execute('print("hello")'), b"hello\n")
        self.assertIn(b"ValueError: problem", remote_exec._execute('raise ValueError("problem")'))
        output = remote_exec._execute('print("x" * 20000)')
        self.assertTrue(output.endswith(b"\n[output truncated]\n"))
        self.assertEqual(len(output), remote_exec.MAX_OUTPUT + len(b"\n[output truncated]\n"))

    def test_rejects_invalid_key_and_missing_tls_psk(self):
        with self.assertRaises(ValueError):
            remote_exec.RemoteExecService(b"too short")
        with mock.patch.object(remote_exec.ssl, "SSLContext", return_value=object()):
            with self.assertRaisesRegex(RuntimeError, "TLS-PSK"):
                remote_exec.RemoteExecService(b"x" * 32)

    def test_errno_without_ewouldblock(self):
        with mock.patch.object(remote_exec, "errno", types.SimpleNamespace(EAGAIN=11)):
            self.assertTrue(remote_exec._would_block(OSError(11)))
            self.assertFalse(remote_exec._would_block(OSError(22)))

    def test_micropython_rejects_dynamic_attribute_wrapper(self):
        class FakeContext:
            pass

        implementation = types.SimpleNamespace(name="micropython")
        with mock.patch.object(remote_exec.sys, "implementation", implementation), \
             mock.patch.object(remote_exec.os, "dupterm", create=True), \
             mock.patch.object(remote_exec.ssl, "SSLContext", return_value=FakeContext()):
            with self.assertRaisesRegex(RuntimeError, "TLS-PSK"):
                remote_exec.RemoteExecService(b"x" * 32)


class _ServerContext:
    """Adapt CPython's TLS-PSK callback API to the MicroPython API."""

    def __init__(self):
        self.context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.context.minimum_version = ssl.TLSVersion.TLSv1_2
        self.context.maximum_version = ssl.TLSVersion.TLSv1_2
        self.context.set_ciphers("PSK:!aNULL:!eNULL")
        self._keys = None

    @property
    def server_psk_keys(self):
        return self._keys

    @server_psk_keys.setter
    def server_psk_keys(self, keys):
        self._keys = keys
        self.context.set_psk_server_callback(
            lambda identity: keys.get(identity.encode() if identity else b"")
        )

    def wrap_socket(self, *args, **kwargs):
        return self.context.wrap_socket(*args, **kwargs)


@unittest.skipUnless(getattr(ssl, "HAS_PSK", False), "OpenSSL PSK support required")
class NetworkTests(unittest.TestCase):
    def setUp(self):
        probe = socket.socket()
        probe.bind(("127.0.0.1", 0))
        self.port = probe.getsockname()[1]
        probe.close()
        self.key = b"k" * 32
        context = _ServerContext()
        with mock.patch.object(remote_exec.ssl, "SSLContext", return_value=context):
            self.service = remote_exec.RemoteExecService(self.key, self.port)
        self.service.start()
        self.done = threading.Event()
        self.thread = threading.Thread(target=self._serve)
        self.thread.start()

    def _serve(self):
        while not self.done.is_set():
            self.service.tick()
            time.sleep(0.001)

    def tearDown(self):
        self.done.set()
        self.thread.join()
        self.service.stop()

    def test_tls_executes_and_returns_output(self):
        result = remote_client.run("127.0.0.1", self.port, self.key, b'print("hello TLS")')
        self.assertEqual(result, b"hello TLS\n")
        result = remote_client.run("127.0.0.1", self.port, self.key, b'raise ValueError("oops")')
        self.assertIn(b"ValueError: oops", result)

    def test_wrong_key_fails_handshake(self):
        with self.assertRaises((ssl.SSLError, ConnectionError, OSError)):
            remote_client.run("127.0.0.1", self.port, b"z" * 32, b'print("must not run")')
        result = remote_client.run("127.0.0.1", self.port, self.key, b'print("still alive")')
        self.assertEqual(result, b"still alive\n")

    def _connect(self):
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
        context.minimum_version = context.maximum_version = ssl.TLSVersion.TLSv1_2
        context.set_ciphers("PSK:!aNULL:!eNULL")
        context.set_psk_client_callback(lambda hint: ("ironiq", self.key))
        return context.wrap_socket(socket.create_connection(("127.0.0.1", self.port)))

    def test_fragmented_request_and_oversized_frame(self):
        with self._connect() as conn:
            frame = len(b'print(42)').to_bytes(4, "big") + b'print(42)'
            for byte in frame:
                conn.sendall(bytes((byte,)))
            length = int.from_bytes(remote_client._read_exact(conn, 4), "big")
            self.assertEqual(remote_client._read_exact(conn, length), b"42\n")
        with self._connect() as conn:
            conn.sendall((remote_exec.MAX_REQUEST + 1).to_bytes(4, "big"))
            self.assertEqual(conn.recv(1), b"")

    def test_idle_client_times_out(self):
        with mock.patch.object(remote_exec, "CLIENT_TIMEOUT_MS", 50):
            with socket.create_connection(("127.0.0.1", self.port), timeout=1) as conn:
                conn.settimeout(1)
                self.assertEqual(conn.recv(1), b"")


class WiFiLifecycleTests(unittest.TestCase):
    def test_connection_starts_ticks_and_stops_service(self):
        wlan = mock.Mock()
        wlan.isconnected.return_value = True
        wlan.ifconfig.return_value = ("127.0.0.1",)
        manager = wifi_manager.WiFiManager(networks=(("ssid", "pw"),))
        manager._enabled = True
        manager._wlan = wlan
        service = mock.Mock()
        with mock.patch.object(wifi_manager, "REMOTE_EXEC_PSK", b"k" * 32), \
             mock.patch("remote_exec.RemoteExecService", return_value=service):
            manager.tick()
            manager.tick()
            service.start.assert_called_once()
            self.assertEqual(service.tick.call_count, 2)
            wlan.isconnected.return_value = False
            manager.tick()
            service.stop.assert_called_once()
            self.assertIsNone(manager._remote_exec)

    def test_wifi_off_stops_service(self):
        manager = wifi_manager.WiFiManager(networks=(("ssid", "pw"),))
        manager._enabled = True
        service = manager._remote_exec = mock.Mock()
        with mock.patch.object(wifi_manager, "_save_enabled_preference"):
            manager.set_enabled(False)
        service.stop.assert_called_once()
        self.assertIsNone(manager._remote_exec)


if __name__ == "__main__":
    unittest.main()
