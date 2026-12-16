#!/usr/bin/env python3
"""sdv-uplink: the vehicle's "telematics unit".

Keeps ONE persistent MQTT session to the hub over the internet (MQTT over secure WebSocket on port 443),
forwards vehicle topics from the local broker up, and hub commands down. Starts on boot, reconnects by itself.

Up   (local -> hub): presence(own), meta, live, summary, event/#, ota/state, diag/res/#,
                    dbw/status, dbw/event, lock/state (from the vehicle's DBW stack, Auto-mode demo)
Down (hub -> local): ota/cmd, diag/req, sim/cmd, cmd/lock

cmd/lock (companion lock/unlock, see handover 12.9) is passed on only if LOCK_ENABLED=on in sdv.conf and the command
is at most 10 s old. This service never actuates anything itself: the DBW stack decides and reports lock/state.
"""
import json
import signal
import ssl
import threading
import time
from urllib.parse import urlparse

from sdvcommon import LocalBus, load_conf, new_client, now_ms, rc_ok, setup_logging, topic

log = setup_logging("sdv-uplink")

UP = ["meta", "live", "summary", "event/#", "ota/state", "diag/res/#", "dbw/status", "dbw/event", "lock/state"]
DOWN = ["ota/cmd", "diag/req", "sim/cmd", "cmd/lock"]
RETAINED_UP = {"meta", "summary", "ota/state", "dbw/status", "lock/state"}
QOS0_UP = {"live", "summary", "dbw/status"}
LOCK_MAX_AGE_MS = 10_000
DBW_KEYS = ("mode", "seq_running", "estop", "llc_stop", "interlock", "brake_applied", "locked")


class Uplink:
    def __init__(self, conf: dict):
        self.conf = conf
        self.vid = conf["VEHICLE_ID"]
        self.prefix = f"sdv/fleet/{self.vid}/"
        self.connected = threading.Event()
        self.last_retained: dict[str, bytes] = {}
        self.stats = {"up": 0, "down": 0, "dropped": 0, "connects": 0, "lock_rejected": 0}
        self.lock_enabled = str(conf.get("LOCK_ENABLED", "off")).strip().lower() in ("1", "on", "yes", "true")
        self.dbw_last = (None, 0.0)  # (key fields, time) of the last dbw/status sent up

        url = urlparse(conf["MQTT_URL"])  # wss://host/mqtt
        self.hub = new_client(f"vehicle-{self.vid}", clean=False, transport="websockets")
        self.hub.username_pw_set(conf["MQTT_USER"], conf["MQTT_PASSWORD"])
        self.hub.ws_set_options(path=url.path or "/mqtt")
        if url.scheme == "wss":
            self.hub.tls_set(cert_reqs=ssl.CERT_REQUIRED)
        self.hub.will_set(topic(conf, "presence"), json.dumps("offline"), qos=1, retain=True)
        self.hub.max_queued_messages_set(2000)
        self.hub.reconnect_delay_set(1, 30)
        self.hub.on_connect = self._hub_connected
        self.hub.on_disconnect = self._hub_disconnected
        self.hub.on_message = self._from_hub
        self.host = url.hostname
        self.port = url.port or (443 if url.scheme == "wss" else 80)

        self.local = LocalBus(conf, "sdv-uplink", [self.prefix + s for s in UP], self._from_local)

    def start(self):
        self.hub.connect_async(self.host, self.port, keepalive=30)
        self.hub.loop_start()
        log.info("connecting to hub %s:%s as %s", self.host, self.port, self.vid)

    # ---------- hub side ----------
    def _hub_connected(self, *args):
        if not rc_ok(args):
            log.error("hub refused the connection (check MQTT_USER/MQTT_PASSWORD in sdv.conf): %s", args[2:3])
            return
        self.connected.set()
        self.stats["connects"] += 1
        log.info("connected to hub (connection #%d)", self.stats["connects"])
        self.hub.publish(topic(self.conf, "presence"), json.dumps("online"), qos=1, retain=True)
        for suffix in DOWN:
            self.hub.subscribe(self.prefix + suffix, qos=1)
        for t, payload in self.last_retained.items():  # hub may have restarted: resend latest state
            self.hub.publish(t, payload, qos=1, retain=True)

    def _hub_disconnected(self, *args):
        if self.connected.is_set():
            log.warning("lost connection to hub; will reconnect automatically")
        self.connected.clear()

    def _from_hub(self, _client, _userdata, msg):
        self.stats["down"] += 1
        if msg.topic == self.prefix + "cmd/lock":
            reason = self._check_lock(msg.payload)
            if reason:
                self.stats["lock_rejected"] += 1
                log.warning("lock command not passed on: %s", reason)
                self.hub.publish(self.prefix + "lock/ack", json.dumps({"ok": False, "reason": reason, "t": now_ms()}), qos=1)
                return
        self.local.client.publish(msg.topic, msg.payload, qos=1, retain=False)

    def _check_lock(self, raw: bytes) -> str | None:
        """Why a lock command must not go to the vehicle, or None if it may."""
        if not self.lock_enabled:
            return "Companion lock is switched off on this vehicle"
        try:
            cmd = json.loads(raw)
        except (ValueError, TypeError):
            return "Malformed lock command"
        if not isinstance(cmd, dict) or not isinstance(cmd.get("locked"), bool) or not isinstance(cmd.get("ts"), int):
            return "Malformed lock command"
        age = now_ms() - cmd["ts"]
        if age > LOCK_MAX_AGE_MS:
            return "Lock command too old (sent more than 10 s ago)"
        if age < -LOCK_MAX_AGE_MS:
            return "Vehicle clock differs from the hub by more than 10 s"
        return None

    # ---------- local side ----------
    def _from_local(self, t, payload):
        suffix = t[len(self.prefix):]
        if suffix in DOWN or suffix.startswith("diag/req"):
            return
        if suffix == "dbw/status" and isinstance(payload, dict):  # the DBW stack sends 10 Hz; the hub needs changes + 1 Hz
            key = tuple(payload.get(k) for k in DBW_KEYS)
            last_key, last_t = self.dbw_last
            if key == last_key and time.time() - last_t < 1.0:
                return
            self.dbw_last = (key, time.time())
        raw = json.dumps(payload, separators=(",", ":"))
        retain = suffix in RETAINED_UP
        qos = 0 if suffix in QOS0_UP else 1
        if retain:
            self.last_retained[t] = raw.encode()
        if not self.connected.is_set() and qos == 0:
            self.stats["dropped"] += 1  # live data is never replayed late
            return
        if suffix == "live" and isinstance(payload, dict):  # stamp hand-over time for latency tracking
            payload.setdefault("t", {})["up"] = now_ms()
            raw = json.dumps(payload, separators=(",", ":"))
        self.hub.publish(t, raw, qos=qos, retain=retain)
        self.stats["up"] += 1


def main():
    conf = load_conf()
    missing = [k for k in ("MQTT_URL", "MQTT_USER", "MQTT_PASSWORD") if not conf.get(k)]
    if missing:
        log.error("sdv.conf is missing %s; nothing to connect to. Waiting for a config file.", ", ".join(missing))
        while True:
            time.sleep(60)
    up = Uplink(conf)
    up.start()
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    while not stop.wait(60):
        log.info("status connected=%s %s", up.connected.is_set(), up.stats)
    up.hub.publish(topic(conf, "presence"), json.dumps("offline"), qos=1, retain=True)
    time.sleep(0.5)
    up.hub.disconnect()


if __name__ == "__main__":
    main()
