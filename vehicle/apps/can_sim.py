#!/usr/bin/env python3
"""can-sim: simulated drive-by-wire vehicle on virtual CAN (vcan0).

Sends the APM DBW general status frame (extended id 0x12910109, 10 Hz) with the same byte layout
as the real vehicle, so everything downstream (feeder, KUKSA, apps, hub, phone) runs unchanged.

Byte layout:
  0     gear: 0x00 Park, 0x01 Drive, 0x03 Reverse
  1     throttle %          2-3  steering angle int16 LE, 0.1 deg/bit
  4     brake %             5    battery state of charge %
  6-7   speed uint16 LE, 0.01 m/s per bit (km/h = raw * 0.036)

Scenarios (sdv/fleet/<vid>/sim/cmd {"scenario": ...}): drive, idle, hard_brake, low_battery, can_silent
"""
import math
import struct
import threading
import time

import can

from sdvcommon import LocalBus, load_conf, setup_logging, topic

log = setup_logging("can-sim")
FRAME_ID = 0x12910109
PERIOD = 0.1


class Vehicle:
    def __init__(self):
        self.scenario = "drive"
        self.t = 0.0
        self.speed = 0.0
        self.steer = 0.0
        self.throttle = 0
        self.brake = 0
        self.gear = 0
        self.soc = 87.0

    def set_scenario(self, name: str):
        if name in ("drive", "idle", "hard_brake", "low_battery", "can_silent"):
            log.info("scenario -> %s", name)
            self.scenario = name
            self.t = 0.0
            if name == "low_battery":
                self.soc = min(self.soc, 16.0)

    def step(self, dt: float):
        self.t += dt
        t = self.t
        if self.scenario == "drive":
            # 60 s loop: park 8 s, drive & accelerate, cruise with steering, brake, park
            c = t % 60
            if c < 8:
                self.gear, target, self.steer = 0, 0.0, 0.0
            elif c < 50:
                self.gear = 1
                target = 6.0 if c < 40 else 0.0
                self.steer = 25.0 * math.sin((c - 8) / 6.0) if 15 < c < 40 else 0.0
            else:
                self.gear, target, self.steer = (1 if self.speed > 0.05 else 0), 0.0, 0.0
            self._approach(target, dt, accel=1.2, decel=2.0)
            self.soc = max(5.0, self.soc - 0.002 * self.speed * dt)
        elif self.scenario == "idle":
            self.gear, self.steer = 0, 0.0
            self._approach(0.0, dt, accel=1, decel=3)
        elif self.scenario == "hard_brake":
            self.gear = 1
            self._approach(0.0, dt, accel=1, decel=8)
            if self.speed < 0.05 and t > 3:
                self.gear = 0
        elif self.scenario == "low_battery":
            self.gear = 1 if (t % 30) > 5 else 0
            self._approach(3.0 if self.gear else 0.0, dt, accel=0.8, decel=2)
            self.soc = max(5.0, self.soc - 0.02 * dt)

    def _approach(self, target, dt, accel, decel):
        if self.speed < target:
            self.speed = min(target, self.speed + accel * dt)
            self.throttle, self.brake = 35, 0
        elif self.speed > target:
            self.speed = max(target, self.speed - decel * dt)
            self.throttle, self.brake = 0, (90 if decel >= 8 else 30)
        else:
            self.throttle, self.brake = (8 if target > 0 else 0), 0

    def frame(self) -> bytes:
        gear_byte = {0: 0x00, 1: 0x01, -1: 0x03}[self.gear]
        steer_raw = int(round(self.steer * 10))
        speed_raw = int(round(self.speed / 3.6 / 0.01))
        return struct.pack("<BBhBBH", gear_byte, int(self.throttle), steer_raw, int(self.brake),
                           int(round(self.soc)), speed_raw)


def main():
    conf = load_conf()
    sim = Vehicle()
    LocalBus(conf, "can-sim", [topic(conf, "sim/cmd")],
             lambda _t, p: sim.set_scenario((p or {}).get("scenario", "")))
    channel = conf["CAN_SIM"]
    while True:
        try:
            bus = can.Bus(interface="socketcan", channel=channel)
            break
        except OSError as exc:
            log.warning("cannot open %s (%s); retrying", channel, exc)
            time.sleep(3)
    log.info("simulating DBW status frames on %s", channel)
    next_t = time.monotonic()
    stop = threading.Event()
    while not stop.is_set():
        sim.step(PERIOD)
        if sim.scenario != "can_silent":
            try:
                bus.send(can.Message(arbitration_id=FRAME_ID, is_extended_id=True, data=sim.frame()))
            except can.CanError as exc:
                log.warning("send failed: %s", exc)
        next_t += PERIOD
        time.sleep(max(0.0, next_t - time.monotonic()))


if __name__ == "__main__":
    main()
