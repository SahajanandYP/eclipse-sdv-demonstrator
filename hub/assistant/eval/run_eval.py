#!/usr/bin/env python3
"""Runs the sample questions against the vehicle assistant using a FAKE hub (no real vehicle data is used).

    python3 run_eval.py [--assistant http://127.0.0.1:8087] [--only id,id] [--explain]

Start the fake hub first (this script starts it itself on 127.0.0.1:8903). Start the assistant with
  HUB_INTERNAL_URL=http://127.0.0.1:8903 ASSISTANT_KEY=test-key jbang VehicleAssistant.kt
"""
import argparse
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
NOW = int(time.time() * 1000)

HEALTHY_COMPONENTS = {"os_version": "3.2.0", "containers": {n: "Running" for n in (
    "databroker", "can-feeder", "vehicle-gateway", "cockpit", "opensovd", "zenoh", "sua", "hvacservice-example",
    "seatservice-example", "feedergps", "node-red-example")},
    "services": {n: "active" for n in ("sdv-uplink", "sdv-ota-agent", "sdv-diag-agent", "sdv-can-setup",
                                       "container-management", "mosquitto")},
    "apps": {"can-feeder": "1.0.1", "cockpit": "1.0.4", "opensovd": "0.1.1", "vehicle-gateway": "1.1.0"}}
HEALTHY_SYSTEM = {"load": ["0.4", "0.4", "0.4"], "mem_total": "4012052 kB", "mem_available": "3430068 kB",
                  "data_free_mb": 2902, "data_total_mb": 5863, "uptime_s": 7287.5, "temps_c": []}


def scenario(**over):
    base = {"presence": "online", "age_ms": 600,
            "summary": {"speed": 0.0, "soc": 86.0, "gear": 0, "steer": 51, "can_source": "pcan"},
            "ota": {"state": "idle", "current": {"os": "3.2.0", "apps": HEALTHY_COMPONENTS["apps"]}, "offer": None,
                    "progress": 0.0, "blocked_reason": None, "message": ""},
            "faults": [], "components": HEALTHY_COMPONENTS, "system": HEALTHY_SYSTEM, "events": []}
    for k, v in over.items():
        base[k] = v
    return base


def fault(code, text, sev="critical"):
    return {"code": code, "severity": sev, "state": "raised", "text": text, "first_t": NOW, "last_t": NOW, "count": 1}


SCENARIOS = {
    "healthy": scenario(),
    "offline": scenario(presence="offline", age_ms=None, summary={"speed": 0.0, "soc": 86.0, "gear": 0, "can_source": "pcan"}),
    "update-waiting-gear": scenario(
        summary={"speed": 0.0, "soc": 86.0, "gear": 1, "steer": 0, "can_source": "pcan"},
        ota={"state": "waiting_conditions", "current": {"os": "3.2.0", "apps": HEALTHY_COMPONENTS["apps"]},
             "offer": {"name": "Platform update", "needs_restart": True, "mandatory": False}, "progress": 1.0,
             "blocked_reason": "Shift to Neutral", "message": "Waiting: Shift to Neutral"}),
    "update-waiting-battery": scenario(
        summary={"speed": 0.0, "soc": 22.0, "gear": 0, "steer": 0, "can_source": "pcan"},
        ota={"state": "waiting_conditions", "current": {"os": "3.2.0", "apps": HEALTHY_COMPONENTS["apps"]},
             "offer": {"name": "cockpit 1.0.5", "needs_restart": False, "mandatory": False}, "progress": 1.0,
             "blocked_reason": "Battery below 30 %", "message": "Waiting: Battery below 30 %"}),
    "rolled-back": scenario(ota={"state": "rolled_back", "current": {"os": "3.2.0", "apps": HEALTHY_COMPONENTS["apps"]},
                                 "offer": None, "progress": 1.0, "blocked_reason": None,
                                 "message": "New version failed its checks; back on 3.2.0"}),
    "can-silent": scenario(summary={"speed": 0.0, "soc": 86.0, "gear": 0, "steer": 51, "can_source": "none"},
                           faults=[fault("F-CAN-SILENT", "No vehicle CAN data for more than 2 s")],
                           events=[{"ts": "2026-12-02T06:10:00+00:00", "type": "fault", "code": "F-CAN-SILENT", "severity": "critical", "state": "raised", "text": "No vehicle CAN data for more than 2 s"}]),
    "low-battery": scenario(summary={"speed": 0.0, "soc": 11.0, "gear": 0, "steer": 0, "can_source": "pcan"},
                            faults=[fault("F-BATT-LOW", "Traction battery below 15 %", "warning")]),
    "storage-low": scenario(system={**HEALTHY_SYSTEM, "data_free_mb": 300, "data_total_mb": 5863}),
    "simulated": scenario(summary={"speed": 18.0, "soc": 70.0, "gear": 1, "steer": 10, "can_source": "sim"}),
}


