#!/usr/bin/env python3
"""Old data broker without the park brake signal: tests vehicle_gateway with fake local bus and data broker. Run: python3 vehicle/apps/tests/test_vehicle_gateway.py"""
import os, sys, time, types, threading, logging
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
FAILS = []
def check(n, ok):
    print(("PASS " if ok else "FAIL ") + n); ok or FAILS.append(n)
published = []
sc = types.ModuleType("sdvcommon")
class LocalBus:
    def __init__(self, *a, **k): pass
    def publish(self, t, payload, **k): published.append((t, payload))
sc.LocalBus, sc.topic = LocalBus, lambda c, s: s
sc.load_conf = lambda: {"VEHICLE_ID": "T", "KUKSA_HOST": "x", "KUKSA_PORT": "1"}
sc.now_ms, sc.os_version = lambda: int(time.time() * 1000), lambda: "3.2.0"
sc.setup_logging = lambda n: logging.getLogger(n)
sys.modules["sdvcommon"] = sc
calls = []
class DP:
    def __init__(self, v): self.value, self.timestamp = v, None
class VSSClient:
    broker_has_optional = True
    def __init__(self, *a): pass
    def __enter__(self): return self
    def __exit__(self, *a): pass
    def subscribe_current_values(self, paths):
        calls.append(list(paths))
        if not VSSClient.broker_has_optional and any("ParkingBrake" in p for p in paths):
            raise RuntimeError("path Vehicle.Chassis.ParkingBrake.IsEngaged not found")
        yield {"Vehicle.Speed": DP(12.5), "Vehicle.Chassis.ParkingBrake.IsEngaged": DP(True)} if "Vehicle.Chassis.ParkingBrake.IsEngaged" in paths else {"Vehicle.Speed": DP(12.5)}
        time.sleep(30)
kg = types.ModuleType("kuksa_client.grpc"); kg.VSSClient = VSSClient
sys.modules["kuksa_client"] = types.ModuleType("kuksa_client"); sys.modules["kuksa_client.grpc"] = kg
VSSClient.broker_has_optional = False
import vehicle_gateway as g
threading.Thread(target=g.main, daemon=True).start(); time.sleep(5)
check("first try includes park brake and fails", calls and "Vehicle.Chassis.ParkingBrake.IsEngaged" in calls[0])
check("then continues with the 6 core signals", len(calls) >= 2 and len(calls[1]) == 6 and not any("ParkingBrake" in p for p in calls[1]))
print("\nALL PASSED" if not FAILS else f"\nFAILED: {FAILS}")
os._exit(1 if FAILS else 0)
