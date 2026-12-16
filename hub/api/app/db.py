"""PostgreSQL access: users, vehicle registry, telemetry history and events."""
import asyncio
import json
import logging
from datetime import datetime, timezone

import asyncpg

from . import config

log = logging.getLogger("sdv.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'viewer',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS user_vehicles (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    vid TEXT NOT NULL,
    PRIMARY KEY (user_id, vid)
);
CREATE TABLE IF NOT EXISTS invites (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    code_hash TEXT NOT NULL,
    expires TIMESTAMPTZ NOT NULL,
    tries INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS vehicles (
    vid TEXT PRIMARY KEY,
    first_seen TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen TIMESTAMPTZ NOT NULL DEFAULT now(),
    meta JSONB NOT NULL DEFAULT '{}'::jsonb
);
CREATE TABLE IF NOT EXISTS telemetry (
    vid TEXT NOT NULL,
    ts TIMESTAMPTZ NOT NULL,
    signal TEXT NOT NULL,
    value DOUBLE PRECISION
);
CREATE INDEX IF NOT EXISTS telemetry_vid_signal_ts ON telemetry (vid, signal, ts DESC);
CREATE TABLE IF NOT EXISTS events (
    id BIGSERIAL PRIMARY KEY,
    vid TEXT NOT NULL,
    ts TIMESTAMPTZ NOT NULL,
    type TEXT NOT NULL,
    code TEXT,
    severity TEXT,
    state TEXT,
    text TEXT,
    payload JSONB
);
CREATE INDEX IF NOT EXISTS events_vid_ts ON events (vid, ts DESC);
"""


def ms_to_dt(ms) -> datetime:
    try:
        return datetime.fromtimestamp(float(ms) / 1000.0, tz=timezone.utc)
    except (TypeError, ValueError):
        return datetime.now(tz=timezone.utc)


class Database:
    def __init__(self) -> None:
        self.pool: asyncpg.Pool | None = None
        self._rows: list[tuple] = []
        self._flush_task: asyncio.Task | None = None

    async def connect(self) -> None:
        for attempt in range(30):
            try:
                self.pool = await asyncpg.create_pool(config.DATABASE_URL, min_size=1, max_size=5)
                break
            except (OSError, asyncpg.PostgresError) as exc:
                log.warning("database not ready (%s), retry %d", exc, attempt + 1)
                await asyncio.sleep(2)
        if self.pool is None:
            raise RuntimeError("could not connect to PostgreSQL")
        async with self.pool.acquire() as con:
            await con.execute(SCHEMA)
        self._flush_task = asyncio.create_task(self._flush_loop())

    async def close(self) -> None:
        if self._flush_task:
            self._flush_task.cancel()
        await self._flush()
        if self.pool:
            await self.pool.close()

    # ---------- users ----------
    async def get_user(self, email: str):
        async with self.pool.acquire() as con:
            return await con.fetchrow("SELECT id, email, password_hash, role FROM users WHERE email=$1", email.lower())

    async def create_user(self, email: str, password_hash: str, role: str) -> bool:
        """Returns False if the email already has an account (which is left unchanged)."""
        async with self.pool.acquire() as con:
            return await con.fetchval(
                "INSERT INTO users (email, password_hash, role) VALUES ($1,$2,$3) ON CONFLICT (email) DO NOTHING "
                "RETURNING id", email.lower(), password_hash, role,
            ) is not None

    async def list_users(self):
        async with self.pool.acquire() as con:
            return await con.fetch(
                "SELECT u.email, u.role, u.created_at, "
                "EXISTS (SELECT 1 FROM invites i WHERE i.user_id = u.id AND i.expires > now()) AS invited, "
                "COALESCE(array_agg(v.vid ORDER BY v.vid) FILTER (WHERE v.vid IS NOT NULL), '{}') AS vehicles "
                "FROM users u LEFT JOIN user_vehicles v ON v.user_id = u.id GROUP BY u.id ORDER BY u.email")

    async def user_vehicles(self, email: str) -> set[str]:
        async with self.pool.acquire() as con:
            rows = await con.fetch(
                "SELECT v.vid FROM user_vehicles v JOIN users u ON u.id = v.user_id WHERE u.email=$1", email.lower())
        return {r["vid"] for r in rows}

    async def set_user_vehicles(self, email: str, vids: list[str]) -> None:
        async with self.pool.acquire() as con, con.transaction():
            uid = await con.fetchval("SELECT id FROM users WHERE email=$1", email.lower())
            await con.execute("DELETE FROM user_vehicles WHERE user_id=$1", uid)
            await con.executemany("INSERT INTO user_vehicles (user_id, vid) VALUES ($1,$2)",
                                  [(uid, vid) for vid in sorted(set(vids))])

    async def set_password(self, email: str, password_hash: str) -> None:
        async with self.pool.acquire() as con:
            await con.execute("UPDATE users SET password_hash=$2 WHERE email=$1", email.lower(), password_hash)

    async def delete_user(self, email: str) -> None:
        async with self.pool.acquire() as con:
            await con.execute("DELETE FROM users WHERE email=$1", email.lower())

    # ---------- invitation and password codes ----------
    async def save_invite(self, email: str, code_hash: str, hours: int) -> None:
        async with self.pool.acquire() as con:
            await con.execute(
                "INSERT INTO invites (user_id, code_hash, expires) "
                "SELECT id, $2, now() + make_interval(hours => $3) FROM users WHERE email=$1 "
                "ON CONFLICT (user_id) DO UPDATE SET code_hash=EXCLUDED.code_hash, expires=EXCLUDED.expires, tries=0",
                email.lower(), code_hash, hours)

    async def try_invite(self, email: str, max_tries: int) -> str | None:
        """Counts a try and returns the stored hash, or None if there is no usable code."""
        async with self.pool.acquire() as con:
            return await con.fetchval(
                "UPDATE invites i SET tries = tries + 1 FROM users u WHERE u.id = i.user_id AND u.email=$1 "
                "AND u.role='owner' AND i.expires > now() AND i.tries < $2 RETURNING i.code_hash",
                email.lower(), max_tries)

    async def delete_invite(self, email: str) -> bool:
        async with self.pool.acquire() as con:
            return await con.fetchval(
                "DELETE FROM invites i USING users u WHERE u.id = i.user_id AND u.email=$1 RETURNING i.user_id",
                email.lower()) is not None

    # ---------- vehicles ----------
    async def touch_vehicle(self, vid: str, meta: dict | None = None) -> None:
        async with self.pool.acquire() as con:
            if meta is None:
                await con.execute(
                    "INSERT INTO vehicles (vid) VALUES ($1) ON CONFLICT (vid) DO UPDATE SET last_seen=now()", vid)
            else:
                await con.execute(
                    "INSERT INTO vehicles (vid, meta) VALUES ($1,$2::jsonb) "
                    "ON CONFLICT (vid) DO UPDATE SET last_seen=now(), meta=EXCLUDED.meta",
                    vid, json.dumps(meta))

    async def list_vehicles(self):
        async with self.pool.acquire() as con:
            return await con.fetch("SELECT vid, first_seen, last_seen, meta FROM vehicles ORDER BY vid")

    # ---------- telemetry history (batched) ----------
    def queue_samples(self, vid: str, ts_ms, signals: dict) -> None:
        ts = ms_to_dt(ts_ms)
        for name, value in signals.items():
            if isinstance(value, bool):
                value = float(value)
            if isinstance(value, (int, float)):
                self._rows.append((vid, ts, name, float(value)))
        if len(self._rows) > 20000:  # protect memory if the database is down
            del self._rows[:10000]

    async def _flush(self) -> None:
        if not self._rows or self.pool is None:
            return
        rows, self._rows = self._rows, []
        try:
            async with self.pool.acquire() as con:
                await con.copy_records_to_table("telemetry", records=rows, columns=["vid", "ts", "signal", "value"])
        except (OSError, asyncpg.PostgresError) as exc:
            log.error("history flush failed, %d rows dropped: %s", len(rows), exc)

    async def _flush_loop(self) -> None:
        last_cleanup = 0.0
        loop = asyncio.get_running_loop()
        while True:
            await asyncio.sleep(1.0)
            await self._flush()
            if loop.time() - last_cleanup > 3600:
                last_cleanup = loop.time()
                try:
                    async with self.pool.acquire() as con:
                        await con.execute(
                            f"DELETE FROM telemetry WHERE ts < now() - interval '{config.HISTORY_DAYS} days'")
                except (OSError, asyncpg.PostgresError) as exc:
                    log.warning("history cleanup failed: %s", exc)

    async def history(self, vid: str, signal: str, minutes: int):
        async with self.pool.acquire() as con:
            return await con.fetch(
                "SELECT ts, value FROM telemetry WHERE vid=$1 AND signal=$2 AND ts > now() - make_interval(mins => $3) "
                "ORDER BY ts", vid, signal, minutes)

    # ---------- events ----------
    async def add_event(self, vid: str, etype: str, payload: dict) -> None:
        async with self.pool.acquire() as con:
            await con.execute(
                "INSERT INTO events (vid, ts, type, code, severity, state, text, payload) "
                "VALUES ($1,$2,$3,$4,$5,$6,$7,$8::jsonb)",
                vid, ms_to_dt(payload.get("t")), etype, payload.get("code"), payload.get("severity"),
                payload.get("state"), payload.get("text"), json.dumps(payload))

    async def latest_events(self):
        """The newest event of every fault code per vehicle, in the order the hub received them."""
        async with self.pool.acquire() as con:
            return await con.fetch(
                "SELECT DISTINCT ON (vid, COALESCE(code, type)) vid, code, type, payload FROM events "
                "ORDER BY vid, COALESCE(code, type), id DESC")

    async def events(self, vid: str, limit: int):
        async with self.pool.acquire() as con:
            return await con.fetch(
                "SELECT ts, type, code, severity, state, text FROM events WHERE vid=$1 ORDER BY ts DESC LIMIT $2",
                vid, limit)


db = Database()
