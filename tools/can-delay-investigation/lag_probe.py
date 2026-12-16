import json, sys, time, statistics as st
import paho.mqtt.client as mqtt
DUR = float(sys.argv[1]) if len(sys.argv) > 1 else 20
base = "sdv/fleet/APM-DBW-01/"
rows, other, last = [], {}, {}
def on_connect(c, *a):
    c.subscribe(base + "#")
def on_msg(c, u, m):
    now = time.time() * 1000
    t = m.topic[len(base):]
    other[t.split("/")[0]] = other.get(t.split("/")[0], 0) + 1
    if m.retain and t != "live":
        if t in ("local/can", "meta"): print("retained", t, m.payload.decode()[:300])
        return
    if t == "live":
        d = json.loads(m.payload); rows.append((now, d))
        s = d.get("s", {})
        for k, v in s.items():
            short = k.split(".")[-1]
            if short in ("CurrentGear", "ThrottlePosition", "Speed") and last.get(short) != v:
                last[short] = v
                tm = d.get("t", {})
                print(time.strftime("%H:%M:%S"), short, "->", v, "| pub-can ms:", (tm.get("pub", 0) - tm.get("can", 0)) if tm.get("can") else "?", flush=True)
    elif t == "local/can":
        print("local/can", m.payload.decode()[:200])
c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
c.on_connect, c.on_message = on_connect, on_msg
c.connect("192.0.2.128", 1883, 10); c.loop_start(); time.sleep(DUR); c.loop_stop()
print("topics:", other)
if rows:
    gaps = [b[0] - a[0] for a, b in zip(rows, rows[1:])]
    pc = [r[1]["t"]["pub"] - r[1]["t"]["can"] for r in rows if r[1].get("t", {}).get("can")]
    off = [n - d["t"]["pub"] for n, d in rows if d.get("t", {}).get("pub")]
    q = lambda x: (round(min(x)), round(st.median(x)), round(max(x))) if x else None
    print("live msgs", len(rows), "rate/s", round(len(rows) / DUR, 1))
    print("gap ms (min,med,max)", q(gaps))
    print("pub-can ms (min,med,max)", q(pc))
    print("laptop_now - pub ms (min,med,max; includes clock offset)", q(off))
    seqs = [d.get("seq") for _, d in rows]
    print("seq first/last", seqs[0], seqs[-1], "example:", json.dumps(rows[-1][1])[:400])
