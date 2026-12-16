"""Stand-in for the hub that follows OWNER-APP-API.md, for testing the app. Not the real hub.

    pip install fastapi uvicorn[standard]
    python tool/mock_owner_hub.py          # http://127.0.0.1:8099   owner@x.in / password-123
"""
import asyncio
import json
import time

import uvicorn
from fastapi import FastAPI, Header, HTTPException, WebSocket, WebSocketDisconnect

app = FastAPI()
users = {"owner@x.in": {"password": "password-123", "role": "owner", "vehicles": ["APM-DBW-01"]},
         "staff@x.in": {"password": "password-123", "role": "admin", "vehicles": []}}
tokens, sent, sockets = {}, [], []
NEVER_SEEN = {"APM-DBW-09"}  # assigned, but never connected to the hub
SOC = "Vehicle.Powertrain.TractionBattery.StateOfCharge.Current"


def issue(email):
    token = f"tok-{email}-{len(tokens)}"
    tokens[token] = email
    return token


def owner(authorization):
    email = tokens.get((authorization or "").removeprefix("Bearer "))
    if email is None:
        raise HTTPException(401, "Sign in again")
    return email


LOCK = {"feature": True, "confirm": True, "locked": False, "mode": "auto"}


def dbw_state():
    return {"mode": LOCK["mode"], "seq_running": False, "estop": False, "llc_stop": False, "interlock": False,
            "brake_applied": LOCK["locked"], "t": int(time.time() * 1000)}


def vehicle(vid, live=False):
    v = {"vid": vid, "presence": "online", "presence_t": 0, "age_ms": 100, "latency_ms": 300000,
         "meta": {"sw_version": "unknown", "can_source": "none"},
         "summary": {"t": int(time.time() * 1000), "speed": 3.0, "soc": 86, "gear": 0, "steer": 5, "can_source": "pcan", "park_brake": True},
         "ota": {"state": "offered", "current": {"os": "3.1.5", "apps": {}},
                 "offer": {"name": "Platform 3.2", "needs_restart": True, "mandatory": False,
                           "modules": [{"type": "os", "name": "leda-os", "version": "3.2.0", "size": 1}]}},
         "faults": [], "dbw": dbw_state(), "lock": {"locked": LOCK["locked"], "ok": True, "reason": None, "t": 0},
         "lock_available": LOCK["feature"] and LOCK["mode"] == "auto"}
    if live:
        v["live"] = {"Vehicle.Chassis.Brake.PedalPosition": 100, "Vehicle.Speed": 3.0, SOC: 86, "Vehicle.Powertrain.Transmission.CurrentGear": 0}
    return v


def fleet(email):
    return [vehicle(v) for v in users[email]["vehicles"] if v not in NEVER_SEEN]


def mine(email, vid, authorization=None):
    if vid not in users[email]["vehicles"]:
        raise HTTPException(404, "Unknown vehicle")


@app.post("/api/v1/auth/login")
def login(body: dict):
    u = users.get(body.get("email", "").lower())
    if not u or u["password"] != body.get("password"):
        raise HTTPException(401, "Email or password is wrong")
    if u["role"] != "owner":
        raise HTTPException(403, "Hub accounts cannot sign in here")
    return {"token": issue(body["email"].lower()),
            "user": {"email": body["email"].lower(), "role": "owner", "vehicles": u["vehicles"]}}


@app.get("/api/v1/me")
def me(authorization: str = Header(None)):
    email = owner(authorization)
    return {"email": email, "role": "owner", "vehicles": users[email]["vehicles"]}


@app.post("/api/v1/me/password")
async def password(body: dict, authorization: str = Header(None)):
    email = owner(authorization)
    if body.get("current") != users[email]["password"]:
        raise HTTPException(400, "The current password is wrong")
    users[email]["password"] = body["new"]
    tokens.clear()
    for ws in list(sockets):  # the old sessions die before the reply arrives
        await ws.close(code=4401)
    await asyncio.sleep(0.3)
    return {"token": issue(email)}


@app.get("/api/v1/vehicles")
def vehicles(authorization: str = Header(None)):
    return fleet(owner(authorization))


health_calls = {"n": 0}


@app.get("/api/v1/vehicles/{vid}/health")
def health(vid: str, authorization: str = Header(None)):
    mine(owner(authorization), vid)
    health_calls["n"] += 1
    pending = health_calls["n"] < 3  # the first calls see the basic text while the AI one is written
    items = [{"title": "Apps Not Running", "text": "One or more vehicle apps are not running.", "level": "bad",
              "action": "Restart the vehicle if it stays.", "codes": ["F-APP-DOWN"], "source": "rules"},
             {"title": "Connection", "text": "All good.", "level": "ok", "action": "", "codes": []}]
    return {"status": "problem", "headline": "A vehicle app is not running",
            "summary": "A vehicle app is not running." if pending else "One app stopped; the rest work normally.",
            "items": items, "generated_ms": 1, "source": "rules" if pending else "ai", "checked": {},
            "ai_state": "pending" if pending else "ready", "technical": {"summary": {"vid": vid}, "system": None}}


