#!/usr/bin/env python3
"""can-feeder: reads CAN frames described by a vehicle PROFILE and writes COVESA VSS signals into the KUKSA Databroker.

The profile (profiles/<name>.json, chosen with the CAN_PROFILE environment variable, default apm-dbw) says which frames to
read and how their bytes become signals, so a new vehicle needs a new profile file, not new code (see can_profile.py).
Signals that are not on CAN (steering on the APM vehicle) are read from a Modbus TCP device named in the profile (read only).
Listens on the real CAN interface (PEAK PCAN-USB, CAN_REAL) and the simulator (CAN_SIM, vcan0).
Real CAN wins whenever it has delivered a frame in the last second; otherwise the simulator is used.
The active source is published locally on sdv/fleet/<vid>/local/can (retained) for the gateway and diagnostics.
"""
import os
import sys
import threading
import time

import can
from kuksa_client.grpc import Datapoint, VSSClient
from kuksa_client.grpc import VSSClientError

import can_profile
import modbus_client
from sdvcommon import LocalBus, load_conf, setup_logging, topic

log = setup_logging("can-feeder")
APP_VERSION = "1.0.3"
PROFILE_NAME = os.environ.get("CAN_PROFILE") or "apm-dbw"


def load_profile():
    try:
        profile = can_profile.load(PROFILE_NAME)
    except can_profile.ProfileError as exc:
        log.error("CAN profile %r is not usable, stopping so that no wrong data is sent: %s", PROFILE_NAME, exc)
        sys.exit(2)
    log.info("can-feeder %s with profile %r (%s): %d frame(s), %d signal(s)", APP_VERSION, profile.name, PROFILE_NAME,
             len(profile.frames), len(profile.signals()))
    return profile


def broker_knows(client, path):
    """True/False if the data broker has the signal; None if it cannot be checked (then the signal is kept)."""
    try:
        client.get_metadata([path])
        return True
    except VSSClientError as exc:
        text = str(getattr(exc, "error", exc)).lower()
        return False if ("404" in text or "not found" in text or "not_found" in text) else None
    except Exception:  # an API difference must never stop the feeder
        return None


def drop_unknown_optional(client, profile):
    """Optional signals the data broker does not know are dropped once, with a warning: they must not stop the others."""
    unknown = set()
    for s in profile.signals():
        if s.optional and s.vss not in unknown and broker_knows(client, s.vss) is False:
            unknown.add(s.vss)
            log.warning("the data broker has no signal %s: it is not written (profile %r)", s.vss, profile.name)
    return profile.drop(unknown) if unknown else profile


class Source:
    def __init__(self, channel: str, filters: list):
        self.channel = channel
        self.filters = filters
        self.bus = None
        self.last_frame = 0.0
        self.frames = 0

    def open(self) -> bool:
        if self.bus is not None:
            return True
        if not os.path.exists(f"/sys/class/net/{self.channel}"):
            return False
        try:
            self.bus = can.Bus(interface="socketcan", channel=self.channel,
                               can_filters=self.filters)
            log.info("listening on %s", self.channel)
            return True
        except OSError as exc:
            log.debug("cannot open %s: %s", self.channel, exc)
            return False

    def close(self):
        if self.bus is not None:
            try:
                self.bus.shutdown()
            except Exception:
                pass
        self.bus = None


