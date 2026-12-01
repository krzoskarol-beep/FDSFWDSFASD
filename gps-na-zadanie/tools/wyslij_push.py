#!/usr/bin/env python3
"""Wysyła push get_location (FCM HTTP v1, priorytet high) i czeka na odpowiedź telefonu.

Log serwera to plik JSONL (jedna wiadomość na linię). Token FCM bierze z --token
albo z pliku. Klucz konta usługi: --sa albo GOOGLE_APPLICATION_CREDENTIALS.

Skrypt nie wypisuje klucza prywatnego, tokenu OAuth ani sekretu z aplikacji.

    pip install google-auth requests
    python3 wyslij_push.py --sa /workspace/bazy/lokalizacja/firebase-sa.json --secret <KLUCZ>
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import uuid
from pathlib import Path

SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
DEFAULT_LOG = "/workspace/bazy/lokalizacja/pozycje.jsonl"
DEFAULT_TOKEN_FILE = "/workspace/bazy/lokalizacja/fcm_token.json"

MSG_PUSH_MISSED = "push nie dotarł do telefonu"
MSG_NO_LOCATION = "telefon odebrał push, ale nie wysłał pozycji"
MSG_BAD_TOKEN = "token nieważny – otwórz aplikację"

ACK_TIMEOUT_S = 20
LOCATION_TIMEOUT_S = 60
MAX_PUSH_RETRIES = 2


class UserError(Exception):
    """Komunikat dla operatora. Nie zawiera klucza prywatnego ani tokenu OAuth."""


def resolve_sa_path(explicit: str | None) -> Path:
    raw = (explicit or os.environ.get("GOOGLE_APPLICATION_CREDENTIALS") or "").strip()
    if not raw:
        raise UserError(
            "Brak konta usługi. Podaj --sa albo ustaw GOOGLE_APPLICATION_CREDENTIALS "
            "(np. /workspace/bazy/lokalizacja/firebase-sa.json)."
        )
    path = Path(raw)
    if not path.is_file():
        raise UserError(f"Brak pliku konta usługi: {path}")
    return path


def read_project_id(path: Path) -> str:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        raise UserError(f"Nie można odczytać pliku konta usługi ({path.name}).")
    project_id = data.get("project_id") if isinstance(data, dict) else None
    if not isinstance(project_id, str) or not project_id.strip():
        raise UserError("Plik konta usługi nie zawiera project_id.")
    return project_id.strip()


def permissions_warning(path: Path) -> str | None:
    try:
        mode = path.stat().st_mode
    except OSError:
        return None
    if mode & 0o077:
        return f"Uwaga: {path.name} jest czytelny dla grupy lub innych. Ustaw uprawnienia 600."
    return None


def load_fcm_token(explicit: str | None, token_file: Path) -> str:
    if explicit and explicit.strip():
        return explicit.strip()
    if not token_file.is_file():
        raise UserError(f"Brak tokenu FCM. Podaj --token albo zapisz plik {token_file}")
    try:
        raw = token_file.read_text(encoding="utf-8").strip()
    except OSError:
        raise UserError(f"Nie można odczytać pliku tokenu ({token_file.name}).")
    if not raw:
        raise UserError("Plik tokenu FCM jest pusty.")
    if raw.startswith("{"):
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            raise UserError("Plik tokenu FCM nie jest poprawnym JSON.")
        token = data.get("fcm_token") or data.get("token") if isinstance(data, dict) else None
        if not isinstance(token, str) or not token.strip():
            raise UserError("Plik tokenu FCM nie zawiera pola fcm_token.")
        return token.strip()
    return raw.splitlines()[0].strip()


def build_message(token: str, secret: str, request_id: str) -> dict:
    return {
        "message": {
            "token": token,
            "data": {"cmd": "get_location", "secret": secret, "request_id": request_id},
            "android": {"priority": "high", "ttl": "60s"},
        }
    }


def fcm_error_codes(body: str) -> set[str]:
    codes: set[str] = set()
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        upper = body.upper()
        for name in ("UNREGISTERED", "INVALID_ARGUMENT"):
            if name in upper:
                codes.add(name)
        return codes
    err = data.get("error") if isinstance(data, dict) else None
    if not isinstance(err, dict):
        return codes
    status = err.get("status")
    if isinstance(status, str):
        codes.add(status.upper())
    details = err.get("details")
    if isinstance(details, list):
        for item in details:
            if isinstance(item, dict) and isinstance(item.get("errorCode"), str):
                codes.add(item["errorCode"].upper())
    return codes


def classify_fcm(status: int, body: str) -> str:
    """'ok', 'invalid_token' albo 'retry'."""
    if 200 <= status < 300:
        return "ok"
    codes = fcm_error_codes(body)
    if "UNREGISTERED" in codes or "INVALID_ARGUMENT" in codes:
        return "invalid_token"
    return "retry"


def read_events(log_path: Path) -> list[dict]:
    if not log_path.is_file():
        return []
    try:
        text = log_path.read_text(encoding="utf-8")
    except OSError:
        return []
    events = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(item, dict):
            events.append(item)
    return events


def find_event(log_path: Path, request_id: str, msg_type: str) -> dict | None:
    for event in read_events(log_path):
        if event.get("request_id") == request_id and event.get("type") == msg_type:
            return event
    return None


def wait_for(log_path: Path, request_id: str, msg_type: str, timeout_s: float, clock, sleep) -> dict | None:
    deadline = clock() + timeout_s
    while True:
        found = find_event(log_path, request_id, msg_type)
        if found is not None:
            return found
        now = clock()
        if now >= deadline:
            return None
        sleep(min(0.5, max(0.0, deadline - now)))


def execute(
    *,
    request_id: str,
    secret: str,
    token: str,
    log_path: Path,
    send,
    clock,
    sleep,
    ack_timeout: float = ACK_TIMEOUT_S,
    location_timeout: float = LOCATION_TIMEOUT_S,
    max_retries: int = MAX_PUSH_RETRIES,
) -> tuple[int, str]:
    """send(body) -> (status, response_text). Zwracany tekst nie zawiera sekretów."""
    accepted = False
    last_status = 0
    for _attempt in range(1 + max_retries):
        status, text = send(build_message(token, secret, request_id))
        last_status = status
        kind = classify_fcm(status, text)
        if kind == "invalid_token":
            return 3, MSG_BAD_TOKEN
        if kind != "ok":
            continue
        accepted = True
        if wait_for(log_path, request_id, "ack", ack_timeout, clock, sleep) is None:
            continue
        loc = wait_for(log_path, request_id, "location", location_timeout, clock, sleep)
        if loc is None:
            return 2, MSG_NO_LOCATION
        return 0, f"ok request_id={request_id} status={loc.get('status', '?')}"
    if not accepted:
        return 1, f"FCM odrzucił wysyłkę (HTTP {last_status})"
    return 1, MSG_PUSH_MISSED


def obtain_access_token(path: Path) -> str:
    try:
        import google.auth.transport.requests
        from google.oauth2 import service_account
    except ImportError:
        raise UserError("Brak biblioteki google-auth. Zainstaluj: pip install google-auth requests")
    try:
        creds = service_account.Credentials.from_service_account_file(str(path), scopes=[SCOPE])
        creds.refresh(google.auth.transport.requests.Request())
    except Exception:
        raise UserError("Nie udało się uzyskać tokenu OAuth z pliku konta usługi.") from None
    token = getattr(creds, "token", None)
    if not isinstance(token, str) or not token:
        raise UserError("Nie udało się uzyskać tokenu OAuth z pliku konta usługi.")
    return token


def post_fcm(project_id: str, access_token: str, body: dict) -> tuple[int, str]:
    try:
        import requests
    except ImportError:
        raise UserError("Brak biblioteki requests. Zainstaluj: pip install requests")
    try:
        response = requests.post(
            f"https://fcm.googleapis.com/v1/projects/{project_id}/messages:send",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            },
            json=body,
            timeout=15,
        )
    except Exception:
        raise UserError("Nie udało się połączyć z FCM.") from None
    return response.status_code, response.text or ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Push get_location i oczekiwanie na ack oraz location")
    parser.add_argument("--sa", default=None, help="plik JSON konta usługi (albo GOOGLE_APPLICATION_CREDENTIALS)")
    parser.add_argument("--token", default=None, help="token FCM; domyślnie zawartość --token-file")
    parser.add_argument("--token-file", default=DEFAULT_TOKEN_FILE)
    parser.add_argument("--secret", required=True, help="klucz zapisany w aplikacji")
    parser.add_argument("--log", default=DEFAULT_LOG, help="log serwera: jedna linia JSON na wiadomość")
    parser.add_argument("--request-id", default=None)
    args = parser.parse_args(argv)

    try:
        sa = resolve_sa_path(args.sa)
        project_id = read_project_id(sa)
        token = load_fcm_token(args.token, Path(args.token_file))
        warning = permissions_warning(sa)
        if warning:
            print(warning, file=sys.stderr)
        access = obtain_access_token(sa)
        request_id = args.request_id or uuid.uuid4().hex

        def send(body: dict) -> tuple[int, str]:
            return post_fcm(project_id, access, body)

        code, message = execute(
            request_id=request_id,
            secret=args.secret,
            token=token,
            log_path=Path(args.log),
            send=send,
            clock=time.monotonic,
            sleep=time.sleep,
        )
    except UserError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(message)
    return code


if __name__ == "__main__":
    sys.exit(main())
