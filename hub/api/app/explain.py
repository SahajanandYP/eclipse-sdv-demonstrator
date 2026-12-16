"""Fixed-rule plain-language health text for vehicle owners: the BACKUP and the safety check.

The AI agent (assistant.py) is the primary explainer. This module is used only
  - when the model is unavailable or too slow, so the owner still gets a readable summary, and
  - to check the agent's answer: every active fault must be mentioned, and the status must not be better than
    the rules say.
Pure functions: no network, no database.
"""
import re
import time

# ---------- names a non-engineer understands ----------
APP_NAMES = {
    "databroker": "Vehicle data service", "can-feeder": "Vehicle data reader", "vehicle-gateway": "Cloud connector",
    "cockpit": "Dashboard screen", "opensovd": "Diagnostics service", "can-sim": "Test data simulator",
}
SERVICE_NAMES = {
    "sdv-uplink": "Cloud connection", "sdv-ota-agent": "Update service", "sdv-diag-agent": "Health monitor",
    "sdv-can-setup": "Vehicle data interface", "container-management": "App runtime", "mosquitto": "Internal messaging",
}
# Parts that matter to the owner. Other containers (examples shipped with the platform) are not reported as problems.
ESSENTIAL_APPS = ("databroker", "can-feeder", "vehicle-gateway")

FAULTS = {
    "F-CAN-SILENT": ("No data from the vehicle",
                     "The vehicle's computer is not receiving messages from the vehicle controller.",
                     "Check that the vehicle is switched on and the data cable is connected."),
    "F-CAN-BUSOFF": ("Vehicle data connection problem",
                     "The data adapter reports a communication error on the vehicle bus.",
                     "Switch the vehicle off and on again. If it stays, contact support."),
    "F-KUKSA-DOWN": ("Vehicle data service not running",
                     "The internal service that collects vehicle data is not responding.",
                     "It normally restarts by itself within a minute. If it stays, contact support."),
    "F-APP-DOWN": ("A vehicle app is not running",
                   "One of the apps on the vehicle has stopped.",
                   "Wait a minute. If it stays, contact support."),
    "F-BATT-LOW": ("Battery low",
                   "The battery is below 15 %.",
                   "Charge the vehicle soon. Updates install only above 30 %."),
    "F-HUB-OFFLINE": ("Vehicle offline",
                      "The vehicle has lost its connection to the fleet service.",
                      "Check the vehicle's internet connection."),
}

BLOCKED = [  # (pattern in the vehicle's reason, what the owner should do)
    (r"neutral", "Shift the vehicle into Neutral."),
    (r"moving", "Bring the vehicle to a stop."),
    (r"battery below (\d+)", "Charge the battery above {0} %."),
    (r"can data|no current vehicle data", "Switch the vehicle on so it can report its status."),
]

UPDATE = {
    "idle": ("No update in progress.", "ok"),
    "downloading": ("An update is downloading in the background.", "info"),
    "offered": ("An update is ready and waiting for your decision.", "info"),
    "waiting_conditions": ("You approved the update. It will install as soon as conditions allow.", "info"),
    "installing": ("An update is installing. Please do not switch the vehicle off.", "info"),
    "restart_required": ("The update is installed. Restart the vehicle to finish.", "info"),
    "verifying": ("The vehicle restarted and is checking the new version.", "info"),
    "success": ("The last update installed successfully.", "ok"),
    "failed": ("The last update could not be installed. The vehicle kept its current version.", "warn"),
    "rolled_back": ("The last update did not work, so the vehicle returned to the previous version by itself.", "warn"),
}


def gear_name(gear) -> str:
    if gear is None:
        return "unknown"
    return "Reverse" if gear < 0 else "Neutral" if gear == 0 else "Drive (forward)"


def duration(seconds) -> str:
    s = int(seconds)
    if s < 120:
        return "less than 2 minutes"
    if s < 7200:
        return f"{s // 60} minutes"
    if s < 172800:
        return f"{s // 3600} hours"
    return f"{s // 86400} days"


