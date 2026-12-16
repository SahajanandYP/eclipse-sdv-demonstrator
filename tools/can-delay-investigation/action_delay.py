#!/usr/bin/env python3
"""Measures control -> KUKSA delay. Nothing is sent to the vehicle.

Press Enter at the SAME moment you move a control (gear, pedal, steering). The time until KUKSA first
receives a changed value is printed. Everything after KUKSA (gateway, MQTT, cockpit) was measured < 0.15 s.
"""
import sys
import threading
import time

from kuksa_client.grpc import VSSClient

HOST, PORT = "192.0.2.128", 55555
SIGNALS = {
    "Vehicle.Powertrain.Transmission.CurrentGear": ("gear", 0),
    "Vehicle.OBD.ThrottlePosition": ("throttle", 2),
    "Vehicle.Chassis.Brake.PedalPosition": ("brake", 2),
    "Vehicle.Chassis.SteeringWheel.Angle": ("steering", 2),
}
mark = [None]
seen = set()
results = []


def keys():
    while True:
        if not sys.stdin.readline():  # no keyboard attached
            return
        mark[0] = time.perf_counter()
        seen.clear()
        print(">>> marked: waiting for a change...", flush=True)


def main():
    threading.Thread(target=keys, daemon=True).start()
    last = {}
    with VSSClient(HOST, PORT) as client:
        print("Ready. Move ONE control and press Enter at the same instant. Wait 8 s between tries. Ctrl+C ends.")
        for updates in client.subscribe_current_values(list(SIGNALS)):
            now = time.perf_counter()
            for path, point in updates.items():
                if point is None or point.value is None:
                    continue
                name, band = SIGNALS[path]
                old = last.get(path)
                if old is not None and abs(point.value - old) <= band:
                    continue
                last[path] = point.value
                if old is None:
                    continue
                delta = None if mark[0] is None else now - mark[0]
                if delta is not None and delta < 10 and name not in seen:
                    seen.add(name)
                    results.append(delta)
                    print(f"    {name}: {old} -> {point.value}   {delta:.2f} s after your action", flush=True)
                else:
                    print(f"{time.strftime('%H:%M:%S')}  {name}: {old} -> {point.value}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        if results:
            ordered = sorted(results)
            print(f"\n{len(ordered)} measurements: min {ordered[0]:.2f} s, "
                  f"median {ordered[len(ordered) // 2]:.2f} s, max {ordered[-1]:.2f} s")
