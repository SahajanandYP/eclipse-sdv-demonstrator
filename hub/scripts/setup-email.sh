#!/usr/bin/env bash
# Stores the email account that sends owner invitation codes in hub/.env. Run it yourself; the password is not shown.
# Gmail: turn on 2-Step Verification, create an "App password" and use that, not your normal password.
#   ./scripts/setup-email.sh
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] || { echo "hub/.env not found"; exit 1; }
read -rp "SMTP server [smtp.gmail.com]: " HOST; HOST=${HOST:-smtp.gmail.com}
read -rp "Port [587]: " PORT; PORT=${PORT:-587}
read -rp "Email account that sends the codes: " USER_
read -rsp "App password for that account (hidden): " PASS; echo
case "$HOST" in smtp.gmail.com) PASS=${PASS// /} ;; esac
[ -n "$USER_" ] && [ -n "$PASS" ] || { echo "Nothing saved: account and password are both needed"; exit 1; }
case "$PASS$USER_$HOST$PORT" in *"'"*) echo "Single quotes are not supported"; exit 1 ;; esac
echo "Checking the login..."
SMTP_HOST=$HOST SMTP_PORT=$PORT SMTP_USER=$USER_ SMTP_PASSWORD=$PASS python3 - <<'PY'
import os, smtplib, ssl, sys
h, p = os.environ["SMTP_HOST"], int(os.environ["SMTP_PORT"])
ctx = ssl.create_default_context()
try:
    s = smtplib.SMTP_SSL(h, p, timeout=20, context=ctx) if p == 465 else smtplib.SMTP(h, p, timeout=20)
    if p != 465:
        s.starttls(context=ctx)
    s.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
    s.quit()
except Exception as e:
    sys.exit(f"Login failed, nothing saved: {type(e).__name__}")
PY
TMP=$(mktemp .env.XXXXXX)
grep -vE '^SMTP_(HOST|PORT|USER|PASSWORD|FROM)=' .env > "$TMP" || true
printf "SMTP_HOST='%s'\nSMTP_PORT='%s'\nSMTP_USER='%s'\nSMTP_PASSWORD='%s'\n" "$HOST" "$PORT" "$USER_" "$PASS" >> "$TMP"
chmod 600 "$TMP"; mv "$TMP" .env
echo "Saved. Now apply it:  docker compose up -d --build api"
