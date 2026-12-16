#!/usr/bin/env python3
"""Minimal READ-ONLY Modbus TCP client (pure Python, standard library only).

Only function 0x01 (read coils) and 0x03 (read holding registers) exist here. There is no code for any write function,
so a vehicle controller can never be commanded through this module.
"""
import socket
import struct

READ_COILS, READ_HOLDING = 0x01, 0x03


class ModbusError(OSError):
    pass


class ModbusTcp:
    def __init__(self, host: str, port: int = 502, unit: int = 1, timeout: float = 1.0):
        self.host, self.port, self.unit, self.timeout = host, port, unit, timeout
        self.sock = None
        self.tid = 0

    def close(self):
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass
        self.sock = None

    def _recv(self, n: int) -> bytes:
        data = b""
        while len(data) < n:
            chunk = self.sock.recv(n - len(data))
            if not chunk:
                raise ModbusError("connection closed by the device")
            data += chunk
        return data

    def _read(self, function: int, address: int, count: int) -> bytes:
        if function not in (READ_COILS, READ_HOLDING):
            raise ValueError("read-only client")
        if self.sock is None:
            self.sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
            self.sock.settimeout(self.timeout)
        self.tid = (self.tid + 1) & 0xFFFF
        try:
            self.sock.sendall(struct.pack(">HHHBBHH", self.tid, 0, 6, self.unit, function, address, count))
            tid, proto, length = struct.unpack(">HHH", self._recv(6))
            if tid != self.tid or proto != 0 or not 3 <= length <= 260:
                raise ModbusError("unexpected reply header")
            body = self._recv(length)
            unit, fn = body[0], body[1]
            if fn == function | 0x80:
                raise ModbusError(f"device error code {body[2] if len(body) > 2 else '?'}")
            expected = 2 * count if function == READ_HOLDING else (count + 7) // 8
            if unit != self.unit or fn != function or len(body) != 3 + expected or body[2] != expected:
                raise ModbusError("unexpected reply")
            return body[3:]
        except (OSError, struct.error):
            self.close()   # reconnect on the next read
            raise

    def read_holding(self, address: int, count: int = 1) -> bytes:
        """Raw bytes (big-endian registers) of `count` holding registers."""
        return self._read(READ_HOLDING, address, count)

    def read_coils(self, address: int, count: int = 1) -> list:
        data = self._read(READ_COILS, address, count)
        return [bool(data[i // 8] >> (i % 8) & 1) for i in range(count)]
