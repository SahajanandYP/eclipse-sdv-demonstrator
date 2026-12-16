#!/usr/bin/env python3
"""sdv-uplink: the vehicle's "telematics unit".

Keeps ONE persistent MQTT session to the hub over the internet (MQTT over secure WebSocket on port 443),
forwards vehicle topics from the local broker up, and hub commands down. Starts on boot, reconnects by itself.

Up   (local -> hub): presence(own), meta, live, summary, event/#, ota/state, diag/res/#
Down (hub -> local): ota/cmd, diag/req, sim/cmd
"""
import json
import signal
import ssl
import threading
import time
from urllib.parse import urlparse

from sdvcommon import LocalBus, load_conf, new_client, now_ms, rc_ok, setup_logging, topic

log = setup_logging("sdv-uplink")

UP = ["meta", "live", "summary", "event/#", "ota/state", "diag/res/#"]
DOWN = ["ota/cmd", "diag/req", "sim/cmd"]
RETAINED_UP = {"meta", "summary", "ota/state"}
QOS0_UP = {"live", "summary"}


class Uplink:
    def __init__(self, conf: dict):
        self.conf = conf
        self.vid = conf["VEHICLE_ID"]
        self.prefix = f"sdv/fleet/{self.vid}/"
        self.connected = threading.Event()
        self.last_retained: dict[str, bytes] = {}
        self.stats = {"up": 0, "down": 0, "dropped": 0, "connects": 0}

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
        self.local.client.publish(msg.topic, msg.payload, qos=1, retain=False)

    # ---------- local side ----------
    def _from_local(self, t, payload):
        suffix = t[len(self.prefix):]
        if suffix in DOWN or suffix.startswith("diag/req"):
            return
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
