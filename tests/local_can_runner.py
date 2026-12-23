"""Run the Unix LVGL CAN integration check in an isolated network namespace.

Run from the ironiq directory using:
    .venv/bin/python tests/local_can_runner.py

The interface is created only inside the private namespace, never on a car bus.
"""

import os
import socket
import subprocess
import sys
from pathlib import Path


root = Path(__file__).resolve().parent.parent
os.chdir(root)
if len(sys.argv) == 1:
    original_namespace = os.readlink("/proc/self/ns/net")
    os.execvp("unshare", ["unshare", "-Urn", sys.executable, __file__, "--isolated", original_namespace])
if len(sys.argv) != 3 or sys.argv[1] != "--isolated" or os.readlink("/proc/self/ns/net") == sys.argv[2]:
    raise SystemExit("A private network namespace is required")
subprocess.run(["ip", "link", "add", "dev", "vcan0", "type", "vcan"], check=True)
subprocess.run(["ip", "link", "set", "dev", "vcan0", "up"], check=True)
env = os.environ.copy()
env["SDL_VIDEODRIVER"] = "dummy"
env["IRONIQ_CAN"] = "vcan0"
env["IRONIQ_TEST_CAN_IFINDEX"] = str(socket.if_nametoindex("vcan0"))
simulator = subprocess.Popen(
    [sys.executable, "-u", "tests/can_sim.py", "vcan0"],
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True,
    env=env,
)
try:
    result = subprocess.run(
        [str(root.parent / "upy_lvgl"), "tests/local_can_e2e.py"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        env=env,
        timeout=25,
    )
finally:
    simulator.terminate()
    sim_output, _ = simulator.communicate(timeout=5)

print("--- Unix app ---")
print(result.stdout, end="")
print("--- CAN simulator ---")
print(sim_output, end="")
if result.returncode or "LOCAL_CAN_E2E_OK" not in result.stdout:
    raise SystemExit("Unix LVGL app did not complete the CAN integration check")
if "precond start" not in sim_output or "precond stop" not in sim_output:
    raise SystemExit("Simulator did not receive both start and stop frames")
print("Verified isolated CAN start, BMU progress and stop")
