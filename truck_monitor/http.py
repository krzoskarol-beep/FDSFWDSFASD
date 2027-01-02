"""Prosty, grzeczny klient HTTP: jedna sesja, jawny User-Agent, pauza między żądaniami."""

from __future__ import annotations

import random
import time

import requests

from truck_monitor import config


class Klient:
    def __init__(self, pauza: tuple[float, float] | None = None, timeout: float = 30):
        self.pauza = pauza if pauza is not None else config.pauza()
        self.timeout = timeout
        self.sesja = requests.Session()
        self.sesja.headers.update({
            "User-Agent": config.USER_AGENT,
            "Accept": "text/markdown, text/html;q=0.9, */*;q=0.5",
            "Accept-Language": "en-US,en;q=0.8",
        })
        self._pierwsze = True

    def tekst(self, url: str) -> str:
        if not self._pierwsze:
            time.sleep(random.uniform(*self.pauza))
        self._pierwsze = False
        odp = self.sesja.get(url, timeout=self.timeout)
        odp.raise_for_status()
        odp.encoding = odp.encoding or "utf-8"
        return odp.text
