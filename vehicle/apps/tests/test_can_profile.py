#!/usr/bin/env python3
"""Tests for the CAN profile engine. Run: python3 vehicle/apps/tests/test_can_profile.py"""
import os
import random
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import can_profile as cp

FAILS = []


def check(name, ok):
    print(("PASS " if ok else "FAIL ") + name)
    ok or FAILS.append(name)


def raises(fn, text=""):
    try:
        fn()
    except cp.ProfileError as exc:
        return text in str(exc)
    return False


# The decoder of can-feeder 1.0.1, kept here as the reference the profile must reproduce.
GEARS = {0x00: 0, 0x01: 1, 0x03: -1}


def old_decode(data, kind, battery_scale=1.0):
    gear, b1, steer_raw, b4, soc, speed_raw = struct.unpack("<BBhBBH", bytes(data[:8]))
    throttle, brake = (b1, b4) if kind == "sim" else (0, 0)
    return {
        "Vehicle.Powertrain.Transmission.CurrentGear": GEARS.get(gear, 0),
        "Vehicle.OBD.ThrottlePosition": min(throttle, 100),
        "Vehicle.Chassis.SteeringWheel.Angle": int(round(steer_raw / 10.0)),
        "Vehicle.Chassis.Brake.PedalPosition": min(brake, 100),
        "Vehicle.Powertrain.TractionBattery.StateOfCharge.Current": float(min(soc * battery_scale, 100)),
        "Vehicle.Speed": round(speed_raw * 0.01 * 3.6, 2),
    }


P = cp.load("apm-dbw")
CORE = set(old_decode(bytes(8), "sim"))


def new_decode(data, kind, env=None):
    out = P.defaults_for(kind)
    out.update(P.decode(0x12910109, bytes(data), kind, env or {}))
    return {k: v for k, v in out.items() if k in CORE}


check("bundled profile loads", P.bitrate == 500000 and len(P.frames) == 2)
rnd = random.Random(7)
frames = [bytes(rnd.randrange(256) for _ in range(8)) for _ in range(30000)]
frames += [struct.pack("<BBhBBH", g, 0, s, 0, 50, 0) for g in range(256) for s in (-32768, -35, -25, -15, -5, -1, 0, 5, 15, 25, 35, 32767)]
frames += [struct.pack("<BBhBBH", 0, 0, 0, 0, 0, v) for v in range(0, 65536, 7)]
BY_DESIGN = {"Vehicle.Chassis.SteeringWheel.Angle", "Vehicle.Chassis.Brake.PedalPosition"}   # real bus: steering from Modbus, brake from its own frame
for kind in ("pcan", "sim"):
    skip = BY_DESIGN if kind == "pcan" else set()
    bad = [f.hex() for f in frames if {k: v for k, v in new_decode(f, kind).items() if k not in skip} != {k: v for k, v in old_decode(f, kind).items() if k not in skip}]
    check(f"same values as can-feeder 1.0.1 for {len(frames)} frames ({kind})", not bad)
    if bad:
        print("   first difference", bad[0], new_decode(bytes.fromhex(bad[0]), kind), old_decode(bytes.fromhex(bad[0]), kind))
half = [struct.pack("<BBhBBH", 1, 0, 0, 0, soc, 0) for soc in range(256)]
check("BATTERY_SCALE works like before", all({k: v for k, v in new_decode(f, "pcan", {"BATTERY_SCALE": "0.5"}).items() if k not in BY_DESIGN} == {k: v for k, v in old_decode(f, "pcan", 0.5).items() if k not in BY_DESIGN} for f in half))
check("real frame from the vehicle", P.decode(0x12910109, bytes.fromhex("01000002015f0000"), "pcan")["Vehicle.Powertrain.TractionBattery.StateOfCharge.Current"] == 95.0)

