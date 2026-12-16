#!/usr/bin/env python3
"""vehicle-gateway: vehicle application that turns KUKSA (COVESA VSS) state into fleet messages.

Subscribes to VSS signals in the KUKSA Databroker and publishes to the local broker:
  live     changed signals only (deadbands), at most 20 Hz, plus a full keyframe every second
  summary  compact snapshot, 1 Hz, retained
  meta     software/CAN source info, retained, on start and on change
sdv-uplink forwards these to the hub over the vehicle's single internet connection.
"""
import threading
import time

from sdvcommon import LocalBus, load_conf, now_ms, os_version, setup_logging, topic

log = setup_logging("vehicle-gateway")
APP_VERSION = "1.0.0"

SIGNALS = {  # path -> deadband
    "Vehicle.Speed": 0.1,
    "Vehicle.Powertrain.TractionBattery.StateOfCharge.Current": 1.0,
    "Vehicle.Powertrain.Transmission.CurrentGear": 0,
    "Vehicle.Chassis.SteeringWheel.Angle": 1.0,
    "Vehicle.OBD.ThrottlePosition": 1.0,
    "Vehicle.Chassis.Brake.PedalPosition": 1.0,
    "Vehicle.Chassis.ParkingBrake.IsEngaged": 0,   # read-only status; only the real bus provides it
}
OPTIONAL = {"Vehicle.Chassis.ParkingBrake.IsEngaged"}   # skipped if the data broker does not know them
MIN_INTERVAL = 0.05   # 20 Hz cap
KEYFRAME = 1.0


class Gateway:
    def __init__(self, conf: dict):
        self.conf = conf
        self.lock = threading.Lock()
        self.state: dict = {}
        self.sent: dict = {}
        self.t_can = None
        self.seq = 0
        self.can = {"source": "none"}
        self.bus = LocalBus(conf, "vehicle-gateway", [topic(conf, "local/can")], self._on_local)

    def _on_local(self, _t, payload):
        if isinstance(payload, dict):
            changed = payload.get("source") != self.can.get("source")
            self.can = payload
            if changed:
                self.publish_meta()

    def publish_meta(self):
        self.bus.publish(topic(self.conf, "meta"), {
            "vid": self.conf["VEHICLE_ID"], "sw_version": os_version(),
            "apps": {"vehicle-gateway": APP_VERSION}, "can_source": self.can.get("source"),
            "t": now_ms()}, qos=1, retain=True)

    def update(self, values: dict, t_can):
        with self.lock:
            self.state.update(values)
            if t_can:
                self.t_can = t_can

    def changed(self) -> dict:
        out = {}
        for path, value in self.state.items():
            old = self.sent.get(path)
            band = SIGNALS.get(path, 0)
            if old is None or (band == 0 and value != old) or (band and abs(float(value) - float(old)) >= band):
                out[path] = value
        return out

    def publisher(self):
        last_live = last_key = last_summary = 0.0
        while True:
            time.sleep(MIN_INTERVAL)
            now = time.monotonic()
            with self.lock:
                keyframe = now - last_key >= KEYFRAME
                signals = dict(self.state) if keyframe else self.changed()
                t_can = self.t_can
            if signals and now - last_live >= MIN_INTERVAL:
                self.seq += 1
                self.bus.publish(topic(self.conf, "live"), {
                    "vid": self.conf["VEHICLE_ID"], "seq": self.seq, "key": keyframe,
                    "t": {"can": t_can, "pub": now_ms()}, "s": signals})
                with self.lock:
                    self.sent.update(signals)
                last_live = now
                if keyframe:
                    last_key = now
            if now - last_summary >= 1.0:
                s = self.state
                self.bus.publish(topic(self.conf, "summary"), {
                    "vid": self.conf["VEHICLE_ID"], "t": now_ms(),
                    "speed": s.get("Vehicle.Speed"),
                    "soc": s.get("Vehicle.Powertrain.TractionBattery.StateOfCharge.Current"),
                    "gear": s.get("Vehicle.Powertrain.Transmission.CurrentGear"),
                    "steer": s.get("Vehicle.Chassis.SteeringWheel.Angle"),
                    "park_brake": s.get("Vehicle.Chassis.ParkingBrake.IsEngaged"),
                    "can_source": self.can.get("source")}, retain=True)
                last_summary = now


def main():
    from kuksa_client.grpc import VSSClient  # imported here so the Velocitas app can reuse this module without it

    conf = load_conf()
    gw = Gateway(conf)
    gw.publish_meta()
    threading.Thread(target=gw.publisher, daemon=True).start()
    addr = (conf["KUKSA_HOST"], int(conf["KUKSA_PORT"]))
    use_optional = True
    while True:
        try:
            with VSSClient(*addr) as client:
                paths = [p for p in SIGNALS if use_optional or p not in OPTIONAL]
                log.info("subscribed to %d VSS signals at %s:%s", len(paths), *addr)
                for updates in client.subscribe_current_values(paths):
                    values, t_can = {}, None
                    for path, dp in updates.items():
                        if dp is None or dp.value is None:
                            continue
                        values[path] = dp.value
                        if getattr(dp, "timestamp", None):
                            t_can = int(dp.timestamp.timestamp() * 1000)
                    gw.update(values, t_can)
        except Exception as exc:  # databroker not up yet or restarted
            if use_optional and "not found" in str(exc).lower():
                use_optional = False   # an older data broker without the optional signals: keep the core ones working
                log.warning("data broker lacks an optional signal (%s); continuing without optional signals", exc)
            log.warning("KUKSA subscription ended (%s); retrying in 2 s", exc)
            time.sleep(2)


if __name__ == "__main__":
    main()
