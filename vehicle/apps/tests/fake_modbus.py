"""A tiny fake Modbus TCP server for tests (answers function 1 and 3; can be told to fail)."""
import socket, struct, threading

class FakeModbus:
    def __init__(self):
        self.registers, self.coils = {0: 0xFF85}, {4: True}
        self.mode = "ok"            # ok | exception | hang | close
        self.requests, self.writes_seen = 0, 0
        self.srv = socket.socket(); self.srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.srv.bind(("127.0.0.1", 0)); self.srv.listen(5); self.port = self.srv.getsockname()[1]
        self.alive = True
        threading.Thread(target=self._accept, daemon=True).start()
    def _accept(self):
        while self.alive:
            try: c, _ = self.srv.accept()
            except OSError: return
            if not self.alive:
                c.close(); return
            threading.Thread(target=self._serve, args=(c,), daemon=True).start()
    def _serve(self, c):
        try:
            while True:
                h = c.recv(6)
                if len(h) < 6: return
                tid, proto, ln = struct.unpack(">HHH", h)
                body = b""
                while len(body) < ln:
                    part = c.recv(ln - len(body))
                    if not part: return
                    body += part
                unit, fn = body[0], body[1]; self.requests += 1
                if fn not in (1, 3): self.writes_seen += 1
                if self.mode == "close": c.close(); return
                if self.mode == "hang": continue
                if self.mode == "exception" or fn not in (1, 3):
                    out = bytes([unit, fn | 0x80, 2])
                elif fn == 3:
                    addr, qty = struct.unpack(">HH", body[2:6])
                    data = b"".join(struct.pack(">H", self.registers.get(addr + i, 0)) for i in range(qty))
                    out = bytes([unit, 3, len(data)]) + data
                else:
                    addr, qty = struct.unpack(">HH", body[2:6])
                    bits = bytearray((qty + 7) // 8)
                    for i in range(qty):
                        if self.coils.get(addr + i): bits[i // 8] |= 1 << (i % 8)
                    out = bytes([unit, 1, len(bits)]) + bytes(bits)
                c.sendall(struct.pack(">HHH", tid, 0, len(out)) + out)
        except OSError:
            return
    def stop(self):
        self.alive = False
        try: socket.create_connection(("127.0.0.1", self.port), timeout=1).close()   # wake the accept loop
        except OSError: pass
        self.srv.close()