# new signals
f = bytearray(8); f[4] = 0x04
check("park brake bit (real bus)", P.decode(0x12910109, bytes(f), "pcan")["Vehicle.Chassis.ParkingBrake.IsEngaged"] is True)
f[4] = 0x02
check("other bits do not set park brake", P.decode(0x12910109, bytes(f), "pcan")["Vehicle.Chassis.ParkingBrake.IsEngaged"] is False)
check("simulator frames do not read park brake", "Vehicle.Chassis.ParkingBrake.IsEngaged" not in P.decode(0x12910109, bytes(f), "sim"))
BR = lambda b4, b5: bytes([0, 0, 0, 0, b4, b5, 0, 0])
check("brake released frame (byte4 01, byte5 00) = 0 %", P.decode(0x1826FF81, BR(0x01, 0x00), "pcan") == {"Vehicle.Chassis.Brake.PedalPosition": 0})
check("brake applied frame (byte4 00, byte5 FF) = 100 %", P.decode(0x1826FF81, BR(0x00, 0xFF), "pcan") == {"Vehicle.Chassis.Brake.PedalPosition": 100})
check("brake in between is scaled", P.decode(0x1826FF81, BR(0, 0x80), "pcan")["Vehicle.Chassis.Brake.PedalPosition"] == 50)
check("the old brake frame 0x12890812 is no longer read", P.decode(0x12890812, bytes(8), "pcan") == {})
check("brake frame ignored for the simulator", P.decode(0x1826FF81, BR(0, 0xFF), "sim") == {})
check("steering is not taken from CAN on the real bus", "Vehicle.Chassis.SteeringWheel.Angle" not in P.decode(0x12910109, bytes.fromhex("01000002015f0000"), "pcan"))
check("steering still comes from CAN for the simulator", P.decode(0x12910109, bytes.fromhex("01000002015f0000"), "sim")["Vehicle.Chassis.SteeringWheel.Angle"] == 51)
check("unknown frame id gives nothing", P.decode(0x123, bytes(8), "pcan") == {})
check("short frame gives nothing", P.decode(0x12910109, bytes(5), "pcan") == {} and P.decode(0x1826FF81, bytes(5), "pcan") == {})
check("filters cover both extended frames", {x["can_id"] for x in P.filters()} == {0x12910109, 0x1826FF81} and all(x["extended"] for x in P.filters()))
check("defaults only for the real bus", P.defaults_for("pcan") and not P.defaults_for("sim"))
check("dropping a signal removes it", "Vehicle.Chassis.ParkingBrake.IsEngaged" not in
      P.drop({"Vehicle.Chassis.ParkingBrake.IsEngaged"}).decode(0x12910109, bytes(8), "pcan"))

# engine features a new vehicle may need
doc = {"frames": [{"id": "0x123", "signals": [
    {"vss": "Vehicle.Speed", "start_bit": 4, "length": 12, "signed": True, "scale": 0.5, "offset": 1, "datatype": "float"},
    {"vss": "Vehicle.OBD.ThrottlePosition", "start_bit": 23, "length": 16, "byte_order": "big", "datatype": "int"}]}]}
q = cp.parse(doc)
check("standard 11-bit id detected", not q.frames[0].extended and q.filters()[0]["can_mask"] == 0x7FF)
raw12 = (-200) & 0xFFF
data = (raw12 << 4 | 0x5).to_bytes(2, "little") + (1234).to_bytes(2, "big") + bytes(4)
out = q.decode(0x123, data, "pcan")
check("12-bit signed field with scale and offset", out["Vehicle.Speed"] == -99.0)
check("big-endian 16-bit field", out["Vehicle.OBD.ThrottlePosition"] == 1234)

