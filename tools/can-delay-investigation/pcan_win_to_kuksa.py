#!/usr/bin/env python3
"""Read real PCAN-USB on Windows (bypassing VMware USB passthrough lag) and feed KUKSA on the VM."""
import json
import struct
import threading
import time

import can
import paho.mqtt.client as mqtt
from kuksa_client.grpc import Datapoint, VSSClient

VM_HOST = "192.0.2.128"
KUKSA_PORT = 55555
MQTT_PORT = 1883
VID = "APM-DBW-01"
FRAME_ID = 0x12910109
GEARS = {0x00: 0, 0x01: 1, 0x03: -1}


def decode(data: bytes) -> dict:
    gear, throttle, steer_raw, brake, soc, speed_raw = struct.unpack("<BBhBBH", bytes(data[:8]))
    return {
        "Vehicle.Powertrain.Transmission.CurrentGear": GEARS.get(gear, 0),
        "Vehicle.OBD.ThrottlePosition": min(throttle, 100),
        "Vehicle.Chassis.SteeringWheel.Angle": int(round(steer_raw / 10.0)),
        "Vehicle.Chassis.Brake.PedalPosition": min(brake, 100),
        "Vehicle.Powertrain.TractionBattery.StateOfCharge.Current": float(min(soc, 100)),
        "Vehicle.Speed": round(speed_raw * 6.0 / 140.0, 2),
    }


def silence_sim():
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    c.connect(VM_HOST, MQTT_PORT, 10)
    c.loop_start()
    c.publish(f"sdv/fleet/{VID}/sim/cmd", json.dumps({"scenario": "can_silent"}), qos=1)
    time.sleep(0.3)
    c.loop_stop()


def main():
    silence_sim()
    print(f"Silenced can-sim on {VM_HOST}. Opening PCAN_USBBUS1 at 500 kbps...", flush=True)
    bus = can.Bus(
        interface="pcan",
        channel="PCAN_USBBUS1",
        bitrate=500000,
        state=can.BusState.PASSIVE,
        can_filters=[{"can_id": FRAME_ID, "can_mask": 0x1FFFFFFF, "extended": True}],
    )
    lock = threading.Lock()
    latest = {"values": None, "t": 0.0}

    def reader():
        while True:
            msg = bus.recv(timeout=1.0)
            if msg and msg.arbitration_id == FRAME_ID and len(msg.data) >= 8:
                with lock:
                    latest["values"] = decode(msg.data)
                    latest["t"] = time.time()

    threading.Thread(target=reader, daemon=True).start()

    last_sent = 0.0
    frames = 0
    t_log = time.time()
    while True:
        try:
            with VSSClient(VM_HOST, KUKSA_PORT) as client:
                print(f"Connected to KUKSA Databroker at {VM_HOST}:{KUKSA_PORT}", flush=True)
                while True:
                    with lock:
                        vals, t_f = latest["values"], latest["t"]
                    if vals and t_f != last_sent:
                        client.set_current_values({k: Datapoint(v) for k, v in vals.items()})
                        last_sent = t_f
                        frames += 1
                    if time.time() - t_log >= 5.0:
                        if vals:
                            print(f"OK ({frames/5:.1f} Hz) Gear={vals['Vehicle.Powertrain.Transmission.CurrentGear']} Speed={vals['Vehicle.Speed']} Thr={vals['Vehicle.OBD.ThrottlePosition']} SoC={vals['Vehicle.Powertrain.TractionBattery.StateOfCharge.Current']}", flush=True)
                        else:
                            print("Waiting for 0x12910109 on PCAN_USBBUS1...", flush=True)
                        frames = 0
                        t_log = time.time()
                    time.sleep(0.01)
        except Exception as exc:
            print(f"KUKSA error ({exc}); reconnecting in 2s...", flush=True)
            time.sleep(2)


if __name__ == "__main__":
    main()
