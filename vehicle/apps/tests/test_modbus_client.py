#!/usr/bin/env python3
"""Tests the read-only Modbus TCP client against a fake device. Run: python3 vehicle/apps/tests/test_modbus_client.py"""
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
import modbus_client as m
from fake_modbus import FakeModbus
FAILS = []
def check(n, ok):
    print(("PASS " if ok else "FAIL ") + n); ok or FAILS.append(n)
dev = FakeModbus(); dev.registers.update({0: 0xFF85, 1: 0x0001, 2: 0x0002})
c = m.ModbusTcp("127.0.0.1", dev.port, 1, 0.5)
check("reads one holding register", c.read_holding(0, 1) == bytes([0xFF, 0x85]))
check("reads two registers as 4 bytes", c.read_holding(1, 2) == bytes([0, 1, 0, 2]))
check("reads coils", c.read_coils(2, 3) == [False, False, True])
try: c._read(0x06, 0, 1); ok = False
except ValueError: ok = True
check("write functions do not exist", ok and not hasattr(c, "write_register") and not hasattr(c, "write_coil") and dev.writes_seen == 0)
dev.mode = "exception"
try: c.read_holding(0, 1); ok = False
except m.ModbusError as e: ok = "device error" in str(e)
check("device error code is reported", ok)
dev.mode = "hang"
t = time.time()
try: c.read_holding(0, 1); ok = False
except OSError: ok = time.time() - t < 2
check("a silent device times out quickly", ok)
dev.mode = "close"
try: c.read_holding(0, 1); ok = False
except OSError: ok = True
check("a closed connection raises", ok)
dev.mode = "ok"
check("reconnects by itself afterwards", c.read_holding(0, 1) == bytes([0xFF, 0x85]))
dev.stop(); c.close()
try: m.ModbusTcp("127.0.0.1", dev.port, 1, 0.3).read_holding(0, 1); ok = False
except OSError: ok = True
check("unreachable device raises", ok)
print("\nALL PASSED" if not FAILS else f"\nFAILED: {FAILS}")
sys.exit(1 if FAILS else 0)
