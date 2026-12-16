#!/usr/bin/env python3
"""CAN profile: a file that says which CAN frames to read and how their bytes become COVESA VSS signals.

A new vehicle with different CAN ids or signal layout needs a new profile file, not new code.
Signals are described the way a DBC file describes them (start bit, length, byte order, sign, scale, offset).

Profile format (JSON):
  {"name": "...", "bus": {"bitrate": 500000},
   "defaults": {"pcan": {"Vehicle.OBD.ThrottlePosition": 0}},          # values used until a frame provides them
   "frames": [{"id": "0x12910109", "extended": true, "min_length": 8, "signals": [
       {"vss": "Vehicle.Speed", "start_bit": 48, "length": 16, "byte_order": "little", "signed": false,
        "scale": 0.036, "offset": 0, "round": 2, "datatype": "float", "min": 0, "max": 300,
        "map": {"0": 0, "1": 1}, "map_default": 0,       # enum: raw value -> value
        "divisor": 10,                                    # alternative to scale: raw / divisor
        "scale_env": "BATTERY_SCALE",                     # multiplies scale by an environment variable
        "source": "pcan",                                 # only for the real bus ("pcan"), the simulator ("sim"), or "any"
        "optional": true}]}]}                             # dropped (with a warning) if the data broker does not know the path

Signals that are not on CAN can come from a Modbus TCP device (read only; function 0x03 holding registers):
  "modbus": {"host": "192.0.2.5", "port": 502, "unit": 1, "poll_hz": 10, "timeout_s": 1.0,
             "registers": [{"address": 0, "count": 1, "signed": true, "divisor": 10, "vss": "Vehicle.Chassis.SteeringWheel.Angle",
                            "datatype": "int", "round": 0}]}
  A register is 16 bits, big endian; "count" 2 reads a 32-bit value. The signal fields (scale, offset, round, min, max, map,
  datatype) are the same as for CAN signals. Modbus values are used only while the real CAN bus is active.

Check a profile:        python3 can_profile.py check profiles/apm-dbw.json
Decode a frame by hand: python3 can_profile.py decode profiles/apm-dbw.json 0x12910109 0100330001556400 pcan
"""
import json
import os
import re
import sys
from dataclasses import dataclass, field

HERE = os.path.dirname(os.path.abspath(__file__))
VSS_PATH = re.compile(r"^Vehicle(\.[A-Za-z0-9_]+)+$")
SOURCES = ("any", "pcan", "sim")
DATATYPES = ("int", "float", "bool")


class ProfileError(ValueError):
    pass


@dataclass(frozen=True)
class Signal:
    vss: str
    start_bit: int
    length: int
    byte_order: str = "little"
    signed: bool = False
    scale: float = 1.0
    divisor: float | None = None
    offset: float = 0.0
    rounding: int | None = None
    datatype: str = "float"
    minimum: float | None = None
    maximum: float | None = None
    value_map: dict | None = None
    map_default: object = 0
    scale_env: str | None = None
    source: str = "any"
    optional: bool = False


@dataclass(frozen=True)
class Frame:
    id: int
    extended: bool
    min_length: int
    signals: tuple


@dataclass(frozen=True)
class ModbusRegister:
    address: int
    count: int
    signal: Signal


@dataclass(frozen=True)
class Modbus:
    host: str
    port: int
    unit: int
    poll_hz: float
    timeout_s: float
    registers: tuple