def blocked_advice(reason: str | None) -> str | None:
    if not reason:
        return None
    for pattern, advice in BLOCKED:
        m = re.search(pattern, reason, re.I)
        if m:
            return advice.format(*m.groups())
    return None


def _item(item_id, title, status, text, action=None):
    out = {"id": item_id, "title": title, "status": status, "text": text}
    if action:
        out["action"] = action
    return out


def _kb(value) -> int | None:
    m = re.match(r"\s*(\d+)", str(value or ""))
    return int(m[1]) if m else None


def explain(view: dict, components: dict | None = None, system: dict | None = None,
            faults: list | None = None, now_ms: int | None = None) -> dict:
    """view: the vehicle as the hub holds it. components/system/faults: optional answers from the vehicle's
    diagnostics (None when unavailable). Returns {status, headline, items, technical}."""
    summary, ota = view.get("summary") or {}, view.get("ota") or {}
    online = view.get("presence") == "online"
    items = []

    # ---- connection
    if not online:
        seen = view.get("presence_t")
        when = f" It was last seen {duration((now_ms - seen) / 1000)} ago." if now_ms and seen else ""
        items.append(_item("connection", "Connection", "bad",
                           "The vehicle is offline, so what you see may be out of date." + when,
                           "Check that the vehicle is switched on and has internet."))
    else:
        age = view.get("age_ms")
        if age is not None and age > 5000:
            items.append(_item("connection", "Connection", "warn",
                               "The vehicle is connected, but its latest data is a few seconds old."))
        else:
            items.append(_item("connection", "Connection", "ok", "The vehicle is online and sending data."))

    # ---- vehicle data source and driving state
    source = summary.get("can_source")
    if online:
        if source == "pcan":
            items.append(_item("data", "Vehicle data", "ok", "Receiving live data from the vehicle."))
        elif source == "sim":
            items.append(_item("data", "Vehicle data", "info", "Showing simulated test data, not the real vehicle."))
        elif source in (None, "none"):
            items.append(_item("data", "Vehicle data", "bad", "No data is coming from the vehicle controller.",
                               "Check that the vehicle is switched on and the data cable is connected."))
        if source in ("pcan", "sim") and summary.get("gear") is not None:
            speed = summary.get("speed") or 0
            items.append(_item("driving", "Driving state", "info",
                               f"Gear: {gear_name(summary.get('gear'))}. "
                               + ("The vehicle is stationary." if speed < 0.5 else f"Speed: {speed:.0f} km/h.")))

    # ---- battery
    soc = summary.get("soc")
    if online and soc is not None and source in ("pcan", "sim"):
        if soc < 15:
            items.append(_item("battery", "Battery", "bad", f"Battery is very low ({soc:.0f} %).",
                               "Charge the vehicle soon."))
        elif soc < 30:
            items.append(_item("battery", "Battery", "warn",
                               f"Battery is at {soc:.0f} %. Updates install only above 30 %.", "Consider charging."))
        else:
            items.append(_item("battery", "Battery", "ok", f"Battery is at {soc:.0f} %."))

    # ---- faults raised by the vehicle
    active = [f for f in (faults if faults is not None else view.get("faults") or []) if f.get("state") != "cleared"]
    for f in active:
        title, text, action = FAULTS.get(f.get("code"), (f.get("text") or "Vehicle problem",
                                                         "The vehicle reported a problem.", "Contact support."))
        if f.get("code") == "F-APP-DOWN" and components:
            down = [APP_NAMES.get(n, n) for n, st in (components.get("containers") or {}).items()
                    if n in APP_NAMES and "running" not in str(st).lower()]
            if down:
                text = f"These parts have stopped: {', '.join(down)}."
        items.append(_item("fault:" + str(f.get("code")), title, "bad" if f.get("severity") == "critical" else "warn",
                           text, action))

    # ---- software parts
    if components:
        containers, services = components.get("containers") or {}, components.get("services") or {}
        down = [APP_NAMES.get(n, n) for n in ESSENTIAL_APPS
                if n in containers and "running" not in str(containers[n]).lower()]
        bad_services = [SERVICE_NAMES.get(n, n) for n, st in services.items() if st != "active"]
        if down or bad_services:
            names = ", ".join(down + bad_services)
            items.append(_item("software", "Vehicle software", "bad", f"Not running: {names}.",
                               "Wait a minute. If it stays, contact support."))
        else:
            items.append(_item("software", "Vehicle software", "ok", "All vehicle software parts are running."))

    # ---- updates
    state = ota.get("state") or "idle"
    text, status = UPDATE.get(state, ("Update status is unknown.", "info"))
    action = None
    if state == "downloading" and ota.get("progress") is not None:
        text = f"An update is downloading in the background ({round(ota['progress'] * 100)} %)."
    if state in ("offered",):
        action = "Open Updates to choose when to install it."
    if state == "waiting_conditions":
        advice = blocked_advice(ota.get("blocked_reason"))
        action = advice
        if ota.get("blocked_reason") and not advice:
            text += f" Waiting for: {ota['blocked_reason']}."
    if state == "restart_required":
        advice = blocked_advice(ota.get("blocked_reason"))
        action = advice or "Choose Restart in Updates."
    items.append(_item("updates", "Updates", status, text, action))

    # ---- storage, memory, uptime
    if system:
        free, total = system.get("data_free_mb"), system.get("data_total_mb")
        if free is not None and total:
            pct = round(100 * free / total)
            if pct < 10:
                items.append(_item("storage", "Storage", "bad", f"The vehicle's storage is almost full ({pct} % free).",
                                   "Contact support before installing updates."))
            elif pct < 25:
                items.append(_item("storage", "Storage", "warn", f"Storage is getting full ({pct} % free)."))
            else:
                items.append(_item("storage", "Storage", "ok", f"Plenty of storage left ({pct} % free)."))
        avail, tot = _kb(system.get("mem_available")), _kb(system.get("mem_total"))
        if avail is not None and tot:
            pct = round(100 * avail / tot)
            if pct < 10:
                items.append(_item("memory", "Memory", "warn", f"The vehicle computer's memory is nearly full ({pct} % free)."))
        if system.get("uptime_s") is not None:
            items.append(_item("uptime", "Running time", "info",
                               f"The vehicle computer has been running for {duration(system['uptime_s'])}."))

    # ---- overall
    rank = {"bad": 3, "warn": 2, "info": 1, "ok": 0}
    worst = max((rank[i["status"]] for i in items), default=0)
    status = "offline" if not online else "problem" if worst == 3 else "attention" if worst == 2 else "ok"
    issues = [i["title"] for i in items if i["status"] in ("bad", "warn")]
    if not online:
        headline = "Your vehicle is offline."
    elif status == "ok":
        headline = "Everything is working normally."
    elif status == "attention":
        headline = "Your vehicle works, but something needs attention: " + ", ".join(issues[:3]) + "."
    else:
        headline = "Your vehicle has a problem: " + ", ".join(issues[:3]) + "."
    items.sort(key=lambda i: -rank[i["status"]])
    return {"status": status, "headline": headline, "items": items,
            "generated_ms": now_ms or int(time.time() * 1000)}


