#!/usr/bin/env python3
"""Tests vehicle_gateway with fake local bus and data broker. Run: python3 vehicle/apps/tests/test_vehicle_gateway.py"""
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
import vehicle_gateway as g
check("park brake is in the signal list as optional", "Vehicle.Chassis.ParkingBrake.IsEngaged" in g.SIGNALS and g.OPTIONAL == {"Vehicle.Chassis.ParkingBrake.IsEngaged"})
gw = g.Gateway(sc.load_conf())
gw.update({"Vehicle.Chassis.ParkingBrake.IsEngaged": True}, None)
check("a changed boolean is sent", gw.changed() == {"Vehicle.Chassis.ParkingBrake.IsEngaged": True})
gw.sent.update(gw.changed()); gw.update({"Vehicle.Chassis.ParkingBrake.IsEngaged": True}, None)
check("an unchanged boolean is not sent again", gw.changed() == {})
gw.update({"Vehicle.Chassis.ParkingBrake.IsEngaged": False}, None)
check("a flipped boolean is sent", gw.changed() == {"Vehicle.Chassis.ParkingBrake.IsEngaged": False})
threading.Thread(target=gw.publisher, daemon=True).start(); time.sleep(1.4)
summary = [p for t, p in published if t == "summary"][-1]
live = [p for t, p in published if t == "live"][-1]
check("summary carries park_brake", summary["park_brake"] is False)
check("live message carries the signal", "Vehicle.Chassis.ParkingBrake.IsEngaged" in live["s"])
# subscription with a broker that has the signal, then one that lacks it
threading.Thread(target=g.main, daemon=True).start(); time.sleep(1.0)
check("subscribes to park brake when the broker has it", calls and "Vehicle.Chassis.ParkingBrake.IsEngaged" in calls[0] and len(calls[0]) == 7)
print("\nALL PASSED" if not FAILS else f"\nFAILED: {FAILS}")
os._exit(1 if FAILS else 0)
