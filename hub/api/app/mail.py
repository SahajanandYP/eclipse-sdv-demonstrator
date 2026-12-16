"""Sends invitation codes by email through any SMTP account (settings in hub/.env, see scripts/setup-email.sh)."""
import smtplib
import ssl
from email.message import EmailMessage

from . import config


def configured() -> bool:
    return bool(config.SMTP_HOST and config.SMTP_USER and config.SMTP_PASSWORD)


def invitation(to: str, code: str, hours: int, vehicles: list[str], reset: bool) -> EmailMessage:
    msg = EmailMessage()
    msg["To"] = to
    msg["From"] = config.SMTP_FROM or config.SMTP_USER
    msg["Subject"] = "Your My Vehicle password code" if reset else "You are invited to My Vehicle"
    start = "A password code was requested for your account." if reset else "You have been given access to your vehicle."
    cars = f"Vehicle: {', '.join(vehicles)}\n" if vehicles else ""
    msg.set_content(
        f"{start}\n\n{cars}Your one-time code: {code}\n\n"
        "In the My Vehicle app choose \"I have a code\", enter your email and this code, "
        "and choose your own password.\n"
        + (f"Server: https://{config.HUB_HOST}\n" if config.HUB_HOST else "")
        + f"\nThe code works once and expires in {hours} hours. Never share it. "
          "If you did not expect this email, ignore it.\n")
    return msg


def send(msg: EmailMessage) -> None:
    """Blocking; call it in a thread. The connection is always encrypted and the certificate checked."""
    context = ssl.create_default_context()
    if config.SMTP_PORT == 465:
        with smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT, timeout=20, context=context) as smtp:
            smtp.login(config.SMTP_USER, config.SMTP_PASSWORD)
            smtp.send_message(msg)
    else:
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=20) as smtp:
            smtp.starttls(context=context)
            smtp.login(config.SMTP_USER, config.SMTP_PASSWORD)
            smtp.send_message(msg)