# validation
bad = lambda **k: (lambda: cp.parse({"frames": [{"id": k.pop("fid", "0x1"), "signals": [{"vss": "Vehicle.Speed", "start_bit": 0, "length": 8, **k}]}]}))
check("rejects bad vss path", raises(bad(vss="Speed"), "vss") or raises(lambda: cp.parse({"frames": [{"id": "1", "signals": [{"vss": "Speed", "start_bit": 0, "length": 8}]}]}), "vss"))
check("rejects field past 8 bytes", raises(bad(start_bit=60, length=8), "past byte 8"))
check("rejects zero length", raises(bad(length=0), "length"))
check("rejects unknown field (typos)", raises(bad(scal=2), "unknown field"))
check("rejects unknown datatype", raises(bad(datatype="string"), "datatype"))
check("rejects unknown source", raises(bad(source="usb"), "source"))
check("rejects zero divisor", raises(bad(divisor=0), "divisor"))
check("rejects bad frame id", raises(bad(fid="zz"), "id"))
check("rejects misaligned big endian", raises(bad(byte_order="big", start_bit=3, length=8), "big-endian"))
check("rejects empty profile", raises(lambda: cp.parse({"frames": []}), "frames"))
check("rejects duplicate frame ids", raises(lambda: cp.parse({"frames": [
    {"id": "0x1", "signals": [{"vss": "Vehicle.Speed", "start_bit": 0, "length": 8}]},
    {"id": "0x1", "signals": [{"vss": "Vehicle.Speed", "start_bit": 0, "length": 8}]}]}), "twice"))
check("rejects path tricks in profile names", raises(lambda: cp.load("../x"), "invalid") or raises(lambda: cp.load("a b"), "invalid"))
check("missing file reported", raises(lambda: cp.load("/nonexistent/p.json"), "cannot read"))

# Modbus section
check("profile has a Modbus steering register", P.modbus and P.modbus.host == "192.0.2.5" and P.modbus.registers[0].address == 0)
check("Modbus steering: 0xFF85 = -123 -> -12 degrees", P.modbus_values({0: bytes([0xFF, 0x85])}) == {"Vehicle.Chassis.SteeringWheel.Angle": -12})
check("Modbus steering: +30.0 degrees", P.modbus_values({0: (300).to_bytes(2, "big")}) == {"Vehicle.Chassis.SteeringWheel.Angle": 30})
check("registers not read are skipped", P.modbus_values({}) == {})
check("Modbus signals counted", len(P.signals()) == 9)
mb = lambda **k: (lambda: cp.parse({"frames": [{"id": "0x1", "signals": [{"vss": "Vehicle.Speed", "start_bit": 0, "length": 8}]}], "modbus": {"host": "192.0.2.5", "registers": [{"address": 0, "vss": "Vehicle.Speed", **k}], **k.pop("top", {})}}))
check("Modbus rejects start_bit in a register", raises(mb(start_bit=3), "16-bit"))
check("Modbus rejects bad host", raises(lambda: cp.parse({"frames": [{"id": "0x1", "signals": [{"vss": "Vehicle.Speed", "start_bit": 0, "length": 8}]}], "modbus": {"host": "bad host!", "registers": [{"address": 0, "vss": "Vehicle.Speed"}]}}), "host"))
check("Modbus rejects empty register list", raises(lambda: cp.parse({"frames": [{"id": "0x1", "signals": [{"vss": "Vehicle.Speed", "start_bit": 0, "length": 8}]}], "modbus": {"host": "192.0.2.1", "registers": []}}), "at least one"))
check("Modbus rejects too fast polling", raises(lambda: cp.parse({"frames": [{"id": "0x1", "signals": [{"vss": "Vehicle.Speed", "start_bit": 0, "length": 8}]}], "modbus": {"host": "192.0.2.1", "poll_hz": 500, "registers": [{"address": 0, "vss": "Vehicle.Speed"}]}}), "poll_hz"))
check("dropping a signal also drops its Modbus register", not P.drop({"Vehicle.Chassis.SteeringWheel.Angle"}).modbus.registers)
print("\nALL PASSED" if not FAILS else f"\nFAILED: {FAILS}")
sys.exit(1 if FAILS else 0)
