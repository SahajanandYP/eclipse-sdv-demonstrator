"""Fleet state fed by MQTT, fan-out to WebSocket clients, and request/response to vehicles."""
import asyncio
import json
import logging
import time
import uuid

import aiomqtt
from fastapi import WebSocket

from . import config
from .db import db

log = logging.getLogger("sdv.fleet")


def now_ms() -> int:
    return int(time.time() * 1000)


class Client:
    """One connected app. Messages go through a bounded queue so a slow phone never blocks the hub."""

    def __init__(self, ws: WebSocket, user: dict, allowed: set[str] | None) -> None:
        self.ws = ws
        self.user = user
        self.allowed = allowed  # None: every vehicle
        self.subs: set[str] = set()
        self.queue: asyncio.Queue = asyncio.Queue(maxsize=500)

    def can_see(self, vid: str | None) -> bool:
        return self.allowed is None or vid in self.allowed

    def send(self, msg: dict) -> None:
        try:
            self.queue.put_nowait(msg)
        except asyncio.QueueFull:
            if msg.get("type") != "live":  # live data may be dropped; events and OTA may not
                try:
                    self.queue.get_nowait()
                    self.queue.put_nowait(msg)
                except asyncio.QueueEmpty:
                    pass


class Fleet:
    def __init__(self) -> None:
        self.vehicles: dict[str, dict] = {}
        self.clients: set[Client] = set()
        self.pending: dict[str, asyncio.Future] = {}
        self.mqtt: aiomqtt.Client | None = None
        self._task: asyncio.Task | None = None
        self._jobs: set[asyncio.Task] = set()

    # ---------- vehicle state ----------
    def vehicle(self, vid: str) -> dict:
        v = self.vehicles.get(vid)
        if v is None:
            v = {"vid": vid, "presence": "unknown", "presence_t": None, "meta": {}, "summary": {},
                 "live": {}, "live_t": None, "ota": {}, "faults": {}, "latency_ms": None,
                 "dbw": None, "dbw_t": None, "lock": None}
            self.vehicles[vid] = v
        return v

    # ---------- faults ----------
    @staticmethod
    def is_active_fault(etype: str, data: dict) -> bool:
        return data.get("state") != "cleared" and (etype == "fault" or data.get("severity") in ("warning", "critical"))

    def restore_faults(self, rows) -> None:
        """Rebuilds active faults after a hub restart from the newest stored event of each code."""
        for row in rows:
            data = json.loads(row["payload"]) if isinstance(row["payload"], str) else dict(row["payload"] or {})
            if self.is_active_fault(row["type"], data):
                self.vehicle(row["vid"])["faults"][row["code"] or row["type"]] = data

    async def resync_faults(self, vid: str, delay: float = 2.0) -> None:
        """The vehicle is the authority: ask it for its active faults, which also catches changes that
        happened while the hub or the link was down. Older vehicles or a lost reply leave the list as it is."""
        await asyncio.sleep(delay)
        try:
            res = await self.request(vid, "faults")
            active = res["data"]["active"]
            faults = {f["code"]: f for f in active}
        except (asyncio.TimeoutError, RuntimeError, KeyError, TypeError) as exc:
            log.info("could not refresh faults of %s: %s", vid, type(exc).__name__)
            return
        v = self.vehicle(vid)
        if faults != v["faults"]:
            v["faults"] = faults
            self.broadcast({"type": "summary", "vid": vid, "vehicle": self.public_view(v)})

    def public_view(self, v: dict, with_live: bool = False) -> dict:
        out = {k: v[k] for k in ("vid", "presence", "presence_t", "meta", "summary", "ota", "latency_ms")}
        out["faults"] = list(v["faults"].values())
        out["age_ms"] = (now_ms() - v["live_t"]) if v["live_t"] else None
        out["dbw"] = self.dbw_view(v)
        out["lock"] = v["lock"]
        out["lock_available"] = self.lock_blocked_reason(v) is None
        if with_live:
            out["live"] = v["live"]
        return out

    # ---------- companion lock (Auto-mode demo, handover 12.9) ----------
    DBW_FIELDS = ("mode", "seq_running", "estop", "llc_stop", "interlock", "brake_applied")

    def dbw_view(self, v: dict) -> dict | None:
        d = v.get("dbw")
        if not isinstance(d, dict):
            return None
        out = {k: d.get(k) for k in self.DBW_FIELDS}
        out["t"] = v.get("dbw_t")
        return out

    def lock_blocked_reason(self, v: dict) -> str | None:
        """Why a lock/unlock request must be refused now, or None if it may be sent to the vehicle."""
        if not config.LOCK_ENABLED:
            return "Companion lock is switched off on the hub"
        if v.get("presence") != "online":
            return "The vehicle is offline"
        d = v.get("dbw")
        if not isinstance(d, dict) or not v.get("dbw_t") or now_ms() - v["dbw_t"] > config.DBW_FRESH_MS:
            return "No current status from the vehicle's drive-by-wire system"
        if d.get("mode") != "auto":
            return "Only available while the vehicle is in Auto mode"
        for key, text in (("estop", "the emergency stop is active"), ("llc_stop", "the low-level controller has stopped"),
                          ("interlock", "the vehicle interlock is engaged")):
            if d.get(key):
                return f"Not available: {text}"
        speed = (v.get("summary") or {}).get("speed")
        if not isinstance(speed, (int, float)):
            return "No speed data from the vehicle"
        if abs(speed) > config.LOCK_MAX_SPEED_KMH:
            return "The vehicle is moving"
        return None

    def fleet_list(self, allowed: set[str] | None = None) -> list[dict]:
        return [self.public_view(v) for v in sorted(self.vehicles.values(), key=lambda x: x["vid"])
                if allowed is None or v["vid"] in allowed]

    # ---------- fan-out ----------
    def broadcast(self, msg: dict, vid: str | None = None) -> None:
        for c in list(self.clients):
            if c.can_see(msg.get("vid")) and (vid is None or vid in c.subs):
                c.send(msg)

    # ---------- MQTT ----------
    async def start(self) -> None:
        self._task = asyncio.create_task(self._mqtt_loop())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()

    async def _mqtt_loop(self) -> None:
        delay = 1
        while True:
            try:
                async with aiomqtt.Client(
                    hostname=config.MQTT_HOST, port=config.MQTT_PORT, username=config.MQTT_USER,
                    password=config.MQTT_PASSWORD, identifier=f"sdv-hub-api-{uuid.uuid4().hex[:6]}",
                    keepalive=30,
                ) as client:
                    self.mqtt = client
                    delay = 1
                    await client.subscribe(f"{config.TOPIC_ROOT}/+/#", qos=1)
                    log.info("connected to MQTT broker")
                    async for message in client.messages:
                        try:
                            await self._handle(str(message.topic), message.payload)
                        except Exception:  # one bad message must not stop the hub
                            log.exception("failed to handle %s", message.topic)
            except aiomqtt.MqttError as exc:
                self.mqtt = None
                log.warning("MQTT connection lost (%s); retrying in %ss", exc, delay)
                await asyncio.sleep(delay)
                delay = min(delay * 2, 15)

    async def _handle(self, topic: str, raw: bytes) -> None:
        parts = topic.split("/")
        if len(parts) < 4:
            return
        vid, kind, rest = parts[2], parts[3], parts[4:]
        if kind in ("ota", "diag", "sim") and rest and rest[0] in ("cmd", "req"):
            return  # our own downlink messages
        if kind == "cmd":
            return  # our own downlink commands (cmd/lock)
        text = raw.decode("utf-8", errors="replace") if raw else ""
        try:
            data = json.loads(text) if text else None
        except json.JSONDecodeError:
            data = text
        v = self.vehicle(vid)
        t_hub = now_ms()

        if kind == "presence":
            v["presence"] = data if isinstance(data, str) else str(data)
            v["presence_t"] = t_hub
            self.broadcast({"type": "presence", "vid": vid, "presence": v["presence"], "t": t_hub})
            await db.touch_vehicle(vid)
            if v["presence"] == "online":  # in the background: the reply arrives through this same message loop
                job = asyncio.create_task(self.resync_faults(vid))
                self._jobs.add(job)
                job.add_done_callback(self._jobs.discard)
        elif kind == "meta" and isinstance(data, dict):
            v["meta"] = data
            await db.touch_vehicle(vid, data)
            self.broadcast({"type": "summary", "vid": vid, "vehicle": self.public_view(v)})
        elif kind == "live" and isinstance(data, dict):
            signals = data.get("s", {})
            v["live"].update(signals)
            v["live_t"] = t_hub
            t_can = (data.get("t") or {}).get("can")
            if t_can:
                v["latency_ms"] = t_hub - int(t_can)
            # stored with the hub's receive time: the vehicle's CAN timestamp can lag by many minutes
            db.queue_samples(vid, t_hub, signals)
            self.broadcast({"type": "live", "vid": vid, "s": signals, "seq": data.get("seq"),
                            "t": {**(data.get("t") or {}), "hub": t_hub}}, vid=vid)
        elif kind == "summary" and isinstance(data, dict):
            v["summary"] = data
            self.broadcast({"type": "summary", "vid": vid, "vehicle": self.public_view(v)})
        elif kind == "event" and isinstance(data, dict):
            etype = rest[0] if rest else "event"
            code = data.get("code", etype)
            if data.get("state") == "cleared":
                v["faults"].pop(code, None)
            elif self.is_active_fault(etype, data):
                v["faults"][code] = data
            await db.add_event(vid, etype, data)
            self.broadcast({"type": "event", "vid": vid, "event_type": etype, "event": data})
        elif kind == "ota" and rest and rest[0] == "state" and isinstance(data, dict):
            v["ota"] = data
            self.broadcast({"type": "ota", "vid": vid, "ota": data})
        elif kind == "dbw" and rest and rest[0] == "status" and isinstance(data, dict):
            changed = self.dbw_view({"dbw": data}) != self.dbw_view({"dbw": v.get("dbw")})
            v["dbw"], v["dbw_t"] = data, t_hub
            if changed:
                self.broadcast({"type": "dbw", "vid": vid, "dbw": self.dbw_view(v)})
        elif kind == "dbw" and rest and rest[0] == "event" and isinstance(data, dict):
            await db.add_event(vid, "dbw", data)
            self.broadcast({"type": "event", "vid": vid, "event_type": "dbw", "event": data})
        elif kind == "lock" and rest and rest[0] == "state" and isinstance(data, dict):
            v["lock"] = {"locked": data.get("locked"), "ok": data.get("ok", True), "reason": data.get("reason"), "t": t_hub}
            await db.add_event(vid, "lock_state", {**v["lock"], "t": t_hub})
            self.broadcast({"type": "lock", "vid": vid, "lock": v["lock"]})
        elif kind == "lock" and rest and rest[0] == "ack" and isinstance(data, dict) and data.get("ok") is False:
            prev = v.get("lock") or {}
            v["lock"] = {"locked": prev.get("locked"), "ok": False, "reason": data.get("reason"), "t": t_hub}
            await db.add_event(vid, "lock_refused", {"reason": data.get("reason"), "t": t_hub})
            self.broadcast({"type": "lock", "vid": vid, "lock": v["lock"]})
        elif kind == "diag" and len(rest) >= 2 and rest[0] == "res":
            fut = self.pending.pop(rest[1], None)
            if fut and not fut.done():
                fut.set_result(data)

    async def publish(self, topic: str, payload: dict, qos: int = 1) -> None:
        if self.mqtt is None:
            raise RuntimeError("hub is not connected to the MQTT broker")
        await self.mqtt.publish(topic, json.dumps(payload), qos=qos)

    async def request(self, vid: str, resource: str, args: dict | None = None) -> dict:
        req_id = uuid.uuid4().hex[:12]
        fut = asyncio.get_running_loop().create_future()
        self.pending[req_id] = fut
        await self.publish(f"{config.TOPIC_ROOT}/{vid}/diag/req", {"id": req_id, "resource": resource, "args": args or {}})
        try:
            return await asyncio.wait_for(fut, timeout=config.DIAG_TIMEOUT_S)
        finally:
            self.pending.pop(req_id, None)


fleet = Fleet()