@dataclass
class Profile:
    name: str
    bitrate: int
    frames: tuple
    defaults: dict = field(default_factory=dict)
    path: str = ""
    modbus: object = None

    def frame_ids(self) -> set:
        return {f.id for f in self.frames}

    def filters(self) -> list:
        """python-can receive filters: only the frames of this profile reach the feeder."""
        return [{"can_id": f.id, "can_mask": 0x1FFFFFFF if f.extended else 0x7FF, "extended": f.extended}
                for f in self.frames]

    def signals(self) -> list:
        sigs = [s for f in self.frames for s in f.signals]
        if self.modbus:
            sigs += [r.signal for r in self.modbus.registers]
        return sigs

    def modbus_values(self, raw: dict, env=None) -> dict:
        """{vss: value} from raw register bytes ({address: bytes}); registers that were not read are skipped."""
        env = os.environ if env is None else env
        return {r.signal.vss: _value(r.signal, raw[r.address], env) for r in (self.modbus.registers if self.modbus else ())
                if r.address in raw}

    def defaults_for(self, source: str) -> dict:
        return dict(self.defaults.get(source, {}))

    def drop(self, paths: set) -> "Profile":
        frames = tuple(Frame(f.id, f.extended, f.min_length, tuple(s for s in f.signals if s.vss not in paths))
                       for f in self.frames)
        defaults = {k: {p: v for p, v in d.items() if p not in paths} for k, d in self.defaults.items()}
        modbus = self.modbus
        if modbus:
            modbus = Modbus(modbus.host, modbus.port, modbus.unit, modbus.poll_hz, modbus.timeout_s,
                            tuple(r for r in modbus.registers if r.signal.vss not in paths))
        return Profile(self.name, self.bitrate, frames, defaults, self.path, modbus)

    def decode(self, arbitration_id: int, data: bytes, source: str, env=None) -> dict:
        """Values for the signals of this frame ({} if the frame is not in the profile or too short)."""
        env = os.environ if env is None else env
        out = {}
        for f in self.frames:
            if f.id != arbitration_id:
                continue
            if len(data) < f.min_length:
                return {}
            for s in f.signals:
                if s.source in ("any", source):
                    out[s.vss] = _value(s, data, env)
        return out


