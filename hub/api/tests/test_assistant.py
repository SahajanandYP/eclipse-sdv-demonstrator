"""Hub-side tests for the vehicle assistant (tickets, read-only tool routes, owner limits, report safety net).

Run inside a throwaway container with a throwaway PostgreSQL (see docs/ECLIPSE-NEXT.md); uses a fake assistant service.
"""
import asyncio, hashlib, hmac, json, sys, threading, time, urllib.error, urllib.request as u
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
sys.path.insert(0, "/srv")
import uvicorn
from app.main import app
from app.fleet import fleet, now_ms
from app import assistant, config

async def _nothing(): pass
fleet.start = _nothing
KEY = hmac.new(config.JWT_SECRET.encode(), b"assistant", hashlib.sha256).hexdigest()
seen, mode = [], {"report": None, "fail": False, "free": 100}


def tool(ticket, name):
    r = u.Request("http://127.0.0.1:8000/internal/assistant/" + name, headers={"X-Assistant-Ticket": ticket})
    try:
        return json.loads(u.urlopen(r, timeout=10).read())
    except urllib.error.HTTPError as e:
        return {"http": e.code}


class Fake(BaseHTTPRequestHandler):
    log_message = lambda *a: None

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.headers.get("X-Assistant-Key") != KEY:
            return self.out(403, {})
        seen.append(self.path)
        if mode["fail"]:
            return self.out(502, {"error": "x"})
        full = tool(body["ticket"], "full_report")
        if self.path == "/ask":
            return self.out(200, {"answer": "OK for " + str(full.get("vehicle")), "ms": 5})
        self.out(200, {"report": mode["report"] or {"status": "ok", "headline": "All fine", "summary": "Fine.", "items": [
            {"title": "Everything", "text": "Looks fine", "level": "ok", "action": "", "codes": []}]}})

    def out(self, c, o):
        b = json.dumps(o).encode()
        self.send_response(c); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)


threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", 8088), Fake).serve_forever, daemon=True).start()
config.ASSISTANT_URL = "http://127.0.0.1:8088"
srv = uvicorn.Server(uvicorn.Config(app, port=8000, log_level="error"))
fails = []


def req(method, path, tok=None, body=None, public=True, hdr=None):
    h = {"Content-Type": "application/json", **(hdr or {})}
    if tok:
        h["Authorization"] = "Bearer " + tok
    if public:
        h["X-SDV-Via"] = "public"
    try:
        r = u.urlopen(u.Request("http://127.0.0.1:8000" + path, json.dumps(body).encode() if body is not None else None, h, method=method), timeout=20)
        return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def check(n, ok):
    print(("PASS " if ok else "FAIL ") + n)
    ok or fails.append(n)


