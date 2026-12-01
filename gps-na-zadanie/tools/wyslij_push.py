#!/usr/bin/env python3
"""Wysyła do telefonu polecenie get_location przez FCM HTTP v1 (data message, priorytet high).

Wymaga klucza konta usługi z konsoli Firebase (Ustawienia projektu → Konta usługi →
„Wygeneruj nowy klucz prywatny”). Plik trzymaj tylko na serwerze bota, nigdy w repozytorium.

    pip install google-auth requests
    python3 wyslij_push.py --sa konto-uslugi.json --token <TOKEN_Z_APLIKACJI> --secret <KLUCZ>
"""
import argparse
import json
import uuid

import google.auth.transport.requests
import requests
from google.oauth2 import service_account

SCOPES = ["https://www.googleapis.com/auth/firebase.messaging"]


def main() -> None:
    p = argparse.ArgumentParser(description="Polecenie get_location przez FCM")
    p.add_argument("--sa", required=True, help="plik JSON konta usługi Firebase")
    p.add_argument("--token", required=True, help="token FCM (przycisk „Kopiuj” w aplikacji)")
    p.add_argument("--secret", required=True, help="ten sam klucz, który zapisano w aplikacji")
    p.add_argument("--request-id", default=None, help="domyślnie losowy")
    args = p.parse_args()

    with open(args.sa, encoding="utf-8") as f:
        project_id = json.load(f)["project_id"]
    creds = service_account.Credentials.from_service_account_file(args.sa, scopes=SCOPES)
    creds.refresh(google.auth.transport.requests.Request())

    request_id = args.request_id or uuid.uuid4().hex[:12]
    message = {
        "message": {
            "token": args.token,
            # Tylko "data" (bez "notification"): wtedy onMessageReceived działa też w tle.
            "data": {"cmd": "get_location", "secret": args.secret, "request_id": request_id},
            # high = budzi telefon z trybu Doze; ttl 60 s = stare polecenie nie ma sensu.
            "android": {"priority": "high", "ttl": "60s"},
        }
    }
    r = requests.post(
        f"https://fcm.googleapis.com/v1/projects/{project_id}/messages:send",
        headers={"Authorization": f"Bearer {creds.token}"},
        json=message,
        timeout=15,
    )
    print(f"request_id={request_id} HTTP {r.status_code}: {r.text}")


if __name__ == "__main__":
    main()