def main():
    conf = load_conf()
    profile = load_profile()
    if str(profile.bitrate) != str(conf.get("CAN_BITRATE", profile.bitrate)):
        log.warning("profile bitrate %s differs from CAN_BITRATE %s in sdv.conf: the interface uses sdv.conf",
                    profile.bitrate, conf.get("CAN_BITRATE"))
    local = LocalBus(conf, "can-feeder")
    real, sim = Source(conf["CAN_REAL"], profile.filters()), Source(conf["CAN_SIM"], profile.filters())
    kuksa_addr = (conf["KUKSA_HOST"], int(conf["KUKSA_PORT"]))
    lock = threading.Lock()
    latest = {"source": None, "values": None, "t": 0}
    prof = {"p": profile}        # replaced once if the data broker lacks an optional signal
    ids = profile.frame_ids()
    mod = {"values": {}, "t": 0.0, "state": "off" if not profile.modbus else "starting"}

    def modbus_reader():
        """Polls the Modbus device. Failures only mean "no Modbus values": CAN data keeps flowing."""
        cfg = profile.modbus
        client = modbus_client.ModbusTcp(cfg.host, cfg.port, cfg.unit, cfg.timeout_s)
        failures = 0
        while True:
            started = time.time()
            try:
                regs = prof["p"].modbus.registers
                raw = {r.address: client.read_holding(r.address, r.count) for r in regs}
                mod["values"], mod["t"] = prof["p"].modbus_values(raw), time.time()
                if mod["state"] != "ok":
                    log.info("Modbus device %s:%s answers (%d register(s))", cfg.host, cfg.port, len(raw))
                mod["state"], failures = "ok", 0
            except (OSError, ValueError, KeyError) as exc:
                failures += 1
                if mod["state"] != "down":
                    log.warning("Modbus %s:%s not readable (%s); retrying", cfg.host, cfg.port, exc)
                mod["state"] = "down"
                time.sleep(min(5.0, 0.5 * 2 ** min(failures, 4)))
                continue
            time.sleep(max(0.0, 1.0 / cfg.poll_hz - (time.time() - started)))

    def reader(src: Source, kind: str):
        while True:
            if not src.open():
                time.sleep(2)
                continue
            try:
                msg = src.bus.recv(timeout=1.0)
            except (can.CanError, OSError) as exc:
                log.warning("%s read error (%s); reopening", src.channel, exc)
                src.close()
                time.sleep(1)
                continue
            if msg is None or msg.arbitration_id not in ids:
                continue
            part = prof["p"].decode(msg.arbitration_id, bytes(msg.data), kind)
            if not part:
                continue  # too short or not meant for this source
            src.last_frame, src.frames = time.time(), src.frames + 1
            real_active = (time.time() - real.last_frame) < 1.0
            if kind == "sim" and real_active:
                continue  # real CAN has priority
            with lock:
                # a new dict each time: the writer reads it without holding the lock
                values = prof["p"].defaults_for(kind) if (latest["source"] != kind or latest["values"] is None) else dict(latest["values"])
                values.update(part)
                latest.update(source=kind, values=values, t=int(msg.timestamp * 1000))

    if profile.modbus:
        threading.Thread(target=modbus_reader, daemon=True).start()
    threading.Thread(target=reader, args=(real, "pcan"), daemon=True).start()
    threading.Thread(target=reader, args=(sim, "sim"), daemon=True).start()

    last_source, last_report, last_modbus = None, 0.0, None
    while True:
        try:
            with VSSClient(*kuksa_addr) as client:
                log.info("connected to KUKSA Databroker at %s:%s", *kuksa_addr)
                prof["p"] = drop_unknown_optional(client, prof["p"])
                last_sent, shown, full_at = 0, {}, 0.0
                while True:
                    with lock:
                        values, t_frame, source = latest["values"], latest["t"], latest["source"]
                    if values and source == "pcan" and mod["state"] == "ok" and time.time() - mod["t"] < 3.0:
                        values = {**values, **mod["values"]}   # Modbus values belong to the real vehicle only
                    if values and t_frame != last_sent:
                        # write changes at once and everything once a second: less load, less lag
                        full = time.time() - full_at >= 1.0
                        out = {k: v for k, v in values.items() if full or shown.get(k) != v}
                        if out:
                            client.set_current_values({k: Datapoint(v) for k, v in out.items()})
                            shown.update(out)
                            if full:
                                full_at = time.time()
                        last_sent = t_frame
                    now = time.time()
                    active = source if (now - max(real.last_frame, sim.last_frame)) < 1.5 else "none"
                    if active != last_source or mod["state"] != last_modbus or now - last_report > 5:
                        local.publish(topic(conf, "local/can"),
                                      {"source": active, "real_frames": real.frames, "sim_frames": sim.frames,
                                       "real_if": real.channel, "modbus": mod["state"], "real_present": os.path.exists(
                                           f"/sys/class/net/{real.channel}"), "t": int(now * 1000)},
                                      qos=1, retain=True)
                        if active != last_source:
                            log.info("CAN source -> %s", active)
                        last_source, last_report, last_modbus = active, now, mod["state"]
                    time.sleep(0.01)
        except (VSSClientError, OSError, Exception) as exc:  # databroker restart or not yet up
            log.warning("KUKSA unavailable (%s); retrying in 2 s", exc)
            time.sleep(2)


if __name__ == "__main__":
    main()