def _raw(s: Signal, data: bytes) -> int:
    if s.byte_order == "little":
        value = (int.from_bytes(data[:8], "little") >> s.start_bit) & ((1 << s.length) - 1)
    else:  # big endian (Motorola): byte-aligned fields only; start_bit is the most significant bit
        first = s.start_bit // 8
        value = int.from_bytes(data[first:first + s.length // 8], "big")
    if s.signed and value >= 1 << (s.length - 1):
        value -= 1 << s.length
    return value


def _value(s: Signal, data: bytes, env) -> object:
    raw = _raw(s, data)
    if s.value_map is not None:
        mapped = s.value_map.get(str(raw), s.map_default)
        return bool(mapped) if s.datatype == "bool" else int(mapped) if s.datatype == "int" else float(mapped)
    if s.datatype == "bool":
        return raw != 0
    if s.divisor:
        x = raw / s.divisor
    else:
        scale = s.scale * float(env.get(s.scale_env) or 1.0) if s.scale_env else s.scale
        x = raw * scale
    x += s.offset
    if s.rounding is not None:
        x = round(x, s.rounding)
    if s.minimum is not None:
        x = max(x, s.minimum)
    if s.maximum is not None:
        x = min(x, s.maximum)
    return int(round(x)) if s.datatype == "int" else float(x)


def _num(v, where, what="number"):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ProfileError(f"{where}: {what} expected")
    return v


def _signal(raw: dict, where: str) -> Signal:
    if not isinstance(raw, dict):
        raise ProfileError(f"{where}: signal must be an object")
    unknown = set(raw) - {"vss", "start_bit", "length", "byte_order", "signed", "scale", "divisor", "offset", "round",
                          "datatype", "min", "max", "map", "map_default", "scale_env", "source", "optional", "comment"}
    if unknown:
        raise ProfileError(f"{where}: unknown field(s) {sorted(unknown)}")
    vss = raw.get("vss")
    if not isinstance(vss, str) or not VSS_PATH.match(vss):
        raise ProfileError(f"{where}: 'vss' must be a path like Vehicle.Speed")
    where = f"{where} {vss}"
    start, length = _num(raw.get("start_bit"), where, "start_bit"), _num(raw.get("length"), where, "length")
    if not (isinstance(start, int) and isinstance(length, int) and 0 <= start < 64 and 1 <= length <= 32):
        raise ProfileError(f"{where}: start_bit 0-63 and length 1-32 (whole numbers) expected")
    order = raw.get("byte_order", "little")
    if order not in ("little", "big"):
        raise ProfileError(f"{where}: byte_order must be little or big")
    if order == "little" and start + length > 64:
        raise ProfileError(f"{where}: field runs past byte 8")
    if order == "big" and not (start % 8 == 7 and length % 8 == 0 and start // 8 + length // 8 <= 8):
        raise ProfileError(f"{where}: big-endian fields must be whole bytes starting at the most significant bit (7, 15, ...)")
    datatype = raw.get("datatype", "float")
    if datatype not in DATATYPES:
        raise ProfileError(f"{where}: datatype must be one of {DATATYPES}")
    source = raw.get("source", "any")
    if source not in SOURCES:
        raise ProfileError(f"{where}: source must be one of {SOURCES}")
    vmap = raw.get("map")
    if vmap is not None and (not isinstance(vmap, dict) or not all(isinstance(k, str) and k.lstrip("-").isdigit() for k in vmap)):
        raise ProfileError(f"{where}: 'map' must map raw numbers (as text) to values")
    divisor = raw.get("divisor")
    if divisor is not None and (_num(divisor, where, "divisor") == 0):
        raise ProfileError(f"{where}: divisor cannot be 0")
    rounding = raw.get("round")
    if rounding is not None and not (isinstance(rounding, int) and 0 <= rounding <= 6):
        raise ProfileError(f"{where}: round must be 0-6")
    env = raw.get("scale_env")
    if env is not None and not (isinstance(env, str) and re.fullmatch(r"[A-Z][A-Z0-9_]*", env)):
        raise ProfileError(f"{where}: scale_env must be an environment variable name")
    return Signal(vss=vss, start_bit=start, length=length, byte_order=order, signed=bool(raw.get("signed", False)),
                  scale=float(_num(raw.get("scale", 1.0), where, "scale")), divisor=divisor,
                  offset=float(_num(raw.get("offset", 0.0), where, "offset")), rounding=rounding, datatype=datatype,
                  minimum=raw.get("min"), maximum=raw.get("max"), value_map=vmap, map_default=raw.get("map_default", 0),
                  scale_env=env, source=source, optional=bool(raw.get("optional", False)))


def _modbus(raw) -> "Modbus | None":
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ProfileError("modbus must be an object")
    host, port, unit = raw.get("host"), raw.get("port", 502), raw.get("unit", 1)
    if not (isinstance(host, str) and re.fullmatch(r"[A-Za-z0-9.-]{1,100}", host)):
        raise ProfileError("modbus.host must be an address such as 192.0.2.5")
    if not (isinstance(port, int) and 1 <= port <= 65535 and isinstance(unit, int) and 0 <= unit <= 255):
        raise ProfileError("modbus.port must be 1-65535 and modbus.unit 0-255")
    hz, timeout = _num(raw.get("poll_hz", 10), "modbus", "poll_hz"), _num(raw.get("timeout_s", 1.0), "modbus", "timeout_s")
    if not (0.2 <= hz <= 20 and 0.1 <= timeout <= 5):
        raise ProfileError("modbus.poll_hz must be 0.2-20 and timeout_s 0.1-5")
    regs, seen = [], set()
    for n, r in enumerate(raw.get("registers") or [], 1):
        where = f"modbus register {n}"
        if not isinstance(r, dict):
            raise ProfileError(f"{where}: must be an object")
        addr, count = r.get("address"), r.get("count", 1)
        if not (isinstance(addr, int) and 0 <= addr <= 65535 and count in (1, 2)):
            raise ProfileError(f"{where}: address 0-65535 and count 1 or 2 expected")
        if addr in seen:
            raise ProfileError(f"{where}: address {addr} listed twice")
        seen.add(addr)
        fields = {k: v for k, v in r.items() if k not in ("address", "count")}
        if "start_bit" in fields or "length" in fields or "byte_order" in fields:
            raise ProfileError(f"{where}: registers are always 16-bit big endian; do not set start_bit, length or byte_order")
        regs.append(ModbusRegister(addr, count, _signal({**fields, "start_bit": 7, "length": 16 * count, "byte_order": "big"}, where)))
    if not regs:
        raise ProfileError("modbus needs at least one register")
    return Modbus(host, port, unit, float(hz), float(timeout), tuple(regs))


def parse(doc: dict, path: str = "") -> Profile:
    if not isinstance(doc, dict) or not isinstance(doc.get("frames"), list) or not doc["frames"]:
        raise ProfileError("a profile needs a non-empty 'frames' list")
    frames, seen = [], set()
    for n, fr in enumerate(doc["frames"], 1):
        where = f"frame {n}"
        try:
            fid = int(str(fr["id"]), 0)
        except (KeyError, ValueError):
            raise ProfileError(f"{where}: 'id' must be a number such as 0x12910109") from None
        extended = bool(fr.get("extended", fid > 0x7FF))
        if not 0 <= fid <= (0x1FFFFFFF if extended else 0x7FF):
            raise ProfileError(f"{where}: id out of range")
        if fid in seen:
            raise ProfileError(f"{where}: id {hex(fid)} appears twice (put all its signals in one frame entry)")
        seen.add(fid)
        sigs = fr.get("signals")
        if not isinstance(sigs, list) or not sigs:
            raise ProfileError(f"{where}: needs a non-empty 'signals' list")
        signals = tuple(_signal(s, f"{where} {hex(fid)}") for s in sigs)
        need = max((s.start_bit // 8 + (s.length + 7) // 8 if s.byte_order == "big" else (s.start_bit + s.length + 7) // 8)
                   for s in signals)
        minimum = fr.get("min_length", need)
        if not (isinstance(minimum, int) and need <= minimum <= 8):
            raise ProfileError(f"{where}: min_length must be {need}-8")
        frames.append(Frame(fid, extended, minimum, signals))
    defaults = doc.get("defaults", {})
    if not isinstance(defaults, dict) or any(k not in SOURCES for k in defaults):
        raise ProfileError("'defaults' must be keyed by pcan, sim or any")
    bitrate = (doc.get("bus") or {}).get("bitrate", 500000)
    if not isinstance(bitrate, int) or bitrate <= 0:
        raise ProfileError("bus.bitrate must be a positive whole number")
    return Profile(str(doc.get("name", "unnamed"))[:80], bitrate, tuple(frames), defaults, path, _modbus(doc.get("modbus")))


def load(name_or_path: str) -> Profile:
    """A bundled profile by name (profiles/<name>.json) or a path to a JSON file."""
    path = name_or_path
    if "/" not in name_or_path and not name_or_path.endswith(".json"):
        if not re.fullmatch(r"[A-Za-z0-9._-]+", name_or_path):
            raise ProfileError("invalid profile name")
        path = os.path.join(HERE, "profiles", name_or_path + ".json")
    try:
        with open(path, encoding="utf-8") as fh:
            return parse(json.load(fh), path)
    except OSError as exc:
        raise ProfileError(f"cannot read profile {path}: {exc.strerror}") from exc
    except json.JSONDecodeError as exc:
        raise ProfileError(f"{path} is not valid JSON: {exc}") from exc


def _cli(argv: list) -> int:
    if len(argv) >= 2 and argv[0] == "check":
        p = load(argv[1])
        print(f"OK: {p.name}: {len(p.frames)} frame(s), {len(p.signals())} signal(s), bitrate {p.bitrate}")
        for f in p.frames:
            for s in f.signals:
                print(f"  {hex(f.id):12} {s.vss:62} bits {s.start_bit}+{s.length} {s.byte_order} source={s.source}"
                      + (" optional" if s.optional else ""))
        if p.modbus:
            print(f"  modbus {p.modbus.host}:{p.modbus.port} unit {p.modbus.unit}, {p.modbus.poll_hz} Hz (read only)")
            for r in p.modbus.registers:
                print(f"  register {r.address:<5} x{r.count} {r.signal.vss}")
        return 0
    if len(argv) >= 4 and argv[0] == "decode":
        p = load(argv[1])
        out = p.decode(int(argv[2], 0), bytes.fromhex(argv[3]), argv[4] if len(argv) > 4 else "pcan")
        print(json.dumps(out, indent=2) if out else "no signals decoded (unknown frame id or frame too short)")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(_cli(sys.argv[1:]))
    except ProfileError as exc:
        print(f"Profile error: {exc}")
        sys.exit(1)
