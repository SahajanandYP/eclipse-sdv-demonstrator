"""Connects the hub to the vehicle assistant (Eclipse LMOS ARC agents on a local model).

- Every assistant request gets a one-time ticket tied to ONE vehicle. The agents read only through ticket-checked,
  read-only routes (/internal/assistant/*), so they cannot reach any other vehicle or change anything.
- The health report is built in the background and cached. The app always gets an answer at once: the AI report when
  it is ready, otherwise the fixed-rule report, and the AI report is always checked by explain.merge().
"""
import asyncio
import hashlib
import hmac
import json
import logging
import secrets
import time
import urllib.error
import urllib.request

from . import config, explain
from .db import db
from .fleet import fleet, now_ms

log = logging.getLogger("sdv.assistant")

TICKET_S = 240
CACHE_S = 180
SOC = "Vehicle.Powertrain.TractionBattery.StateOfCharge.Current"
_tickets: dict[str, tuple[str, float]] = {}
_cache: dict[str, dict] = {}
_jobs: set[asyncio.Task] = set()
_asks: dict[str, list[float]] = {}


def enabled() -> bool:
    return bool(config.ASSISTANT_URL)


def key() -> str:
    return hmac.new(config.JWT_SECRET.encode(), b"assistant", hashlib.sha256).hexdigest()


def new_ticket(vid: str) -> str:
    t = time.monotonic()
    for k in [k for k, (_, exp) in _tickets.items() if exp < t]:
        del _tickets[k]
    if len(_tickets) > 500:
        _tickets.clear()
    ticket = secrets.token_urlsafe(24)
    _tickets[ticket] = (vid, t + TICKET_S)
    return ticket


def vehicle_of(ticket: str | None) -> str | None:
    hit = _tickets.get(ticket or "")
    return hit[0] if hit and hit[1] > time.monotonic() else None


def may_ask(user: str) -> bool:
    t = time.monotonic()
    recent = [x for x in _asks.get(user, []) if t - x < 60]
    if len(recent) >= 6:
        return False
    if len(_asks) > 2000:
        _asks.clear()
    _asks[user] = recent + [t]
    return True


# ---------- data the agents may read (all read-only) ----------
async def _diag(vid: str, resource: str):
    try:
        res = await fleet.request(vid, resource, {})
        return res["data"] if res and res.get("ok") else None
    except (asyncio.TimeoutError, RuntimeError, KeyError, TypeError):
        return None


def _status_view(vid: str) -> dict:
    v = fleet.vehicles[vid]
    pv = fleet.public_view(v)
    return {"vehicle": vid, "presence": pv["presence"], "age_ms": pv["age_ms"], "summary": pv["summary"],
            "ota": {k: (pv["ota"] or {}).get(k) for k in ("state", "progress", "blocked_reason", "message", "offer", "current")},
            "faults": pv["faults"]}


def _system_view(system: dict | None) -> dict | None:
    if not system:
        return None
    out = dict(system)
    free, total = system.get("data_free_mb"), system.get("data_total_mb")
    if free is not None and total:
        out["storage_free_percent"] = round(100 * free / total)
    avail, tot = explain._kb(system.get("mem_available")), explain._kb(system.get("mem_total"))
    if avail is not None and tot:
        out["memory_available_percent"] = round(100 * avail / tot)
    return out


async def gather(vid: str) -> dict:
    """Everything known about the vehicle: what the hub holds plus the vehicle's own diagnostics (when online)."""
    view = _status_view(vid)
    online = view["presence"] == "online"
    components = system = faults = None
    if online:
        components, system, faults = await asyncio.gather(_diag(vid, "components"), _diag(vid, "system"), _diag(vid, "faults"))
    events = [{"ts": r["ts"].isoformat(), "code": r["code"], "severity": r["severity"], "state": r["state"], "text": r["text"]}
              for r in await db.events(vid, 10)]
    return {"view": view, "components": components, "system": _system_view(system), "faults": faults, "events": events}


