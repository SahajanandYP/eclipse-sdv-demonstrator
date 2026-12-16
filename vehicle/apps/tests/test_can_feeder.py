#!/usr/bin/env python3
"""Runs can_feeder.main() against fake CAN, data broker and local bus. Run: python3 vehicle/apps/tests/test_can_feeder.py"""
import os, queue, sys, threading, time, types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import json, tempfile
sys.path.insert(0, HERE)
from fake_modbus import FakeModbus
dev = FakeModbus()
_p = json.load(open(os.path.join(HERE, "..", "profiles", "apm-dbw.json")))
_p["modbus"].update(host="127.0.0.1", port=dev.port, poll_hz=20)
_tmp = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False); json.dump(_p, _tmp); _tmp.close()
os.environ["CAN_PROFILE"] = os.environ.get("TEST_PROFILE", _tmp.name)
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
status = bytes.fromhex("01000002015f0000")          # gear 1, battery 95, speed 0; bytes 2-3 (CAN steering) are not used on the real bus
BRAKE = lambda released: bytes([0, 0, 0, 0, 0x01 if released else 0x00, 0x00 if released else 0xFF, 0, 0])
def last(key): 
    for w in reversed(writes):
        if key in w: return w[key]
STEER, BR = "Vehicle.Chassis.SteeringWheel.Angle", "Vehicle.Chassis.Brake.PedalPosition"
threading.Thread(target=can_feeder.main, daemon=True).start()
time.sleep(0.5)
check("listens with the profile's filters", {f["can_id"] for f in bus_filters["can0"]} == {0x12910109, 0x1826FF81})
frames["can0"].put(Msg(0x12910109, status)); frames["can0"].put(Msg(0x1826FF81, BRAKE(True))); time.sleep(1.6)
check("status frame writes the core signals", last("Vehicle.Speed") == 0.0 and last("Vehicle.Powertrain.TractionBattery.StateOfCharge.Current") == 95.0 and last("Vehicle.Powertrain.Transmission.CurrentGear") == 1)
check("steering comes from Modbus (-12.3 -> -12), not from CAN", last(STEER) == -12)
check("brake released = 0, throttle 0", last(BR) == 0 and last("Vehicle.OBD.ThrottlePosition") == 0)
check("park brake written as a bool", last("Vehicle.Chassis.ParkingBrake.IsEngaged") is False)
frames["can0"].put(Msg(0x1826FF81, BRAKE(False))); time.sleep(0.4)
frames["can0"].put(Msg(0x12910109, bytes.fromhex("0100000205ff0000"))); time.sleep(1.4)
check("brake applied frame = 100 %", last(BR) == 100)
check("park brake bit seen", last("Vehicle.Chassis.ParkingBrake.IsEngaged") is True)
check("source and Modbus state reported", any(p.get("source") == "pcan" and p.get("modbus") == "ok" for p in published))
dev.registers[0] = 0x0123; time.sleep(1.5)
frames["can0"].put(Msg(0x12910109, status)); time.sleep(1.2)
check("steering follows the Modbus register (29.1 -> 29)", last(STEER) == 29)
# Modbus device fails: CAN data must keep flowing
dev.mode = "hang"; n = len(writes)
for _ in range(4):
    frames["can0"].put(Msg(0x12910109, bytes.fromhex("01000002015f2c01"))); time.sleep(0.9)   # speed raw 300 -> 10.8 km/h
check("CAN data keeps flowing while Modbus hangs", last("Vehicle.Speed") == 10.8 and len(writes) > n)
check("Modbus failure reported", any(p.get("modbus") == "down" for p in published))
dev.mode = "ok"; dev.registers[0] = 0xFFFF; time.sleep(3.0)    # -1 -> -0.1 -> 0
frames["can0"].put(Msg(0x12910109, status)); time.sleep(1.2)
check("Modbus recovers by itself", last(STEER) == 0 and any(p.get("modbus") == "ok" for p in published[-6:]))
time.sleep(1.5)  # real bus silent for > 1 s: simulator may now be used
dev.registers[0] = 0x0064
frames["vcan0"].put(Msg(0x12910109, bytes([1, 40, 0x1e, 0x00, 25, 0x50, 0x10, 0x00]))); time.sleep(1.4)   # sim: throttle 40, steering 3, brake 25
check("simulator values used when the real bus is silent", last("Vehicle.OBD.ThrottlePosition") == 40 and last(BR) == 25)
check("Modbus values are not mixed into simulator data", writes[-1].get(STEER) == 3)
check("simulator does not write the park brake", "Vehicle.Chassis.ParkingBrake.IsEngaged" not in writes[-1])
dev.stop()
print("\nALL PASSED" if not FAILS else f"\nFAILED: {FAILS}")
sys.stdout.flush(); os._exit(1 if FAILS else 0)
