# CAN profiles: adding a vehicle with different CAN frames

can-feeder 1.0.2 reads a **profile file** instead of fixed code. Bundled profile: `vehicle/apps/profiles/apm-dbw.json`
(selected by default; `CAN_PROFILE` chooses another by name or path). Engine: `vehicle/apps/can_profile.py`.

## New vehicle, step by step
1. **Record the bus** on the vehicle: `candump -L can0` while driving, braking, steering. Or take the vehicle's DBC file.
2. **Write the profile**:
   - From a DBC: `python3 vehicle/apps/tools/dbc_to_profile.py vehicle.dbc --list`, then write a `mapping.json`
     (DBC signal -> VSS path) and run `... --map mapping.json > vehicle/apps/profiles/<name>.json`.
   - By hand: copy `apm-dbw.json` and edit frame ids, start bits, lengths, scale.
3. **Check it without a vehicle**:
   - `python3 vehicle/apps/can_profile.py check vehicle/apps/profiles/<name>.json`
   - `python3 vehicle/apps/can_profile.py decode vehicle/apps/profiles/<name>.json 0x<id> <hex bytes> pcan`
   Compare with what the vehicle shows. Wrong or unknown fields are rejected with a clear message.
4. **Ship it**: build the can-feeder image with the profile inside, give it a version, add
   `vehicle/releases/can-feeder-<version>/can-feeder.json`, and push it from the fleet console (Updates). To make that
   image use the new profile, set it as the default in `can_feeder.py` (`PROFILE_NAME`) or add `--e=CAN_PROFILE=<name>`
   to the manifest `args`. A vehicle with a broken profile stops its feeder and reports "no data" instead of sending
   wrong values.

## What a profile can express
Frames (11 or 29 bit ids), signals by start bit and length, little-endian, whole-byte big-endian, signed values, scale and
offset (or a divisor), rounding, minimum and maximum, enum maps (raw value to value), bit flags as booleans, values
only for the real bus or only for the simulator, defaults until a frame has been seen, and optional signals that are
dropped with a warning if the data broker does not know them. `BATTERY_SCALE` still multiplies the battery signal.

## Limits
- Nothing here changes the **signals** the platform understands. The gateway forwards a fixed list: speed, battery,
  gear, steering, throttle, brake, plus park brake (gateway 1.1.1). Other signals reach the vehicle's data broker but
  **not the hub or the app** until `vehicle_gateway.py` (and the Velocitas variant) get the new signal added.
- Every signal needs a path that exists in the data broker's VSS file. Custom signals (for example emergency stop)
  need a change to the data broker's startup in the OS image.
- Not supported: multiplexed signals, CAN FD, Modbus writes or coils in profiles (the client can read coils; no profile field uses them yet).
- Bitrate and listen-only mode come from `sdv.conf` (`CAN_BITRATE`), not from the profile.

## Modbus (steering on the APM vehicle)
A profile can name a Modbus TCP device whose holding registers are read (function 0x03, read only; there is no code for
writing). The APM steering angle is register 0 of 192.0.2.5:502, a signed 16-bit big-endian value in tenths of a degree.
The feeder polls at the profile's `poll_hz`, and a device that does not answer only means "no steering update": CAN data
keeps flowing and the local status message reports `"modbus": "down"`. Modbus values are used only while the real CAN
bus is active, never together with simulator data. The device address is part of the profile, so a vehicle with a different
controller needs its own profile (or image).

## APM profile (what is read, what is not)
Read: gear, battery, speed from 0x12910109; **steering from Modbus** (CAN bytes 2-3 do not change on this vehicle);
**brake** from frame 0x1826FF81 byte 5 (0x00 released = 0 %, 0xFF applied = 100 %: the vehicle reports applied or released);
**park brake** (0x12910109 byte 4 bit 2, read-only status, still to be checked against the real brake).
Not read: emergency stop and stop flag (no standard signal), the brake commanded by automatic mode (0x12280797), accelerator
pedal (not identified). Throttle stays 0. Frame 0x12890812 was tried as a brake pedal and does not change when the brake is
applied, so it is no longer read. Several vehicle-side findings have already needed correction, so check each signal in
the app after every update.

## Tests
`python3 vehicle/apps/tests/test_can_profile.py` (also proves the profile gives the same values as can-feeder 1.0.1 on
42 435 frames), `test_can_feeder.py`, `test_can_feeder_unknown.py`, `test_modbus_client.py`, `test_vehicle_gateway.py`, `test_dbc_tool.py`.
