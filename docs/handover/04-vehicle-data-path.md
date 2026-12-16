# 4. Vehicle data path

## 4.1 From wire to signal
```
 CAN frames (0x12910109, 0x1826FF81) ─┐
                                       ├─► can-feeder ──► KUKSA Databroker ──► vehicle-gateway ──► local MQTT ──► uplink ──► hub
 Modbus TCP 192.0.2.5:502 (steering)┘     (profile)         (VSS values)        (live, summary)
```
The values are COVESA VSS signals:

| Signal | Unit | Source on the APM vehicle |
|---|---|---|
| `Vehicle.Speed` | km/h | CAN 0x12910109 bytes 6-7, 0.01 m/s converted |
| `Vehicle.Powertrain.TractionBattery.StateOfCharge.Current` | % | CAN 0x12910109 byte 5 |
| `Vehicle.Powertrain.Transmission.CurrentGear` | -1, 0, 1 | CAN 0x12910109 byte 0 (0 neutral, 1 forward, 3 reverse) |
| `Vehicle.Chassis.SteeringWheel.Angle` | degrees | **Modbus** register 0, signed 16-bit big endian, tenths of a degree |
| `Vehicle.Chassis.Brake.PedalPosition` | % | CAN 0x1826FF81 byte 5: 0x00 released = 0, 0xFF applied = 100 (the vehicle reports a state, not a pedal position) |
| `Vehicle.Chassis.ParkingBrake.IsEngaged` | bool | CAN 0x12910109 byte 4 bit 2 (reported by the vehicle side; not yet compared with the physical brake) |
| `Vehicle.OBD.ThrottlePosition` | % | Not available on the real vehicle (always 0); the simulator provides it |

Findings that shaped the mapping (all recorded because earlier assumptions were wrong): bytes 2-3 of 0x12910109 do **not**
change on this vehicle, so steering comes from Modbus; frame 0x12890812 was believed to be the brake pedal but stays constant,
so the brake comes from 0x1826FF81; the accelerator pedal frame has not been identified.

## 4.2 CAN profiles
The feeder does not contain a vehicle's layout. It reads a **profile** (JSON, chosen with `CAN_PROFILE`, default `apm-dbw`):
frames, signals described like a DBC file (start bit, length, byte order, sign, scale, offset), enum maps, bit flags,
rounding and limits, per-source rules (real bus, simulator), defaults until a frame is seen, optional signals, and a Modbus section.
Everything is validated when loaded; a broken profile stops the feeder (no data) instead of producing wrong values.

| Concern | Behaviour |
|---|---|
| Real bus wins | While the real interface delivered a frame in the last second, simulator frames are ignored; otherwise the simulator is used |
| Source reset | When the source changes, values start again from that source's defaults |
| Optional signals | If the data broker does not know an optional signal it is dropped with a warning; core signals are never affected |
| Writes | Changed values at once and the complete set every second (less load, less lag) |
| Modbus | Read only (function 0x03 holding registers; there is no write code), polled at 10 Hz, 1 s timeout, backoff on failure. Used only while the real bus is active. If the device does not answer, steering stops updating and everything else continues |
| Status | The feeder publishes `local/can` (source, frame counters, Modbus state) for the gateway, diagnostics agent and cockpit |
| Compatibility | The profile reproduces can-feeder 1.0.1's values on 42 435 frames, apart from the signals deliberately changed |

**Adding a vehicle model** (full steps in `docs/CAN-PROFILES.md`): record the bus or take the DBC; convert with
`tools/dbc_to_profile.py` plus a small mapping, or edit by hand; check offline with `can_profile.py check` and `decode`;
bake the profile into a feeder image, give it a version, and publish it from the console. The profile engine does not
cover multiplexed signals, CAN FD, or Modbus writes.

## 4.3 Gateway
The **vehicle-gateway** (Eclipse Velocitas) subscribes to seven signals and publishes on the local broker:
`live` (changed signals with dead-bands, at most 20 per second, plus a full keyframe every second), `summary` (1 Hz, retained: speed,
battery, gear, steering, park brake, CAN source), and `meta`. It never writes to the data broker. The gateway forwards only this fixed
signal list: a signal outside it reaches the data broker but not the hub until the gateway is extended.

## 4.4 Cockpit
The cockpit app draws speed, battery, gear and steering on the VM screen from the local messages and serves a web view on port 8090.
It needs no internet. It redraws only changed rows to keep the display responsive.

## 4.5 Known data-quality limits
- The CAN timestamp the gateway reports (`latency_ms`) lags by minutes; it appears to reflect the last value change, not the last frame.
  It is not shown to users. Stored history uses the hub's receive time.
- When a source disappears the data broker keeps the last values and the gateway keeps sending them; `can_source = none` and the
  fault F-CAN-SILENT mark the data as stale. Consumers must check the source (the owner app and health report do).
- Throttle is not available; the park brake is unverified; the brake is binary.
