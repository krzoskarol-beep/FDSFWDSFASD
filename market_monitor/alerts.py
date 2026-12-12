"""Alerty: Telegram i/lub e-mail. Konfiguracja wyłącznie z .env (nigdy w repozytorium, nigdy w logach).

Zmienne w .env:
  TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
  SMTP_HOST, SMTP_PORT (domyślnie 587), SMTP_USER, SMTP_PASSWORD, ALERT_EMAIL_TO, ALERT_EMAIL_FROM (opcjonalnie)
Rodzaje: sygnał, wejście, stop, cel, wyjście, limit, błąd danych, raport.
Każdy alert trafia też do tabeli `alerts` (bez sekretów) — także gdy żaden kanał nie jest skonfigurowany
albo wysyłka się nie udała (wtedy z opisem błędu).
"""
from __future__ import annotations

import json
import logging
import os
import smtplib
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from email.message import EmailMessage
from typing import Callable

log = logging.getLogger(__name__)

KINDS = ("sygnał", "wejście", "stop", "cel", "wyjście", "limit", "błąd danych", "raport")
SCHEMA = """
CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, kind TEXT NOT NULL, text TEXT NOT NULL,
    channels TEXT NOT NULL, status TEXT NOT NULL
);
"""


@dataclass
class Channels:
    telegram: bool
    email: bool


def configured(env: dict | None = None) -> Channels:
    e = env if env is not None else os.environ
    return Channels(bool(e.get("TELEGRAM_BOT_TOKEN") and e.get("TELEGRAM_CHAT_ID")),
                    bool(e.get("SMTP_HOST") and e.get("ALERT_EMAIL_TO")))


def _scrub(text: str, env) -> str:
    for k in ("TELEGRAM_BOT_TOKEN", "SMTP_PASSWORD"):
        v = env.get(k)
        if v:
            text = text.replace(v, "***")
    return text


def send_telegram(text: str, env, post: Callable[[str, bytes], int] | None = None) -> None:
    url = f"https://api.telegram.org/bot{env['TELEGRAM_BOT_TOKEN']}/sendMessage"
    data = urllib.parse.urlencode({"chat_id": env["TELEGRAM_CHAT_ID"], "text": text[:4000]}).encode()
    if post is None:
        def post(u: str, body: bytes) -> int:
            with urllib.request.urlopen(urllib.request.Request(u, data=body), timeout=15) as resp:
                return resp.status
    status = post(url, data)
    if status != 200:
        raise RuntimeError(f"Telegram odpowiedział kodem {status}")


def send_email(subject: str, text: str, env, smtp_factory=smtplib.SMTP) -> None:
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = env.get("ALERT_EMAIL_FROM") or env.get("SMTP_USER") or env["ALERT_EMAIL_TO"]
    msg["To"] = env["ALERT_EMAIL_TO"]
    msg.set_content(text)
    with smtp_factory(env["SMTP_HOST"], int(env.get("SMTP_PORT", "587")), timeout=20) as s:
        s.starttls()
        if env.get("SMTP_USER"):
            s.login(env["SMTP_USER"], env.get("SMTP_PASSWORD", ""))
        s.send_message(msg)


def send(conn, kind: str, text: str, env: dict | None = None, now: datetime | None = None,
         telegram_post=None, smtp_factory=smtplib.SMTP) -> str:
    """Wysyła alert wszystkimi skonfigurowanymi kanałami i zapisuje go w bazie. Zwraca status."""
    if kind not in KINDS:
        raise ValueError(f"nieznany rodzaj alertu: {kind}")
    e = env if env is not None else os.environ
    ch = configured(e)
    used, errors = [], []
    body = f"[{kind}] {text}"
    if ch.telegram:
        try:
            send_telegram(body, e, telegram_post)
            used.append("telegram")
        except Exception as exc:                       # sieć: alert zostaje w bazie z błędem
            errors.append(f"telegram: {_scrub(str(exc), e)}")
    if ch.email:
        try:
            send_email(f"market_monitor: {kind}", body, e, smtp_factory)
            used.append("e-mail")
        except Exception as exc:
            errors.append(f"e-mail: {_scrub(str(exc), e)}")
    status = "wysłany" if used and not errors else ("błąd: " + "; ".join(errors) if errors else
                                                     "brak skonfigurowanego kanału (tylko zapis w bazie)")
    conn.executescript(SCHEMA)
    conn.execute("INSERT INTO alerts (ts, kind, text, channels, status) VALUES (?,?,?,?,?)",
                 ((now or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ"), kind, text,
                  json.dumps(used), status))
    conn.commit()
    if errors:
        log.warning("alert %s: %s", kind, status)
    return status