async def tool(vid: str, name: str, query: dict):
    if name == "status":
        return _status_view(vid)
    if name == "events":
        n = max(1, min(int(query.get("limit", 15)), 30))
        return {"note": "These are PAST events. state raised then cleared means a short interruption that is over.",
                "events": [{"ts": r["ts"].isoformat(), "type": r["type"], "code": r["code"], "severity": r["severity"],
                            "state": r["state"], "text": r["text"]} for r in await db.events(vid, n)]}
    if name == "battery":
        m = max(1, min(int(query.get("minutes", 30)), 240))
        rows = await db.history(vid, SOC, m)
        step = max(1, len(rows) // 30)
        return {"minutes": m, "points": [[round((now_ms() - int(r["ts"].timestamp() * 1000)) / 60000, 1), r["value"]]
                                          for r in rows[::step]]}
    if _status_view(vid)["presence"] != "online" and name in ("faults", "system", "updates"):
        view = _status_view(vid)
        return {"note": "The vehicle is offline, so only the hub's last known information is available.",
                "faults": view["faults"], "ota": view["ota"]}
    if name == "faults":
        res = await _diag(vid, "faults")
        if not res:
            return {"error": "the vehicle did not answer"}
        return {"active_now": res.get("active", []), "earlier_history_not_current": res.get("history", []),
                "note": "Only active_now are current faults. Entries with state cleared are history."}
    if name == "system":
        components, system = await asyncio.gather(_diag(vid, "components"), _diag(vid, "system"))
        return {"system": _system_view(system), "components": components}
    if name == "updates":
        ota = await _diag(vid, "ota")
        slots = ((ota or {}).get("rauc") or {})
        return {"ota": _status_view(vid)["ota"], "running_slot": slots.get("booted"),
                "slots": [{k: v for k, v in list(s.values())[0].items() if k in ("bootname", "state", "boot_status")}
                          for s in slots.get("slots", []) if s]}
    if name == "full_report":
        g = await gather(vid)
        view = g["view"]
        active = (g["faults"] or {}).get("active") if g["faults"] else None
        if active is None:
            active = view["faults"]          # offline or no answer: the hub's last known list
        view = {**view, "faults": active}
        return {**view, "components": g["components"], "system": g["system"],
                "active_faults_now": active,
                "earlier_events": g["events"],
                "events_note": "earlier_events is HISTORY. A fault is current ONLY if it is listed in active_faults_now; "
                               "an empty active_faults_now means there are no faults right now."}
    return None


# ---------- calls to the assistant service ----------
def _post(path: str, body: dict, timeout: float):
    req = urllib.request.Request(config.ASSISTANT_URL.rstrip("/") + path, json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "X-Assistant-Key": key()})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read())
        except ValueError:
            return e.code, {}
    except (OSError, ValueError):
        return 0, {}


async def ask(vid: str, question: str) -> tuple[int, dict]:
    return await asyncio.to_thread(_post, "/ask", {"ticket": new_ticket(vid), "question": question[:500]}, 150)


# ---------- health report ----------
async def report(vid: str) -> dict:
    """Returns at once: merged AI report if ready, else the rules report; starts an AI report in the background."""
    g = await gather(vid)
    faults = (g["faults"] or {}).get("active") if g["faults"] else None
    rules = explain.explain(g["view"], g["components"], g["system"], faults, now_ms())
    sig = hashlib.sha1(json.dumps([rules["status"], [(i["id"], i["status"], i["text"]) for i in rules["items"]]],
                                  sort_keys=True).encode()).hexdigest()
    entry = _cache.get(vid)
    fresh = entry and entry["sig"] == sig and time.monotonic() - entry["t"] < CACHE_S
    state = "unavailable"
    if enabled():
        if fresh and entry.get("report"):
            state = "ready"
        elif entry and entry.get("pending") and time.monotonic() - entry["started"] < 200:
            state = "pending"
        else:
            _cache[vid] = {"sig": sig, "t": time.monotonic(), "started": time.monotonic(), "pending": True,
                           "report": entry.get("report") if entry else None}
            job = asyncio.create_task(_generate(vid, sig))
            _jobs.add(job)
            job.add_done_callback(_jobs.discard)
            state = "pending"
    ai = (_cache.get(vid) or {}).get("report") if state == "ready" else None
    out = explain.merge(ai, rules)
    out.update(ai_state=state, technical={"summary": g["view"]["summary"], "ota": g["view"]["ota"], "system": g["system"],
                                          "components": g["components"]})
    return out


async def _generate(vid: str, sig: str) -> None:
    code, body = await asyncio.to_thread(_post, "/explain", {"ticket": new_ticket(vid)}, 150)
    rep = body.get("report") if code == 200 else None
    if not rep:
        log.warning("assistant gave no report for %s (http %s)", vid, code)
    _cache[vid] = {"sig": sig, "t": time.monotonic(), "pending": False, "report": rep, "started": 0}
