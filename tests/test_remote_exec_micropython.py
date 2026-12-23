"""Optional native MicroPython integration test.

Set MICROPYTHON_TEST_BIN to a Unix MicroPython executable built with native
TLS-PSK and os.dupterm. This test listens on a local ephemeral TCP port.
"""

import os
import queue
import socket
import subprocess
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import remote_client


@unittest.skipUnless(os.environ.get("MICROPYTHON_TEST_BIN"), "MICROPYTHON_TEST_BIN not set")
class NativeMicroPythonTests(unittest.TestCase):
    def test_native_tls_and_capture(self):
        root = Path(__file__).resolve().parent.parent
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        key = os.urandom(32)
        program = """
import time
from remote_exec import RemoteExecService
service = RemoteExecService(bytes.fromhex(KEY), PORT)
service.start()
print("NATIVE_READY")
deadline = time.ticks_add(time.ticks_ms(), 15000)
try:
    while time.ticks_diff(deadline, time.ticks_ms()) > 0:
        service.tick()
        time.sleep_ms(1)
finally:
    service.stop()
""".replace("KEY", repr(key.hex())).replace("PORT", str(port))
        process = subprocess.Popen(
            [os.environ["MICROPYTHON_TEST_BIN"], "-c", program],
            cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, bufsize=1,
        )
        output = queue.Queue()

        def read_output():
            for line in process.stdout:
                output.put(line)

        reader = threading.Thread(target=read_output, daemon=True)
        reader.start()
        try:
            while True:
                line = output.get(timeout=10)
                if "NATIVE_READY" in line:
                    break
                if "Traceback" in line:
                    self.fail("native MicroPython server failed to start")
            result = remote_client.run("127.0.0.1", port, key, b'print("native TLS")')
            self.assertEqual(result.splitlines(), [b"native TLS"])
            with self.assertRaises((OSError, ConnectionError)):
                remote_client.run("127.0.0.1", port, os.urandom(32), b'print("wrong key")')
            result = remote_client.run("127.0.0.1", port, key, b'raise ValueError("native error")')
            self.assertIn(b"ValueError: native error", result)
        finally:
            process.terminate()
            process.wait(timeout=5)
            reader.join(timeout=5)
            process.stdout.close()


if __name__ == "__main__":
    unittest.main()
