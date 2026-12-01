#!/usr/bin/env python3
"""Bot: wysyła do telefonu polecenie get_location i czeka na odpowiedź w logu serwera.

Przebieg:
  1. push FCM (HTTP v1, data message, priorytet high) z nowym request_id,
  2. do 20 s czeka w logu serwera na "ack" z tym request_id; bez ack ponawia push (maks. 2 razy),
  3. po ack czeka do 60 s na "location".

Log serwera to plik JSONL (jedna wiadomość JSON na linię), który dopisuje serwer bota
(przykładowy serwer: odbiornik.py). Token FCM: --token albo plik fcm_token.json zapisywany przez
serwer przy wiadomości "register".

Wynik (kod wyjścia):
  0 pozycja odebrana            3 telefon odebrał push, ale nie wysłał pozycji
  1 błąd konfiguracji           4 token nieważny – otwórz aplikację
  2 push nie dotarł do telefonu 5 telefon zgłosił błąd (status "error")   6 inny błąd FCM

    pip install google-auth requests
    python3 wyslij_push.py --sa /workspace/bazy/lokalizacja/firebase-sa.json --secret '<KLUCZ>'

Skrypt nigdy nie wypisuje klucza (secret), tokenu OAuth ani zawartości pliku konta usługi.
"""
from __future__ import annotations

import argparse
import json
import os
import stat
import sys
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass
from typing import Callable, Optional

DEFAULT_DIR = "/workspace/bazy/lokalizacja"
DEFAULT_LOG = f"{DEFAULT_DIR}/pozycje.jsonl"
DEFAULT_TOKEN_FILE = f"{DEFAULT_DIR}/fcm_token.json"
FCM_SCOPE = "https://www.googleapis.com/auth/firebase.messaging"

EXIT_OK, EXIT_CONFIG, EXIT_NO_ACK, EXIT_NO_LOCATION, EXIT_TOKEN_INVALID, EXIT_PHONE_ERROR, EXIT_FCM = range(7)

MSG_NO_ACK = "push nie dotarł do telefonu"
MSG_NO_LOCATION = "telefon odebrał push, ale nie wysłał pozycji"
MSG_TOKEN_INVALID = "token nieważny – otwórz aplikację"


class ScriptError(Exception):
    """Błąd dla człowieka: krótki komunikat i kod wyjścia, bez stack trace."""

    def __init__(self, message: str, code: int = EXIT_CONFIG):
        super().__init__(message)
        self.code = code


class TokenInvalidError(ScriptError):
    def __init__(self, detail: str):
        super().__init__(f"{MSG_TOKEN_INVALID} ({detail})", EXIT_TOKEN_INVALID)


# ------------------------------------------------------------------------------ konfiguracja

def load_service_account(path: Optional[str]) -> dict:
    """Wczytuje plik konta usługi; zwraca słownik. Błędy jako ScriptError, bez zawartości pliku."""
    if not path:
        raise ScriptError(
            "Brak pliku konta usługi Firebase: podaj --sa albo ustaw GOOGLE_APPLICATION_CREDENTIALS "
            "(README, sekcja „Konto serwisowe”)."
        )
    if not os.path.isfile(path):
        raise ScriptError(f"Nie ma pliku konta usługi: {path} (README, sekcja „Konto serwisowe”).")
    try:
        with open(path, encoding="utf-8") as f:
            info = json.load(f)
    except PermissionError:
        raise ScriptError(f"Brak uprawnień do odczytu pliku konta usługi: {path}") from None
    except (OSError, ValueError):
        raise ScriptError(f"Plik konta usługi nie jest poprawnym JSON-em: {path}") from None
    missing = [k for k in ("project_id", "client_email", "private_key") if not info.get(k)]
    if info.get("type") != "service_account" or missing:
        raise ScriptError(
            f"To nie jest klucz konta usługi Firebase (brakuje: {', '.join(missing) or 'type=service_account'}): {path}"
        )
    return info


def warn_if_too_open(path: str, out: Callable[[str], None]) -> None:
    """Klucz konta usługi powinien mieć uprawnienia 600 (tylko właściciel)."""
    try:
        mode = stat.S_IMODE(os.stat(path).st_mode)
    except OSError:
        return
    if mode & 0o077:
        out(f"Uwaga: plik konta usługi ma uprawnienia {oct(mode)[2:]}, zalecane 600: chmod 600 {path}")