async def main():
    task = asyncio.create_task(srv.serve())
    while not srv.started:
        await asyncio.sleep(.1)
    r = lambda *a, **k: asyncio.to_thread(req, *a, **k)

    async def diag(vid, resource, args=None):
        v = fleet.vehicles[vid]
        if v["presence"] != "online":
            raise asyncio.TimeoutError
        d = {"faults": {"active": list(v["faults"].values()), "history": []},
             "components": {"os_version": "3.2.0", "containers": {"databroker": "Running"}, "services": {"sdv-uplink": "active"}, "apps": {}},
             "system": {"data_free_mb": mode["free"], "data_total_mb": 5000, "mem_available": "3000000 kB", "mem_total": "4000000 kB", "uptime_s": 9000},
             "ota": {"rauc": {"booted": "A", "slots": []}}}[resource]
        return {"ok": True, "data": d}
    fleet.request = diag
    for vid in ("CAR-A", "CAR-B"):
        v = fleet.vehicle(vid)
        v["presence"], v["live_t"] = "online", now_ms()
        v["summary"] = {"speed": 0.0, "soc": 80.0, "gear": 0, "can_source": "pcan"}
    L = "/api/v1/auth/login"
    _, b = await r("POST", L, body={"email": "admin@test.local", "password": "admin-test-pass"}, public=False)
    A = b["token"]
    await r("POST", "/api/v1/users", A, {"email": "asha@test.local", "password": "owner-pass-1", "role": "owner", "vehicles": ["CAR-A"]}, public=False)
    _, b = await r("POST", L, body={"email": "asha@test.local", "password": "owner-pass-1"})
    O = b["token"]
    # --- tool routes
    s, _ = await r("GET", "/internal/assistant/status", hdr={"X-Assistant-Ticket": "x"}, public=False); check("tool route needs a valid ticket", s == 403)
    t = assistant.new_ticket("CAR-A")
    s, b = await r("GET", "/internal/assistant/status", hdr={"X-Assistant-Ticket": t}, public=False); check("ticket gives only its vehicle", s == 200 and b["vehicle"] == "CAR-A" and b["summary"]["soc"] == 80.0)
    s, _ = await r("GET", "/internal/assistant/status", hdr={"X-Assistant-Ticket": t}, public=True); check("tool route hidden from internet", s == 404)
    s, b = await r("GET", "/internal/assistant/system", hdr={"X-Assistant-Ticket": t}, public=False); check("storage percent added", b["system"]["storage_free_percent"] == 2 and b["system"]["memory_available_percent"] == 75)
    s, b = await r("GET", "/internal/assistant/full_report", hdr={"X-Assistant-Ticket": t}, public=False); check("full report separates current faults from history", s == 200 and "components" in b and "earlier_events" in b and b["active_faults_now"] == [] and "HISTORY" in b["events_note"])
    s, _ = await r("GET", "/internal/assistant/delete_everything", hdr={"X-Assistant-Ticket": t}, public=False); check("unknown tool refused", s == 404)
    s, _ = await r("POST", "/internal/assistant/status", hdr={"X-Assistant-Ticket": t}, public=False); check("tool routes are read-only", s == 405)
    assistant._tickets[t] = ("CAR-A", time.monotonic() - 1)
    s, _ = await r("GET", "/internal/assistant/status", hdr={"X-Assistant-Ticket": t}, public=False); check("expired ticket refused", s == 403)
    # --- ask
    s, b = await r("POST", "/api/v1/vehicles/CAR-A/assistant", O, {"question": "Is it ok?"}); check("owner asks about own vehicle", s == 200 and b["answer"] == "OK for CAR-A")
    s, _ = await r("POST", "/api/v1/vehicles/CAR-B/assistant", O, {"question": "Is it ok?"}); check("owner cannot ask about another", s == 404)
    s, _ = await r("POST", "/api/v1/vehicles/CAR-A/assistant", body={"question": "x"}); check("login needed", s == 401)
    s, _ = await r("POST", "/api/v1/vehicles/CAR-A/assistant", O, {"question": "x" * 501}); check("long question refused", s == 400)
    for _i in range(5):
        await r("POST", "/api/v1/vehicles/CAR-A/assistant", O, {"question": "again"})
    s, _ = await r("POST", "/api/v1/vehicles/CAR-A/assistant", O, {"question": "again"}); check("owner limited to 6 questions a minute", s == 429)
    # --- health report
    s, b = await r("GET", "/api/v1/vehicles/CAR-A/health", O); check("report at once, AI pending", s == 200 and b["ai_state"] == "pending" and b["source"] == "rules" and b["headline"])
    await asyncio.sleep(1.5)
    s, b = await r("GET", "/api/v1/vehicles/CAR-A/health", O); check("AI report ready", b["ai_state"] == "ready" and b["source"] == "ai" and "technical" in b)
    check("storage warning the AI missed was added by the safety net", any(i.get("source") == "rules" and i["title"] == "Storage" for i in b["items"]) and b["status"] != "ok")
    n = len(seen)
    await r("GET", "/api/v1/vehicles/CAR-A/health", O); check("cached: no second AI run", len(seen) == n)
    s, _ = await r("GET", "/api/v1/vehicles/CAR-B/health", O); check("owner cannot read another vehicle's report", s == 404)
    fleet.vehicles["CAR-B"]["presence"] = "offline"
    await r("GET", "/api/v1/vehicles/CAR-B/health", A, public=False); await asyncio.sleep(1.5)
    _, b = await r("GET", "/api/v1/vehicles/CAR-B/health", A, public=False); check("AI says ok but offline: status raised", b["status"] == "offline" and b["checked"]["status_raised"] and "offline" in b["headline"].lower())
    fleet.vehicles["CAR-B"]["presence"] = "online"
    fleet.vehicles["CAR-B"]["faults"] = {"F-KUKSA-DOWN": {"code": "F-KUKSA-DOWN", "severity": "critical", "state": "raised", "text": "x"}}
    await r("GET", "/api/v1/vehicles/CAR-B/health", A, public=False); await asyncio.sleep(1.5)
    _, b = await r("GET", "/api/v1/vehicles/CAR-B/health", A, public=False); check("fault the AI left out is added with its code", any("F-KUKSA-DOWN" in i["codes"] for i in b["items"]) and b["status"] == "problem")
    # history must never look current: the AI reports a fault that is not active now
    mode["report"] = {"status": "attention", "headline": "Apps were not running", "summary": "Apps are not running and there is no CAN data.",
                      "items": [{"title": "Apps not running", "text": "One or more apps are not running.", "level": "warn", "action": "Restart", "codes": ["F-APP-DOWN"]},
                                {"title": "No CAN data", "text": "No data.", "level": "bad", "action": "Check cable", "codes": ["F-CAN-SILENT"]}]}
    fleet.vehicles["CAR-A"]["summary"]["soc"] = 77.0
    mode["free"] = 3000          # healthy storage, so only the history is in question
    fleet.vehicles["CAR-A"]["live_t"] = now_ms() + 3_600_000   # fresh data for the rest of the test
    await r("GET", "/api/v1/vehicles/CAR-A/health", O); await asyncio.sleep(1.5)
    _, b = await r("GET", "/api/v1/vehicles/CAR-A/health", O)
    check("past faults shown as earlier information, not current warnings", all(i["level"] in ("info", "ok") for i in b["items"] if "F-APP-DOWN" in i["codes"] or "F-CAN-SILENT" in i["codes"]) and all(i["text"].startswith("Earlier") for i in b["items"] if "F-APP-DOWN" in i["codes"]))
    print("   detail:", b["status"], b["headline"], [(i["title"], i["level"]) for i in b["items"]])
    check("status is ok and the headline calm when only history was reported", b["status"] == "ok" and b["checked"]["history_downgraded"] == 2 and "working normally" in b["headline"].lower())
    fleet.vehicles["CAR-A"]["faults"] = {"F-APP-DOWN": {"code": "F-APP-DOWN", "severity": "critical", "state": "raised", "text": "x"}}
    fleet.vehicles["CAR-A"]["summary"]["soc"] = 76.0
    await r("GET", "/api/v1/vehicles/CAR-A/health", O); await asyncio.sleep(1.5)
    _, b = await r("GET", "/api/v1/vehicles/CAR-A/health", O)
    check("a fault that IS active stays a current problem", any("F-APP-DOWN" in i["codes"] and i["level"] in ("warn", "bad") for i in b["items"]) and b["status"] in ("attention", "problem"))
    fleet.vehicles["CAR-A"]["faults"] = {}
    mode["free"] = 100
    mode["report"] = {"status": "problem", "headline": "<b>bad</b>", "summary": "s" * 900, "items": [{"title": "T", "text": "x", "level": "weird", "codes": [1, "F-KUKSA-DOWN"]}, "junk", {"nothing": 1}]}
    fleet.vehicles["CAR-A"]["summary"]["soc"] = 50.0
    await r("GET", "/api/v1/vehicles/CAR-A/health", O); await asyncio.sleep(1.5)
    _, b = await r("GET", "/api/v1/vehicles/CAR-A/health", O); check("odd AI output is cleaned", len(b["summary"]) <= 500 and all(i["level"] in ("ok", "info", "warn", "bad") for i in b["items"]) and len(b["items"]) >= 1)
    mode["fail"] = True
    fleet.vehicles["CAR-A"]["summary"]["soc"] = 40.0
    await r("GET", "/api/v1/vehicles/CAR-A/health", O); await asyncio.sleep(1.5)
    s, b = await r("GET", "/api/v1/vehicles/CAR-A/health", O); check("assistant down: rules report still works", s == 200 and b["source"] == "rules" and b["headline"])
    s, _ = await r("POST", "/api/v1/vehicles/CAR-A/assistant", A, {"question": "hi"}, public=False); check("assistant down: clear error", s == 503)
    config.ASSISTANT_URL = ""
    fleet.vehicles["CAR-A"]["summary"]["soc"] = 41.0
    s, b = await r("GET", "/api/v1/vehicles/CAR-A/health", O); check("assistant off: rules only", s == 200 and b["ai_state"] == "unavailable")
    srv.should_exit = True
    await task
    print("FAILED " + str(fails) if fails else "ALL PASSED")
    sys.exit(bool(fails))

asyncio.run(main())
