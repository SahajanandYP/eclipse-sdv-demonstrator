"""One-time codes with which a vehicle owner sets their own password. The hub keeps only a keyed hash, the code
travels only in the email, it works once, expires, and is destroyed after a few wrong tries."""
import asyncio
import hashlib
import hmac
import logging
import secrets
import smtplib
import time

from . import config, mail
from .db import db

log = logging.getLogger("sdv.invites")
ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"   # no 0/O or 1/I
LENGTH = 8
HOURS = 48
MAX_TRIES = 5
_requests: dict[str, list[float]] = {}


def normalise(code: str) -> str:
    return "".join(c for c in code.upper() if c.isalnum())


def digest(email: str, code: str) -> str:
    return hmac.new(config.JWT_SECRET.encode(), f"invite:{email}:{normalise(code)}".encode(), hashlib.sha256).hexdigest()


def may_request(email: str) -> bool:
    """Self-service requests: one per minute and five per hour for an address, so nobody can flood an inbox."""
    t = time.monotonic()
    recent = [x for x in _requests.get(email, []) if t - x < 3600]
    if len(recent) >= 5 or (recent and t - recent[-1] < 60):
        return False
    if len(_requests) > 5000:
        _requests.clear()
    _requests[email] = recent + [t]
    return True


async def send_code(email: str, reset: bool) -> None:
    """Creates a new code (replacing any earlier one) and emails it. Raises if the email cannot be sent."""
    code = "".join(secrets.choice(ALPHABET) for _ in range(LENGTH))
    vehicles = sorted(await db.user_vehicles(email))
    message = mail.invitation(email, f"{code[:4]}-{code[4:]}", HOURS, vehicles, reset)
    await db.save_invite(email, digest(email, code), HOURS)
    try:
        await asyncio.to_thread(mail.send, message)
    except (OSError, smtplib.SMTPException):
        await db.delete_invite(email)
        raise


async def send_reset_quietly(email: str) -> None:
    try:
        await send_code(email, reset=True)
    except Exception as exc:  # the requester gets the same answer either way
        log.warning("could not email a password code: %s", type(exc).__name__)


async def redeem(email: str, code: str) -> bool:
    """True exactly once for the right code. Every call counts as a try."""
    stored = await db.try_invite(email, MAX_TRIES)
    if stored is None or not hmac.compare_digest(stored, digest(email, code)):
        return False
    return await db.delete_invite(email)
