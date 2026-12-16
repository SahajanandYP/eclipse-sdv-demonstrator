#!/usr/bin/env python3
"""Same fakes, but the data broker lacks the optional park-brake signal. Runs can_feeder.main() against fake CAN, data broker and local bus. Run: python3 vehicle/apps/tests/test_can_feeder.py"""
import os, queue, sys, threading, time, types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
os.environ["CAN_PROFILE"] = os.environ.get("TEST_PROFILE", "apm-dbw")
FAILS = []
def check(n, ok):
    print(("PASS " if ok else "FAIL ") + n); ok or FAILS.append(n)

# ---- fakes
class CanError(Exception): pass
frames = {"can0": queue.Queue(), "vcan0": queue.Queue()}
bus_filters = {}
class Msg:
    def __init__(self, i, d): self.arbitration_id, self.data, self.timestamp = i, d, time.time()
class Bus:
    def __init__(self, interface=None, channel=None, can_filters=None):
        self.ch = channel; bus_filters[channel] = can_filters
    def recv(self, timeout=1.0):
        try: return frames[self.ch].get(timeout=timeout)
        except queue.Empty: return None
    def shutdown(self): pass
can = types.ModuleType("can"); can.Bus, can.CanError = Bus, CanError
sys.modules["can"] = can

writes, unknown = [], {"paths": set(), "fail_all": False}
class VSSClientError(Exception):
    def __init__(self, code, msg): super().__init__(msg); self.error = {"code": code, "reason": "not_found", "message": msg}
class Datapoint:
    def __init__(self, v): self.value = v
class VSSClient:
    def __init__(self, *a): pass
    def __enter__(self): return self
    def __exit__(self, *a): pass
    def get_metadata(self, paths, *a):
        if set(paths) & unknown["paths"]: raise VSSClientError(404, "path not found")
        return {p: object() for p in paths}
    def set_current_values(self, d):
        if unknown["fail_all"]: raise VSSClientError(503, "unavailable")
        writes.append({k: v.value for k, v in d.items()})
kg = types.ModuleType("kuksa_client.grpc"); kg.Datapoint, kg.VSSClient, kg.VSSClientError = Datapoint, VSSClient, VSSClientError
sys.modules["kuksa_client"] = types.ModuleType("kuksa_client"); sys.modules["kuksa_client.grpc"] = kg
published = []
sc = types.ModuleType("sdvcommon")
class LocalBus:
    def __init__(self, *a, **k): pass
    def publish(self, t, payload, **k): published.append(payload)
sc.LocalBus, sc.topic = LocalBus, lambda c, s: s
sc.load_conf = lambda: {"VEHICLE_ID": "T", "CAN_REAL": "can0", "CAN_SIM": "vcan0", "KUKSA_HOST": "x", "KUKSA_PORT": "1", "CAN_BITRATE": "500000"}
import logging
sc.setup_logging = lambda n: logging.getLogger(n)
sys.modules["sdvcommon"] = sc
real_exists = os.path.exists
os.path.exists = lambda p: True if str(p).startswith("/sys/class/net/") else real_exists(p)

import can_feeder
unknown["paths"].add("Vehicle.Chassis.ParkingBrake.IsEngaged")      # an older data broker without the signal
threading.Thread(target=can_feeder.main, daemon=True).start(); time.sleep(0.5)
frames["can0"].put(Msg(0x12910109, bytes.fromhex("01000002055f0000"))); time.sleep(1.5)
w = {}
for x in writes: w.update(x)
check("core signals still written", w.get("Vehicle.Speed") == 0.0 and w.get("Vehicle.Powertrain.TractionBattery.StateOfCharge.Current") == 95.0)
check("unknown optional signal is dropped, not written", "Vehicle.Chassis.ParkingBrake.IsEngaged" not in w)
frames["can0"].put(Msg(0x1826FF81, bytes([0, 0, 0, 0, 0, 0xFF, 0, 0]))); time.sleep(1.4)
check("brake still works", writes[-1].get("Vehicle.Chassis.Brake.PedalPosition") == 100)
print("\nALL PASSED" if not FAILS else f"\nFAILED: {FAILS}")
os._exit(1 if FAILS else 0)
