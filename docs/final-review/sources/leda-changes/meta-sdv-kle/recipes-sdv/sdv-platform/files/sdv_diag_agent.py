#!/usr/bin/env python3
"""sdv-diag-agent: remote diagnostics and fault monitoring.

Answers requests on sdv/fleet/<vid>/diag/req with replies on diag/res/<id>. Resources are shaped after the
SOVD (ISO 17978) ideas (components, faults, data, logs) so OpenSOVD can replace this agent later.
Raises and clears faults as events on sdv/fleet/<vid>/event/fault. Faults survive reboots (/data/sdv/faults.json).
"""
import json
import os
import socket
import time

from sdvcommon import (STATE_DIR, LocalBus, app_manifests, kanto_status, load_conf, now_ms, os_version, read_json,
                       run, setup_logging, topic, write_json)

log = setup_logging("sdv-diag-agent")
FAULTS_FILE = os.path.join(STATE_DIR, "faults.json")
SDV_UNITS = ["sdv-uplink", "sdv-ota-agent", "sdv-diag-agent", "sdv-can-setup", "container-management", "mosquitto"]

FAULT_TEXT = {
    "F-CAN-SILENT": "No vehicle CAN data for more than 2 s",
    "F-CAN-BUSOFF": "Real CAN interface is bus-off or error-passive",
    "F-KUKSA-DOWN": "KUKSA Databroker is not reachable",
    "F-APP-DOWN": "One or more vehicle apps are not running",
    "F-BATT-LOW": "Traction battery below 15 %",
    "F-HUB-OFFLINE": "No connection to the fleet hub",
}


