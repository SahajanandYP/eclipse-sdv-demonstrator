#!/usr/bin/env python3
"""
APM CAN Feeder - SocketCAN to Kuksa Databroker
Reads CAN frames with zero latency, auto-fallback between can1 (hardware PCAN) and can0 (vcan).
"""
import socket
import struct
import time
import os
import sys

def detect_can_interface():
    for iface in ["can1", "can0"]:
        if os.path.exists(f"/sys/class/net/{iface}"):
            return iface
    return "can0"

iface = detect_can_interface()
print(f"[*] APM CAN Feeder starting on interface: {iface}")

# Simple standalone feeder loop