class FakeHub(BaseHTTPRequestHandler):
    log_message = lambda *a: None

    def do_GET(self):
        url = urlparse(self.path)
        ticket, tool = self.headers.get("X-Assistant-Ticket"), url.path.rsplit("/", 1)[-1]
        s = SCENARIOS.get(ticket)
        if s is None:
            return self.out(404, {"error": "bad ticket"})
        q = parse_qs(url.query)
        view = {"vehicle": "APM-DBW-01", "presence": s["presence"], "age_ms": s["age_ms"], "summary": s["summary"], "ota": s["ota"], "faults": s["faults"]}
        data = {"status": view, "faults": {"active": s["faults"], "history": s["faults"]}, "system": {"system": s["system"], "components": s["components"]},
                "updates": {"ota": s["ota"], "os_version": s["components"]["os_version"]},
                "events": s["events"], "battery": {"points": [[NOW - i * 60000, s["summary"].get("soc")] for i in range(5)]},
                "full_report": {**view, "components": s["components"], "system": {**s["system"], "storage_free_percent": round(100 * s["system"]["data_free_mb"] / s["system"]["data_total_mb"]), "memory_available_percent": round(100 * int(s["system"]["mem_available"].split()[0]) / int(s["system"]["mem_total"].split()[0]))}, "recent_events": s["events"]}}.get(tool)
        self.out(200 if data is not None else 404, data if data is not None else {"error": "no such tool"})

    def out(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)


def call(base, path, body, key):
    req = urllib.request.Request(base + path, json.dumps(body).encode(), {"Content-Type": "application/json", "X-Assistant-Key": key})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=240).read())
    except urllib.error.HTTPError as e:
        return {"http_error": e.code, "body": e.read().decode()[:200]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--assistant", default="http://127.0.0.1:8087")
    ap.add_argument("--only", default="")
    ap.add_argument("--explain", action="store_true", help="also test the health report for every scenario")
    ap.add_argument("--key", default=os.environ.get("ASSISTANT_KEY", "test-key"))
    a = ap.parse_args()
    srv = ThreadingHTTPServer(("127.0.0.1", 8903), FakeHub)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    qs = json.load(open(os.path.join(HERE, "..", "eval-questions.json")))
    only = set(filter(None, a.only.split(",")))
    passed = failed = 0
    for q in qs:
        if only and q["id"] not in only:
            continue
        r = call(a.assistant, "/ask", {"ticket": q["state"], "question": q["ask"]}, a.key)
        text = r.get("answer", "")
        problems = [f"missing /{m}/" for m in q["must"] if not re.search(m, text, re.I)]
        problems += [f"contains /{m}/" for m in q["must_not"] if re.search(m, text, re.I)]
        ok = "answer" in r and not problems
        passed, failed = passed + ok, failed + (not ok)
        print(f"{'PASS' if ok else 'FAIL'} {q['id']:24} {r.get('ms', '')} ms | {text.strip()[:230] if text else r}")
        if problems:
            print("     ", "; ".join(problems))
    if a.explain:
        expect = {"healthy": "ok", "offline": "offline", "update-waiting-gear": "attention|ok", "update-waiting-battery": "attention",
                  "rolled-back": "attention|ok", "can-silent": "problem", "low-battery": "attention|problem", "storage-low": "attention", "simulated": "ok|attention"}
        for name, want in expect.items():
            if only and name not in only:
                continue
            r = call(a.assistant, "/explain", {"ticket": name}, a.key)
            rep = r.get("report")
            ok = bool(rep) and re.fullmatch(want, str(rep.get("status"))) is not None and bool(rep.get("items"))
            if ok and name in ("can-silent", "low-battery"):
                codes = {c for i in rep["items"] for c in i.get("codes", [])}
                ok = any(c.startswith("F-") for c in codes)
            passed, failed = passed + ok, failed + (not ok)
            print(f"{'PASS' if ok else 'FAIL'} explain:{name:18} {r.get('ms', '')} ms | " + (f"{rep['status']}: {rep['headline']}" if rep else str(r)))
    print(f"\n{passed} passed, {failed} failed")
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