class Diag:
    def __init__(self, conf):
        self.conf = conf
        self.faults = read_json(FAULTS_FILE, {})
        self.summary, self.can, self.summary_t = {}, {}, 0
        self.bus = LocalBus(conf, "sdv-diag-agent",
                            [topic(conf, "diag/req"), topic(conf, "summary"), topic(conf, "local/can")], self.on_msg)

    def on_msg(self, t, payload):
        if t.endswith("/summary") and isinstance(payload, dict):
            self.summary, self.summary_t = payload, time.time()
        elif t.endswith("/local/can") and isinstance(payload, dict):
            self.can = payload
        elif t.endswith("/diag/req") and isinstance(payload, dict):
            req_id = str(payload.get("id", ""))[:32]
            try:
                data = self.answer(payload.get("resource"), payload.get("args") or {})
                res = {"id": req_id, "ok": True, "data": data, "t": now_ms()}
            except Exception as exc:
                res = {"id": req_id, "ok": False, "error": str(exc), "t": now_ms()}
            self.bus.publish(topic(self.conf, f"diag/res/{req_id}"), res, qos=1)

    # ---------- resources ----------
    def answer(self, resource, args):
        if resource == "components":
            units = {u: run(["systemctl", "is-active", u], timeout=5)[1] for u in SDV_UNITS}
            return {"os_version": os_version(), "containers": kanto_status(), "services": units,
                    "apps": {n: m.get("version") for n, m in app_manifests().items()}}
        if resource == "faults":
            return {"active": [f for f in self.faults.values() if f["state"] == "raised"],
                    "history": sorted(self.faults.values(), key=lambda f: f.get("last_t", 0), reverse=True)[:50]}
        if resource == "can":
            out = {"source": self.can}
            for iface in (self.conf["CAN_REAL"], self.conf["CAN_SIM"]):
                code, txt = run(["ip", "-details", "-statistics", "-json", "link", "show", iface], timeout=5)
                out[iface] = json.loads(txt)[0] if code == 0 and txt.startswith("[") else {"present": False}
            return out
        if resource == "system":
            load = open("/proc/loadavg").read().split()[:3]
            mem = {l.split(":")[0]: l.split(":")[1].strip() for l in open("/proc/meminfo") if ":" in l}
            st = os.statvfs("/data") if os.path.exists("/data") else os.statvfs("/")
            temps = []
            for z in sorted(os.listdir("/sys/class/thermal")) if os.path.isdir("/sys/class/thermal") else []:
                try:
                    temps.append(int(open(f"/sys/class/thermal/{z}/temp").read()) / 1000)
                except (OSError, ValueError):
                    pass
            return {"load": load, "mem_total": mem.get("MemTotal"), "mem_available": mem.get("MemAvailable"),
                    "data_free_mb": st.f_bavail * st.f_frsize // (1 << 20),
                    "data_total_mb": st.f_blocks * st.f_frsize // (1 << 20),
                    "uptime_s": float(open("/proc/uptime").read().split()[0]), "temps_c": temps}
        if resource == "ota":
            code, txt = run(["rauc", "status", "--output-format=json"], timeout=10)
            return {"rauc": json.loads(txt) if code == 0 else txt,
                    "agent": read_json(os.path.join(STATE_DIR, "ota-state.json"), {})}
        if resource == "sovd":
            # Read-only pass-through to an Eclipse OpenSOVD server running on the vehicle (ISO 17978 SOVD REST).
            import urllib.request
            base = self.conf.get("SOVD_URL", "http://127.0.0.1:20002").rstrip("/")
            path = "/" + str(args.get("path") or "sovd/v1/components").lstrip("/")
            if ".." in path:
                raise ValueError("invalid SOVD path")
            with urllib.request.urlopen(base + path, timeout=5) as r:
                body = r.read(512 * 1024).decode("utf-8", "replace")
            try:
                return {"path": path, "status": r.status, "body": json.loads(body)}
            except ValueError:
                return {"path": path, "status": r.status, "body": body}
        if resource == "logs":
            name, lines = args.get("name") or "sdv-uplink", int(args.get("lines") or 100)
            if name in app_manifests():
                code, txt = run(["kanto-cm", "logs", "-n", name], timeout=15)
            else:
                code, txt = run(["journalctl", "-u", name, "-n", str(lines), "--no-pager", "-o", "short-iso"],
                                timeout=15)
            return {"name": name, "lines": txt.splitlines()[-lines:]}
        raise ValueError(f"unknown resource {resource}")

    # ---------- fault monitor ----------
    def set_fault(self, code: str, active: bool, severity: str = "warning"):
        f = self.faults.get(code)
        was = f is not None and f["state"] == "raised"
        if active == was:
            return
        t = now_ms()
        if active:
            f = {"code": code, "severity": severity, "state": "raised", "text": FAULT_TEXT.get(code, code),
                 "first_t": (f or {}).get("first_t", t), "last_t": t, "count": (f or {}).get("count", 0) + 1}
        else:
            f = {**f, "state": "cleared", "last_t": t}
        self.faults[code] = f
        write_json(FAULTS_FILE, self.faults)
        log.info("fault %s %s", code, f["state"])
        self.bus.publish(topic(self.conf, "event/fault"), {**f, "vid": self.conf["VEHICLE_ID"], "t": t}, qos=1)

    def monitor(self):
        while True:
            time.sleep(2)
            self.set_fault("F-CAN-SILENT", self.can.get("source") in (None, "none") or time.time() - self.summary_t > 3,
                           "critical")
            soc = self.summary.get("soc")
            live = self.summary.get("can_source") not in (None, "none")
            self.set_fault("F-BATT-LOW", live and soc is not None and soc < 15, "warning")
            try:
                with socket.create_connection((self.conf["KUKSA_HOST"], int(self.conf["KUKSA_PORT"])), timeout=2):
                    kuksa = True
            except OSError:
                kuksa = False
            self.set_fault("F-KUKSA-DOWN", not kuksa, "critical")
            if int(time.time()) % 10 < 2:
                status = kanto_status()
                down = [n for n in app_manifests() if "running" not in status.get(n, "").lower()]
                self.set_fault("F-APP-DOWN", bool(down) and bool(status), "critical")
                if self.can.get("real_present"):
                    code, txt = run(["ip", "-details", "-json", "link", "show", self.conf["CAN_REAL"]], timeout=5)
                    state = ""
                    if code == 0 and txt.startswith("["):
                        state = (((json.loads(txt)[0].get("linkinfo") or {}).get("info_data") or {}).get("state", ""))
                    self.set_fault("F-CAN-BUSOFF", state in ("BUS-OFF", "ERROR-PASSIVE"), "warning")


def main():
    Diag(load_conf()).monitor()


if __name__ == "__main__":
    main()