@app.post("/api/v1/vehicles/{vid}/assistant")
def assistant(vid: str, body: dict, authorization: str = Header(None)):
    mine(owner(authorization), vid)
    q = body.get("question", "")
    if not q or len(q) > 500:
        raise HTTPException(400, "Ask a question of up to 500 characters")
    if "off" in q:
        raise HTTPException(503, "The assistant is not available right now")
    return {"answer": "Everything is fine except one app.", "ai": True}


@app.post("/api/v1/auth/forgot")
def forgot(body: dict):
    return {"message": "If that email has an owner account, a code is on its way."}


@app.post("/api/v1/auth/accept-invite")
def accept(body: dict):
    code = body.get("code", "").replace("-", "").replace(" ", "").upper()
    u = users.get(body.get("email", "").lower())
    if not u or code != "ABCDEFGH":
        raise HTTPException(400, "The code is wrong or has expired. Ask for a new one.")
    u["password"] = body["password"]
    return {"token": issue(body["email"].lower()), "user": {"email": body["email"].lower(), "role": "owner", "vehicles": u["vehicles"]}}


@app.get("/api/v1/vehicles/{vid}/events")
def events(vid: str, authorization: str = Header(None)):
    mine(owner(authorization), vid)
    return [{"ts": "2026-11-30T12:34:00Z", "type": "fault", "code": "F-CAN-SILENT", "severity": "critical",
             "state": "cleared", "text": "No CAN data"}]


@app.get("/api/v1/vehicles/{vid}/diag/{resource}")
def diag(vid: str, resource: str, authorization: str = Header(None)):
    mine(owner(authorization), vid)
    if resource in ("logs", "sovd"):
        raise HTTPException(403, "Not available to owners")
    data = {"components": {"os_version": "3.1.5", "containers": {"databroker": "Running", "cockpit": "Stopped", "example": "Exited"},
                           "apps": {"cockpit": "1.0"},
                           "services": {"sdv-uplink": "active"}},
            "faults": {"active": [{"code": "F-APP-DOWN", "severity": "warning", "text": "App down"}], "history": []},
            "system": {"data_free_mb": 2000, "data_total_mb": 5863, "uptime_s": 4000}}.get(resource, {})
    return {"ok": True, "data": data}


@app.post("/api/v1/vehicles/{vid}/lock")
async def lock(vid: str, body: dict, authorization: str = Header(None)):
    mine(owner(authorization), vid)
    if not LOCK["feature"]:
        raise HTTPException(503, "Lock is not enabled on this hub")
    if LOCK["mode"] != "auto":
        raise HTTPException(409, "Only available in Auto mode")
    want = bool(body.get("locked"))

    async def confirm():
        await asyncio.sleep(0.5)
        if not LOCK["confirm"]:
            return
        LOCK["locked"] = want
        for ws in list(sockets):
            await ws.send_json({"type": "dbw", "vid": vid, "dbw": dbw_state()})
            await ws.send_json({"type": "lock", "vid": vid, "lock": {"locked": want, "ok": True, "reason": None, "t": 1}})
    asyncio.create_task(confirm())
    return {"sent": True}


@app.post("/_test/lock")
def test_lock(body: dict):
    LOCK.update(body)
    return LOCK


@app.post("/api/v1/vehicles/{vid}/ota")
def ota(vid: str, body: dict, authorization: str = Header(None)):
    mine(owner(authorization), vid)
    sent.append({"vid": vid, **body})
    return {"sent": body}


# ---- test controls (not part of the real API) ----
@app.get("/_test/sent")
def test_sent():
    return sent


@app.post("/_test/vehicles")
async def test_vehicles(body: dict):
    users["owner@x.in"]["vehicles"] = body["vehicles"]
    for ws in list(sockets):
        await ws.send_json({"type": "fleet", "vehicles": fleet("owner@x.in")})
    return body


@app.post("/_test/expire")
async def test_expire():
    tokens.clear()
    for ws in list(sockets):
        await ws.close(code=4401)
    return {}


@app.post("/_test/drop")
async def test_drop():
    """The session ends and the socket drops without 4401: the reconnect handshake is refused."""
    tokens.clear()
    for ws in list(sockets):
        await ws.close(code=1011)
    return {}


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket, token: str = ""):
    email = tokens.get(token)
    if email is None:
        await ws.close()  # before accept: the handshake fails with HTTP 403
        return
    await ws.accept()
    sockets.append(ws)
    await ws.send_json({"type": "fleet", "vehicles": fleet(email)})
    subs = set()

    async def stream():
        n = 0
        while True:
            n += 1
            for vid in list(subs & set(users[email]["vehicles"])):
                await ws.send_json({"type": "live", "vid": vid, "s": {"Vehicle.Speed": n % 6}, "t": {}})
            await asyncio.sleep(0.4)

    task = asyncio.create_task(stream())
    try:
        while True:
            m = json.loads(await ws.receive_text())
            if m.get("op") == "sub":
                subs.add(m["vid"])
                await ws.send_json({"type": "snapshot", "vid": m["vid"], "vehicle": vehicle(m["vid"], True)})
            elif m.get("op") == "ping":
                await ws.send_json({"type": "pong", "t": int(time.time() * 1000), "echo": m.get("t")})
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        task.cancel()
        if ws in sockets:
            sockets.remove(ws)


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8099, log_level="warning")