def facts(summary: dict) -> str:
    """Plain text of the explained state, the only input the AI agent receives about the vehicle."""
    lines = [f"Overall: {summary['headline']}"]
    for i in summary["items"]:
        lines.append(f"- {i['title']} ({i['status']}): {i['text']}" + (f" Advice: {i['action']}" if i.get("action") else ""))
    return "\n".join(lines)


# ---------- safety net around the AI report ----------
STATUS_RANK = {"ok": 0, "attention": 1, "problem": 2, "offline": 3}
LEVELS = {"ok", "info", "warn", "bad"}
COVER = {  # which words show that the AI report already speaks about a topic
    "connection": ("offline", "online", "connection", "connected"), "data": ("data", "controller", "cable"),
    "battery": ("battery", "charge"), "software": ("software", "service", "part", "running", "app"),
    "storage": ("storage", "space", "disk"), "memory": ("memory",),
}


def _clean(text, limit):
    return " ".join(str(text or "").split())[:limit]


def uniform(rules: dict) -> dict:
    """The rules report in the same shape as the AI report, so the app handles one format."""
    items = [{"title": i["title"], "text": i["text"], "level": i["status"], "action": i.get("action", ""),
              "codes": [i["id"][6:]] if i["id"].startswith("fault:") else [], "source": "rules"} for i in rules["items"]]
    return {"status": rules["status"], "headline": rules["headline"], "summary": rules["headline"], "items": items,
            "generated_ms": rules.get("generated_ms"), "source": "rules"}


