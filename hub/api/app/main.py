"""SDV hub API: fleet list, live data over WebSocket, diagnostics, OTA decisions, simulator control."""
import asyncio
import json
import logging
import re
import secrets
import smtplib
import time
from contextlib import asynccontextmanager

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from . import assistant, auth, config, explain, invites, mail
from .db import db
from .fleet import Client, fleet, now_ms

logging.basicConfig(level=config.LOG_LEVEL, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("sdv.api")

OTA_ACTIONS = {"install_now", "install_when_parked", "later", "skip", "restart_now", "restart_later"}
SIM_SCENARIOS = {"drive", "idle", "hard_brake", "low_battery", "can_silent"}
DIAG_RESOURCES = {"components", "faults", "can", "system", "ota", "logs", "sovd"}
OWNER_DIAG = {"components", "faults", "can", "system", "ota"}
SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
WS_RECHECK_S = 15
_failed_logins: dict[str, list[float]] = {}


@asynccontextmanager
async def lifespan(_: FastAPI):
    await db.connect()
    if config.ADMIN_EMAIL and config.ADMIN_PASSWORD and not config.ADMIN_PASSWORD.startswith("change-me"):
        await db.create_user(config.ADMIN_EMAIL, auth.hash_password(config.ADMIN_PASSWORD), "admin")
    for row in await db.list_vehicles():  # registry survives restarts; presence comes back from retained MQTT
        v = fleet.vehicle(row["vid"])
        raw_meta = row["meta"]
        if isinstance(raw_meta, str):
            raw_meta = json.loads(raw_meta)
        v["meta"] = dict(raw_meta) if raw_meta else {}
    fleet.restore_faults(await db.latest_events())
    await fleet.start()
    yield
    await fleet.stop()
    await db.close()


app = FastAPI(title="SDV Fleet Hub", version="3.0.0", lifespan=lifespan)


class LoginIn(BaseModel):
    email: str
    password: str


class UserIn(BaseModel):
    email: str
    password: str
    role: str = "viewer"
    vehicles: list[str] = []


class UserUpdate(BaseModel):
    password: str | None = None
    vehicles: list[str] | None = None


class PasswordIn(BaseModel):
    current: str
    new: str


class InviteIn(BaseModel):
    email: str
    vehicles: list[str] | None = None


class ForgotIn(BaseModel):
    email: str


class AcceptIn(BaseModel):
    email: str
    code: str
    password: str


class AskIn(BaseModel):
    question: str


class OtaIn(BaseModel):
    action: str
    minutes: int | None = None


class SimIn(BaseModel):
    scenario: str


class LockIn(BaseModel):
    locked: bool


_lock_requests: dict[str, float] = {}  # "<user>|<vid>" -> time of the last lock request


def _known(vid: str) -> dict:
    if vid not in fleet.vehicles:
        raise HTTPException(404, f"No vehicle called {vid} has connected to this hub yet")
    return fleet.vehicles[vid]


@app.get("/api/v1/healthz")
async def healthz():
    return {"ok": True, "mqtt": fleet.mqtt is not None, "vehicles": len(fleet.vehicles), "clients": len(fleet.clients)}


def _check_new_password(password: str) -> None:
    if len(password) < 8 or len(password.encode()) > 72:
        raise HTTPException(400, "Use a password of 8 to 72 characters")


def _check_email(email: str) -> str:
    email = email.strip().lower()
    if not re.fullmatch(r"[^@\s/,;<>]+@[^@\s/,;<>]+", email) or len(email) > 200:
        raise HTTPException(400, "Enter a valid email address")
    return email


def _check_vehicle_ids(vids: list[str]) -> None:
    if len(vids) > 50 or not all(SAFE_ID.match(v) for v in vids):
        raise HTTPException(400, "Vehicle ids may use letters, digits, dot, dash and underscore")


@app.post("/api/v1/auth/login")
async def login(body: LoginIn, request: Request):
    key, t = body.email.strip().lower()[:200], time.monotonic()
    recent = [x for x in _failed_logins.get(key, []) if t - x < 60]
    if len(recent) >= 8:
        raise HTTPException(429, "Too many attempts. Wait a minute.")
    row = await db.get_user(key)
    if row is None or not auth.check_password(body.password, row["password_hash"]):
        if len(_failed_logins) > 5000:
            _failed_logins.clear()
        _failed_logins[key] = recent + [t]
        raise HTTPException(401, "Email or password is wrong")
    if auth.from_internet(request.headers) and row["role"] != "owner":
        raise HTTPException(403, "Hub accounts work only on the hub itself. Sign in with your vehicle owner account.")
    _failed_logins.pop(key, None)
    user = {"email": row["email"], "role": row["role"]}
    allowed = await auth.allowed_vehicles({"sub": row["email"], "role": row["role"]})
    user["vehicles"] = None if allowed is None else sorted(allowed)
    return {"token": auth.issue_token(row["email"], row["role"], row["password_hash"]), "user": user}


@app.get("/api/v1/me")
async def me(user: dict = Depends(auth.current_user)):
    allowed = await auth.allowed_vehicles(user)
    return {"email": user["sub"], "role": user["role"], "vehicles": None if allowed is None else sorted(allowed)}


@app.post("/api/v1/me/password")
async def change_password(body: PasswordIn, user: dict = Depends(auth.current_user)):
    row = await db.get_user(user["sub"])
    if not auth.check_password(body.current, row["password_hash"]):
        raise HTTPException(400, "The current password is wrong")
    _check_new_password(body.new)
    new_hash = auth.hash_password(body.new)
    await db.set_password(user["sub"], new_hash)
    return {"token": auth.issue_token(user["sub"], user["role"], new_hash)}


@app.get("/api/v1/users")
async def list_users(_: dict = Depends(auth.require_role("admin"))):
    return [{"email": r["email"], "role": r["role"], "created": r["created_at"].isoformat(),
             "invited": r["invited"],
             "vehicles": list(r["vehicles"])} for r in await db.list_users()]


@app.post("/api/v1/users")
async def create_user(body: UserIn, _: dict = Depends(auth.require_role("admin"))):
    if body.role not in auth.ROLE_RANK:
        raise HTTPException(400, "Role must be owner, viewer, engineer or admin")
    email = _check_email(body.email)
    _check_new_password(body.password)
    _check_vehicle_ids(body.vehicles)
    if not await db.create_user(email, auth.hash_password(body.password), body.role):
        raise HTTPException(409, "That email already has an account")
    if body.role == "owner":
        await db.set_user_vehicles(email, body.vehicles)
    return {"created": email, "role": body.role}


@app.get("/api/v1/mail")
async def mail_status(_: dict = Depends(auth.require_role("admin"))):
    return {"configured": mail.configured()}


@app.post("/api/v1/invites")
async def invite_owner(body: InviteIn, _: dict = Depends(auth.require_role("admin"))):
    """Creates the owner account if needed and emails a one-time code. The code is never returned."""
    email = _check_email(body.email)
    if body.vehicles is not None:
        _check_vehicle_ids(body.vehicles)
    if not mail.configured():
        raise HTTPException(409, "Email is not set up on the hub. Run scripts/setup-email.sh on the Jetson.")
    row = await db.get_user(email)
    if row is not None and row["role"] != "owner":
        raise HTTPException(409, "That email belongs to a hub account")
    if row is None:
        if not body.vehicles:
            raise HTTPException(400, "Choose at least one vehicle for this owner")
        # nobody knows this password; the owner chooses their own with the code
        await db.create_user(email, auth.hash_password(secrets.token_urlsafe(32)), "owner")
    if body.vehicles is not None:
        await db.set_user_vehicles(email, body.vehicles)
    try:
        await invites.send_code(email, reset=False)
    except (OSError, smtplib.SMTPException) as exc:
        log.warning("invitation email failed: %s", type(exc).__name__)
        raise HTTPException(502, f"The account is saved but the email could not be sent ({type(exc).__name__}). "
                                 "Check the email settings, then send the code again.") from exc
    return {"sent": email, "hours": invites.HOURS}


@app.post("/api/v1/auth/forgot")
async def forgot_password(body: ForgotIn, background: BackgroundTasks):
    email = _check_email(body.email)
    if not mail.configured():
        raise HTTPException(503, "Password email is not available. Ask your fleet administrator.")
    if not invites.may_request(email):
        raise HTTPException(429, "Wait a minute before asking for another code")
    row = await db.get_user(email)
    if row is not None and row["role"] == "owner":
        background.add_task(invites.send_reset_quietly, email)
    return {"message": "If that email has an owner account, a code is on its way."}


@app.post("/api/v1/auth/accept-invite")
async def accept_invite(body: AcceptIn):
    email = _check_email(body.email)
    _check_new_password(body.password)
    if not await invites.redeem(email, body.code[:40]):
        raise HTTPException(400, "The code is wrong or has expired. Ask for a new one.")
    new_hash = auth.hash_password(body.password)
    await db.set_password(email, new_hash)
    _failed_logins.pop(email, None)
    return {"token": auth.issue_token(email, "owner", new_hash),
            "user": {"email": email, "role": "owner", "vehicles": sorted(await db.user_vehicles(email))}}


async def _owner(email: str):
    row = await db.get_user(email)
    if row is None or row["role"] != "owner":
        raise HTTPException(404, "No vehicle owner account with that email")
    return row


@app.put("/api/v1/users/{email}")
async def update_owner(email: str, body: UserUpdate, _: dict = Depends(auth.require_role("admin"))):
    await _owner(email)
    if body.password is not None:
        _check_new_password(body.password)
    if body.vehicles is not None:
        _check_vehicle_ids(body.vehicles)
        await db.set_user_vehicles(email, body.vehicles)
    if body.password is not None:
        await db.set_password(email, auth.hash_password(body.password))
    return {"updated": email.lower()}


@app.delete("/api/v1/users/{email}")
async def delete_owner(email: str, _: dict = Depends(auth.require_role("admin"))):
    await _owner(email)
    await db.delete_user(email)
    return {"deleted": email.lower()}


async def _mine(vid: str, user: dict) -> dict:
    """The vehicle, if this account may see it. Others get the same answer as for an unknown vehicle."""
    allowed = await auth.allowed_vehicles(user)
    if allowed is not None and vid not in allowed:
        raise HTTPException(404, f"No vehicle called {vid} is available to this account")
    return _known(vid)


@app.get("/api/v1/vehicles")
async def vehicles(user: dict = Depends(auth.current_user)):
    return fleet.fleet_list(await auth.allowed_vehicles(user))


@app.get("/api/v1/vehicles/{vid}")
async def vehicle(vid: str, user: dict = Depends(auth.current_user)):
    return fleet.public_view(await _mine(vid, user), with_live=True)


@app.get("/api/v1/vehicles/{vid}/history")
async def history(vid: str, signal: str = "Vehicle.Speed", minutes: int = Query(10, ge=1, le=1440),
                  user: dict = Depends(auth.current_user)):
    await _mine(vid, user)
    rows = await db.history(vid, signal, minutes)
    return {"vid": vid, "signal": signal, "points": [[r["ts"].isoformat(), r["value"]] for r in rows]}


@app.get("/api/v1/vehicles/{vid}/events")
async def events(vid: str, limit: int = Query(50, ge=1, le=500), user: dict = Depends(auth.current_user)):
    await _mine(vid, user)
    rows = await db.events(vid, limit)
    return [{"ts": r["ts"].isoformat(), "type": r["type"], "code": r["code"], "severity": r["severity"],
             "state": r["state"], "text": r["text"]} for r in rows]


@app.get("/api/v1/vehicles/{vid}/diag/{resource}")
async def diag(vid: str, resource: str, name: str | None = None, lines: int = 100, path: str | None = None,
               user: dict = Depends(auth.current_user)):
    v = await _mine(vid, user)
    if user["role"] == "owner" and resource not in OWNER_DIAG:
        raise HTTPException(403, "This diagnostic is for hub engineers")
    if resource not in DIAG_RESOURCES:
        raise HTTPException(400, f"Unknown diagnostic resource. Use one of: {', '.join(sorted(DIAG_RESOURCES))}")
    if resource == "logs" and auth.ROLE_RANK.get(user.get("role"), 0) < auth.ROLE_RANK["engineer"]:
        raise HTTPException(403, "Logs need the engineer role")
    if v["presence"] != "online":
        raise HTTPException(409, f"{vid} is offline, so it cannot answer diagnostic requests right now")
    try:
        return await fleet.request(vid, resource, {"name": name, "lines": min(lines, 500), "path": path})
    except asyncio.TimeoutError as exc:
        raise HTTPException(504, f"{vid} did not answer within {config.DIAG_TIMEOUT_S:.0f} s") from exc
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc


@app.get("/api/v1/vehicles/{vid}/health")
async def health_report(vid: str, user: dict = Depends(auth.current_user)):
    """Plain-language health report written by the AI assistant and checked by fixed rules."""
    await _mine(vid, user)
    return await assistant.report(vid)


@app.post("/api/v1/vehicles/{vid}/assistant")
async def ask_assistant(vid: str, body: AskIn, user: dict = Depends(auth.current_user)):
    await _mine(vid, user)
    question = body.question.strip()
    if not question or len(question) > 500:
        raise HTTPException(400, "Ask a question of up to 500 characters")
    if not assistant.enabled():
        raise HTTPException(503, "The assistant is not available right now")
    if not assistant.may_ask(user["sub"]):
        raise HTTPException(429, "Please wait a moment before asking again")
    code, res = await assistant.ask(vid, question)
    if code == 200 and res.get("answer"):
        return {"answer": res["answer"], "ai": True}
    if code == 429:
        raise HTTPException(429, "The assistant is busy. Try again in a moment")
    if code == 504:
        raise HTTPException(504, "The assistant took too long. Try again")
    raise HTTPException(503, "The assistant is not available right now")


@app.get("/internal/assistant/{tool_name}")
async def assistant_tool(tool_name: str, request: Request):
    """Read-only data for the AI agents. Not published through the public entry point; needs a one-request ticket."""
    if auth.from_internet(request.headers):
        raise HTTPException(404, "Not found")
    vid = assistant.vehicle_of(request.headers.get("x-assistant-ticket"))
    if vid is None or vid not in fleet.vehicles:
        raise HTTPException(403, "Invalid or expired ticket")
    try:
        data = await assistant.tool(vid, tool_name, dict(request.query_params))
    except ValueError:
        raise HTTPException(400, "Bad parameters")
    if data is None:
        raise HTTPException(404, "No such tool")
    return data


@app.post("/api/v1/vehicles/{vid}/ota")
async def ota(vid: str, body: OtaIn, user: dict = Depends(auth.current_user)):
    await _mine(vid, user)
    if user["role"] == "viewer":
        raise HTTPException(403, "Viewers cannot decide updates")
    if body.action not in OTA_ACTIONS:
        raise HTTPException(400, f"Unknown OTA action. Use one of: {', '.join(sorted(OTA_ACTIONS))}")
    payload = {"action": body.action, "by": user["sub"], "t": now_ms()}
    if body.minutes:
        payload["minutes"] = max(1, min(body.minutes, 24 * 60))
    try:
        await fleet.publish(f"{config.TOPIC_ROOT}/{vid}/ota/cmd", payload)
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    return {"sent": payload}


@app.post("/api/v1/vehicles/{vid}/lock")
async def companion_lock(vid: str, body: LockIn, user: dict = Depends(auth.current_user)):
    """Companion lock/unlock (Auto-mode demo, handover 12.9). Lock = the vehicle's DBW stack applies the brake;
    unlock = it releases the brake and never drives. The hub only passes the request; the vehicle confirms with lock/state."""
    v = await _mine(vid, user)
    if not config.LOCK_ENABLED:
        raise HTTPException(503, "Companion lock is switched off on the hub")
    if user["role"] == "viewer":
        raise HTTPException(403, "Viewers cannot lock or unlock a vehicle")
    reason = fleet.lock_blocked_reason(v)
    if reason:
        raise HTTPException(409, reason)
    key = f"{user['sub']}|{vid}"
    now = time.time()
    if now - _lock_requests.get(key, 0.0) < 3.0:
        raise HTTPException(429, "Please wait a few seconds before trying again")
    _lock_requests[key] = now
    payload = {"locked": body.locked, "ts": now_ms(), "by": user["sub"]}
    try:
        await fleet.publish(f"{config.TOPIC_ROOT}/{vid}/cmd/lock", payload)
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    await db.add_event(vid, "lock_request", {"locked": body.locked, "by": user["sub"], "t": payload["ts"]})
    log.info("lock request %s for %s by %s", body.locked, vid, user["sub"])
    return {"sent": True}


@app.post("/api/v1/vehicles/{vid}/sim")
async def sim(vid: str, body: SimIn, _: dict = Depends(auth.require_role("engineer"))):
    _known(vid)
    if body.scenario not in SIM_SCENARIOS:
        raise HTTPException(400, f"Unknown scenario. Use one of: {', '.join(sorted(SIM_SCENARIOS))}")
    try:
        await fleet.publish(f"{config.TOPIC_ROOT}/{vid}/sim/cmd", {"scenario": body.scenario, "t": now_ms()})
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    return {"scenario": body.scenario}


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket, token: str = Query("")):
    public = auth.from_internet(ws.headers)
    try:
        user = await auth.authenticate(token, public)
    except HTTPException:
        await ws.close(code=4401)
        return
    await ws.accept()
    client = Client(ws, user, await auth.allowed_vehicles(user))
    fleet.clients.add(client)
    client.send({"type": "fleet", "vehicles": fleet.fleet_list(client.allowed), "t": now_ms()})

    async def sender():
        while True:
            await ws.send_json(await client.queue.get())

    async def recheck():  # removed accounts and changed vehicle assignments apply to open connections too
        while True:
            await asyncio.sleep(WS_RECHECK_S)
            try:
                allowed = await auth.allowed_vehicles(await auth.authenticate(token, public))
            except HTTPException:
                fleet.clients.discard(client)
                await ws.close(code=4401)
                return
            if allowed != client.allowed:
                client.allowed = allowed
                if allowed is not None:
                    client.subs &= allowed
                client.send({"type": "fleet", "vehicles": fleet.fleet_list(allowed), "t": now_ms()})

    tasks = [asyncio.create_task(sender()), asyncio.create_task(recheck())]
    try:
        while True:
            msg = await ws.receive_json()
            op, vid = msg.get("op"), msg.get("vid")
            if op == "sub" and isinstance(vid, str) and client.can_see(vid):
                client.subs.add(vid)
                if vid in fleet.vehicles:
                    client.send({"type": "snapshot", "vid": vid, "vehicle": fleet.public_view(fleet.vehicles[vid], True)})
            elif op == "unsub" and isinstance(vid, str):
                client.subs.discard(vid)
            elif op == "ping":
                client.send({"type": "pong", "t": now_ms(), "echo": msg.get("t")})
    except (WebSocketDisconnect, RuntimeError, ValueError, AttributeError, KeyError):
        pass
    finally:
        for task in tasks:
            task.cancel()
        fleet.clients.discard(client)
