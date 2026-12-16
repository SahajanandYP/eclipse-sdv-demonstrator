#!/usr/bin/env python3
"""Converts a small DBC and checks that the profile decodes a frame like the DBC says. Run: python3 vehicle/apps/tests/test_dbc_tool.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import can_profile, dbc_to_profile as d
DBC = '''VERSION ""
BO_ 2458976521 Status: 8 DBW
 SG_ Gear : 0|8@1+ (1,0) [0|3] "" Vector__XXX
 SG_ Steer : 16|16@1- (0.1,0) [-500|500] "deg" Vector__XXX
 SG_ Speed : 48|16@1+ (0.01,0) [0|655] "m/s" Vector__XXX
 SG_ Unused : 8|8@1+ (1,0) [0|255] "" Vector__XXX
BO_ 291 Std: 2
 SG_ Level : 7|16@0+ (1,0) [0|65535] "" Vector__XXX
'''
frames = d.parse_dbc(DBC)
ok = frames[0]["id"] == 0x12910109 and frames[0]["extended"] and frames[1]["id"] == 291 and not frames[1]["extended"] and len(frames[0]["signals"]) == 4
print(("PASS" if ok else "FAIL"), "reads frame ids (extended bit) and signals")
prof = can_profile.parse(d.build(frames, {"Speed": {"vss": "Vehicle.Speed", "scale": 3.6, "round": 2}, "Steer": {"vss": "Vehicle.Chassis.SteeringWheel.Angle", "datatype": "int", "round": 0},
                                          "Level": {"vss": "Vehicle.OBD.ThrottlePosition", "datatype": "int"}}, "t"))
out = prof.decode(0x12910109, bytes.fromhex("0100000201000000") [:6] + (100).to_bytes(2, "little"), "pcan")
ok2 = out == {"Vehicle.Chassis.SteeringWheel.Angle": 51, "Vehicle.Speed": 3.6} and "Unused" not in str(prof)
print(("PASS" if ok2 else "FAIL"), "generated profile decodes like the DBC", out)
out3 = prof.decode(291, (1234).to_bytes(2, "big"), "pcan")
ok3 = out3 == {"Vehicle.OBD.ThrottlePosition": 1234}
print(("PASS" if ok3 else "FAIL"), "big-endian 11-bit frame", out3)
sys.exit(0 if ok and ok2 and ok3 else 1)
