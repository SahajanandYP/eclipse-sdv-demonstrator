#!/usr/bin/env python3
"""Raw CAN timing probe on Windows (PCAN-USB, LISTEN-ONLY). Nothing is transmitted.

Touch nothing for the first 10 s (it learns which bytes change by themselves: counters, noise).
Then operate ONE control at a time and press Enter at the exact moment you act. Each byte that changes
afterwards is printed once, with how long after your action it arrived.
At the end: every CAN ID with its rate and longest gap.   Usage: python can_raw_probe.py [seconds]
"""
import sys
import threading
import time

import can

DURATION = float(sys.argv[1]) if len(sys.argv) > 1 else 90.0
BASELINE = 10.0
mark = [None]
noisy = set()      # (id, byte) that changed with nobody touching anything
reported = set()   # (id, byte) already printed for the current mark


def keys():
    while True:
        if not sys.stdin.readline():
            return
        reported.clear()
        mark[0] = time.perf_counter()
        print(">>> MARK (you acted now)", flush=True)


def main():
    bus = can.Bus(interface="pcan", channel="PCAN_USBBUS1", bitrate=500000, state=can.BusState.PASSIVE)
    threading.Thread(target=keys, daemon=True).start()
    ids = {}      # id -> [count, last_time, max_gap, last_data]
    changes = {}  # id -> number of data changes
    start = time.perf_counter()
    print(f"Listening for {DURATION:.0f} s (listen-only). Touch NOTHING for {BASELINE:.0f} s ...", flush=True)
    ready = False
    try:
        while time.perf_counter() - start < DURATION:
            if not ready and time.perf_counter() - start >= BASELINE:
                ready = True
                print("READY. Move one control and press Enter at the same instant. Wait 8 s between tries.", flush=True)
            msg = bus.recv(timeout=0.2)
            if msg is None or msg.is_error_frame:
                continue
            now = time.perf_counter()
            data = bytes(msg.data)
            s = ids.get(msg.arbitration_id)
            if s is None:
                ids[msg.arbitration_id] = [1, now, 0.0, data]
                continue
            s[0] += 1
            s[2] = max(s[2], now - s[1])
            s[1] = now
            if data != s[3]:
                changes[msg.arbitration_id] = changes.get(msg.arbitration_id, 0) + 1
                cid = msg.arbitration_id
                diff = [i for i in range(min(len(data), len(s[3]))) if data[i] != s[3][i]]
                if now - start < BASELINE:
                    noisy.update((cid, i) for i in diff)
                elif mark[0] is not None and now - mark[0] < 8:
                    # any ID, so the earliest carrier of the signal shows up
                    new = [i for i in diff if (cid, i) not in noisy and (cid, i) not in reported]
                    if new:
                        reported.update((cid, i) for i in new)
                        print(f"+{(now - mark[0]) * 1000:6.0f} ms  id {cid:08X}  bytes {new}  "
                              f"{s[3].hex(' ')} -> {data.hex(' ')}", flush=True)
                s[3] = data
    finally:
        bus.shutdown()
    secs = time.perf_counter() - start
    print(f"\n{'CAN ID':>10} {'frames':>7} {'rate/s':>7} {'max gap ms':>11} {'changes':>8}")
    for cid, (n, _, gap, _d) in sorted(ids.items()):
        print(f"{cid:>10X} {n:>7} {n / secs:>7.1f} {gap * 1000:>11.0f} {changes.get(cid, 0):>8}")
    if not ids:
        print("No frames received. Check the bus connection and that no other program holds the adapter.")


if __name__ == "__main__":
    main()
