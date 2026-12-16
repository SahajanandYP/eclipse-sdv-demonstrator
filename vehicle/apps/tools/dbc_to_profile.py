#!/usr/bin/env python3
"""Turns the messages and signals of a DBC file into a CAN profile for can-feeder (a starting point to edit).

  python3 tools/dbc_to_profile.py vehicle.dbc --map mapping.json > profiles/my-vehicle.json
  python3 tools/dbc_to_profile.py vehicle.dbc --list                      # show what the DBC contains

mapping.json says which DBC signals become which VSS signals; signals not listed are left out:
  {"Speed_mps": {"vss": "Vehicle.Speed", "scale": 3.6, "round": 2, "datatype": "float"},
   "GearSel":   {"vss": "Vehicle.Powertrain.Transmission.CurrentGear", "map": {"0": 0, "1": 1, "3": -1}, "datatype": "int"}}
"scale" in the mapping MULTIPLIES the DBC scale (for example 3.6 to turn m/s into km/h). Other keys are copied as they are.
Limits: little-endian (Intel) signals and whole-byte big-endian (Motorola) signals; no multiplexed signals.
"""
import argparse
import json
import re
import sys

BO = re.compile(r"^BO_\s+(\d+)\s+(\w+)\s*:\s*(\d+)")
SG = re.compile(r"^\s*SG_\s+(\w+)\s*(?:m\d+M?|M)?\s*:\s*(\d+)\|(\d+)@([01])([+-])\s*\(([^,]+),([^)]+)\)")


def parse_dbc(text: str) -> list:
    frames, cur = [], None
    for line in text.splitlines():
        m = BO.match(line)
        if m:
            raw = int(m[1])
            cur = {"id": raw & 0x1FFFFFFF if raw & 0x80000000 else raw, "extended": bool(raw & 0x80000000),
                   "name": m[2], "dlc": int(m[3]), "signals": []}
            frames.append(cur)
            continue
        m = SG.match(line)
        if m and cur is not None:
            cur["signals"].append({"name": m[1], "start": int(m[2]), "length": int(m[3]), "little": m[4] == "1",
                                   "signed": m[5] == "-", "scale": float(m[6]), "offset": float(m[7])})
    return frames


def build(frames: list, mapping: dict, name: str) -> dict:
    out = []
    for f in frames:
        sigs = []
        for s in f["signals"]:
            if s["name"] not in mapping:
                continue
            extra = dict(mapping[s["name"]])
            factor = float(extra.pop("scale", 1.0))
            sig = {"vss": extra.pop("vss"), "start_bit": s["start"], "length": s["length"],
                   "byte_order": "little" if s["little"] else "big", "signed": s["signed"],
                   "scale": round(s["scale"] * factor, 9), "offset": s["offset"] * factor,
                   "comment": f"DBC {f['name']}.{s['name']}"}
            if sig["offset"] == 0:
                del sig["offset"]
            sig.update(extra)
            sigs.append(sig)
        if sigs:
            out.append({"id": hex(f["id"]), "extended": f["extended"], "min_length": min(f["dlc"], 8),
                        "comment": f["name"], "signals": sigs})
    return {"name": name, "bus": {"bitrate": 500000}, "frames": out}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dbc")
    ap.add_argument("--map", help="JSON file: DBC signal name -> {vss, ...}")
    ap.add_argument("--name", default="generated from DBC")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    frames = parse_dbc(open(a.dbc, encoding="utf-8", errors="replace").read())
    if a.list or not a.map:
        for f in frames:
            print(f"{hex(f['id']):12} {f['name']:30} {len(f['signals'])} signal(s)")
            for s in f["signals"]:
                print(f"    {s['name']:30} bit {s['start']}+{s['length']} {'LE' if s['little'] else 'BE'} x{s['scale']} +{s['offset']}")
        if not a.map:
            return
    print(json.dumps(build(frames, json.load(open(a.map)), a.name), indent=2))


if __name__ == "__main__":
    sys.exit(main())