def load_token(arg_token: Optional[str], token_file: str) -> str:
    """Token FCM z argumentu albo z pliku zapisanego przez serwer (wiadomość register)."""
    if arg_token:
        return arg_token.strip()
    if not os.path.isfile(token_file):
        raise ScriptError(
            f"Brak tokenu FCM: podaj --token albo otwórz aplikację, żeby wysłała register "
            f"(serwer zapisuje go w {token_file})."
        )
    try:
        with open(token_file, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        raise ScriptError(f"Plik tokenu nie jest poprawnym JSON-em: {token_file}") from None
    token = data.get("fcm_token") or data.get("token") if isinstance(data, dict) else None
    if not token:
        raise ScriptError(f"W pliku {token_file} nie ma pola fcm_token.")
    return str(token).strip()


def mask(value: str) -> str:
    """Do wypisywania identyfikatorów: tylko początek i koniec."""
    return value if len(value) <= 12 else f"{value[:6]}…{value[-4:]}"


# ------------------------------------------------------------------------------ FCM

HttpPost = Callable[[str, dict, dict, float], "tuple[int, str]"]


def urllib_post(url: str, headers: dict, body: dict, timeout: float) -> "tuple[int, str]":
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ScriptError(f"Brak połączenia z FCM: {getattr(e, 'reason', e)}", EXIT_FCM) from None


def google_token_provider(sa_path: str) -> Callable[[], str]:
    """Token OAuth z konta usługi (google-auth). Token żyje tylko w pamięci, nie jest wypisywany."""
    try:
        from google.auth.transport.requests import Request
        from google.oauth2 import service_account
    except ImportError:
        raise ScriptError("Brak biblioteki google-auth: pip install google-auth requests") from None
    try:
        creds = service_account.Credentials.from_service_account_file(sa_path, scopes=[FCM_SCOPE])
    except Exception:  # np. uszkodzony klucz prywatny; bez szczegółów, żeby nie wypisać fragmentu klucza
        raise ScriptError(f"Nie da się wczytać klucza z pliku konta usługi: {sa_path}") from None

    def provider() -> str:
        if not creds.valid:
            try:
                creds.refresh(Request())
            except Exception as e:  # błąd sieci albo odrzucony klucz; bez szczegółów klucza
                raise ScriptError(f"Nie udało się pobrać tokenu OAuth z Google: {type(e).__name__}", EXIT_FCM) from None
        return creds.token

    return provider


def classify_fcm_error(status: int, body_text: str) -> ScriptError:
    """Zamienia odpowiedź błędu FCM HTTP v1 na komunikat. UNREGISTERED / INVALID_ARGUMENT = zły token."""
    try:
        error = json.loads(body_text).get("error", {})
    except ValueError:
        error = {}
    codes = {d.get("errorCode") for d in error.get("details", []) if isinstance(d, dict)}
    codes.add(error.get("status"))
    if "UNREGISTERED" in codes:
        return TokenInvalidError("UNREGISTERED")
    if "INVALID_ARGUMENT" in codes:
        return TokenInvalidError("INVALID_ARGUMENT")
    if status in (401, 403):
        return ScriptError(f"FCM odrzucił konto usługi (HTTP {status}) — sprawdź klucz i projekt", EXIT_FCM)
    return ScriptError(f"Błąd FCM: HTTP {status} {error.get('status') or ''}".strip(), EXIT_FCM)


class FcmClient:
    def __init__(self, project_id: str, token_provider: Callable[[], str], http_post: HttpPost = urllib_post):
        self.url = f"https://fcm.googleapis.com/v1/projects/{project_id}/messages:send"
        self.token_provider = token_provider
        self.http_post = http_post

    def send(self, fcm_token: str, data: dict) -> None:
        message = {
            "message": {
                "token": fcm_token,
                # Tylko "data" (bez "notification"): onMessageReceived działa też w tle.
                "data": data,
                # high = budzi telefon z trybu Doze; ttl 60 s = stare polecenie nie ma sensu.
                "android": {"priority": "high", "ttl": "60s"},
            }
        }
        headers = {"Authorization": f"Bearer {self.token_provider()}", "Content-Type": "application/json"}
        status, body = self.http_post(self.url, headers, message, 15.0)
        if status != 200:
            raise classify_fcm_error(status, body)


# ------------------------------------------------------------------------------ log serwera

def as_message(msg: dict) -> dict:
    """Wiadomość z linii JSONL. Serwer czasem owija ją w klucz "payload"."""
    inner = msg.get("payload")
    if not isinstance(inner, dict):
        return msg
    merged = {k: v for k, v in msg.items() if k != "payload"}
    merged.update(inner)
    return merged


class LogWatcher:
    """Czyta nowe linie z pliku JSONL od chwili utworzenia (wcześniejsze wpisy są pomijane)."""

    def __init__(self, path: str):
        self.path = path
        self.offset = os.path.getsize(path) if os.path.exists(path) else 0
        self.partial = b""

    def poll(self) -> list:
        if not os.path.exists(self.path):
            return []
        size = os.path.getsize(self.path)
        if size < self.offset:  # plik wyczyszczony albo zrotowany
            self.offset, self.partial = 0, b""
        with open(self.path, "rb") as f:
            f.seek(self.offset)
            chunk = f.read()
        self.offset += len(chunk)
        data = self.partial + chunk
        lines = data.split(b"\n")
        self.partial = lines.pop()  # niedokończona ostatnia linia
        messages = []
        for line in lines:
            try:
                msg = json.loads(line)
            except ValueError:
                continue
            if isinstance(msg, dict):
                messages.append(as_message(msg))
        return messages


# ------------------------------------------------------------------------------ przebieg

@dataclass
class Config:
    token: str
    secret: str
    log: str = DEFAULT_LOG
    request_id: Optional[str] = None
    ack_timeout: float = 120.0
    location_timeout: float = 180.0
    max_retries: int = 2
    poll_interval: float = 0.5


def run(
    cfg: Config,
    fcm: FcmClient,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
    out: Callable[[str], None] = print,
) -> int:
    request_id = cfg.request_id or uuid.uuid4().hex[:12]
    watcher = LogWatcher(cfg.log)  # przed wysłaniem: liczą się tylko nowe wpisy
    data = {"cmd": "get_location", "secret": cfg.secret, "request_id": request_id}
    ack = location = None

    def collect() -> None:
        nonlocal ack, location
        for msg in watcher.poll():
            if msg.get("request_id") != request_id:
                continue
            if msg.get("type") == "ack" and ack is None:
                ack = msg
            elif msg.get("type") == "location" and location is None:
                location = msg

    def wait(seconds: float, done: Callable[[], bool]) -> None:
        deadline = clock() + seconds
        while True:
            collect()
            if done() or clock() >= deadline:
                return
            sleep(cfg.poll_interval)

    pushes = cfg.max_retries + 1
    for attempt in range(1, pushes + 1):
        out(f"Push {attempt}/{pushes}: request_id={request_id}, token {mask(cfg.token)}")
        try:
            fcm.send(cfg.token, data)
        except ScriptError as e:
            out(str(e))
            return e.code
        # location bez ack też dowodzi, że push dotarł (np. ack utknął w kolejce telefonu)
        wait(cfg.ack_timeout, lambda: ack is not None or location is not None)
        if ack is not None or location is not None:
            break
        if attempt < pushes:
            out(f"Brak ack w {cfg.ack_timeout:.0f} s — ponawiam push")
    else:
        out(MSG_NO_ACK)
        return EXIT_NO_ACK

    if ack is not None:
        out(f"ack: telefon odebrał push ({ack.get('received_at', '?')})")
    if location is None:
        wait(cfg.location_timeout, lambda: location is not None)
    if location is None:
        out(MSG_NO_LOCATION)
        return EXIT_NO_LOCATION

    if location.get("status") != "ok":
        out(f"telefon zgłosił błąd: {location.get('error') or 'bez opisu'}")
        return EXIT_PHONE_ERROR
    lat, lon = location.get("lat"), location.get("lon")
    stale = " (ostatnia znana pozycja, do 5 min)" if location.get("stale") else ""
    out(
        f"Pozycja: {lat}, {lon} ±{location.get('accuracy_m')} m, {location.get('timestamp')}{stale}, "
        f"bateria {location.get('battery')}%"
    )
    out(f"Mapa: https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=17/{lat}/{lon}")
    return EXIT_OK


def main(argv: Optional[list] = None) -> int:
    p = argparse.ArgumentParser(description="Polecenie get_location przez FCM z potwierdzeniem w logu serwera")
    p.add_argument("--sa", default=os.environ.get("GOOGLE_APPLICATION_CREDENTIALS"),
                   help="plik konta usługi Firebase (domyślnie zmienna GOOGLE_APPLICATION_CREDENTIALS)")
    p.add_argument("--token", help=f"token FCM; domyślnie z pliku {DEFAULT_TOKEN_FILE}")
    p.add_argument("--token-file", default=DEFAULT_TOKEN_FILE)
    p.add_argument("--secret", default=os.environ.get("GPSNZ_SECRET"),
                   help="klucz zapisany w aplikacji (domyślnie zmienna GPSNZ_SECRET)")
    p.add_argument("--log", default=DEFAULT_LOG, help="log serwera, jedna wiadomość JSON na linię")
    p.add_argument("--request-id", help="domyślnie losowy")
    args = p.parse_args(argv)

    try:
        if not args.secret:
            raise ScriptError("Brak klucza: podaj --secret albo ustaw GPSNZ_SECRET.")
        sa = load_service_account(args.sa)
        warn_if_too_open(args.sa, print)
        token = load_token(args.token, args.token_file)
        fcm = FcmClient(sa["project_id"], google_token_provider(args.sa))
        return run(Config(token=token, secret=args.secret, log=args.log, request_id=args.request_id), fcm)
    except ScriptError as e:
        print(f"Błąd: {e}", file=sys.stderr)
        return e.code
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