def merge(ai: dict | None, rules: dict) -> dict:
    """The AI report is what the owner reads. The fixed rules only make sure that it is not better than the facts:
    the status is never better than the rules say, and every bad or warning item the AI did not mention is added.
    Without an AI report (model down, too slow, invalid) the rules report is used as it is."""
    if not isinstance(ai, dict) or not isinstance(ai.get("items"), list):
        return uniform(rules)
    items = []
    for it in ai["items"][:10]:
        if isinstance(it, dict) and it.get("title"):
            items.append({"title": _clean(it.get("title"), 80), "text": _clean(it.get("text"), 400),
                          "level": it.get("level") if it.get("level") in LEVELS else "info",
                          "action": _clean(it.get("action"), 200),
                          "codes": [str(c)[:40] for c in (it.get("codes") or []) if isinstance(c, (str, int))][:6]})
    ai_status = ai.get("status") if ai.get("status") in STATUS_RANK else "ok"
    # Fault codes in the AI report that are not active now are history: show them as past information, never as current.
    active_codes = {r["id"][6:] for r in rules["items"] if r["id"].startswith("fault:")}
    downgraded = 0
    for it in items:
        faults = [c for c in it["codes"] if c.startswith("F-")]
        if faults and not (set(faults) & active_codes) and it["level"] in ("warn", "bad"):
            it["level"] = "info"
            it["text"] = it["text"] if it["text"].lower().startswith("earlier") else "Earlier: " + it["text"]
            it["action"] = ""
            downgraded += 1
    if downgraded and rules["status"] == "ok" and not any(i["level"] in ("warn", "bad") for i in items):
        ai_status = "ok"
    status, floored = ai_status, False
    if STATUS_RANK[rules["status"]] > STATUS_RANK[ai_status]:
        status, floored = rules["status"], True
    mentioned = " ".join(f"{i['title']} {i['text']} {' '.join(i['codes'])}" for i in items).lower()
    added = []
    for r in rules["items"]:
        if r["status"] not in ("bad", "warn"):
            continue
        key = r["id"]
        if key.startswith("fault:"):
            covered = key[6:].lower() in mentioned
        else:
            covered = any(w in mentioned for w in COVER.get(key, ()))
        if not covered:
            added.append({"title": r["title"], "text": r["text"], "level": r["status"], "action": r.get("action", ""),
                          "codes": [key[6:]] if key.startswith("fault:") else [], "source": "rules"})
    lowered = downgraded and status == "ok"
    headline = rules["headline"] if (floored or lowered) else (_clean(ai.get("headline"), 160) or rules["headline"])
    summary_text = rules["headline"] if lowered else _clean(ai.get("summary"), 500)
    return {"status": status, "headline": headline, "summary": summary_text,
            "items": (added + items)[:12], "generated_ms": rules.get("generated_ms"), "source": "ai",
            "checked": {"status_raised": floored, "items_added": len(added), "history_downgraded": downgraded}}
