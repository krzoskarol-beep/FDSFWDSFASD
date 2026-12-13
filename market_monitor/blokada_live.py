"""Twarda blokada działań na żywo: włączenie trybu live, potwierdzenie zlecenia i wznowienie po wyłączniku.

Zasada Karola: „Bez mojego potwierdzenia nic nie idzie do brokera … TRYB LIVE: nigdy nie włączaj sam … Nie uruchamiaj
resume”. Ten moduł egzekwuje ją w kodzie, a nie tylko w dokumentacji:

1. odmowa, gdy proces uruchomił automat — zmienne środowiska CI, GITHUB_ACTIONS (GitHub Actions), CLAUDECODE,
   CLAUDE_CODE_REMOTE (sesje Claude Code, także rutyny);
2. odmowa bez interaktywnego terminala (stdin nie jest TTY — np. cron, potok, skrypt);
3. człowiek musi wpisać dokładną frazę „TAK <akcja>” — literówka niczego nie zmienia.

Blokada działa na poziomie funkcji (`modes.set_mode`, `modes.confirm`, `killswitch.resume`), więc obejście CLI nic nie
daje. System i tak nie łączy się z żadnym brokerem: potwierdzenie zapisuje tylko bilet do ręcznego wprowadzenia.
"""
from __future__ import annotations

import os
import sys
from typing import Callable, Mapping

ZMIENNE_AUTOMATU = ("CI", "GITHUB_ACTIONS", "CLAUDECODE", "CLAUDE_CODE_REMOTE")


class BlokadaLive(PermissionError):
    """Działanie na żywo zablokowane — nic nie zostało zmienione."""


def operator(akcja: str, env: Mapping[str, str] | None = None, stdin=None,
             ask: Callable[[str], str] | None = None) -> None:
    """Przepuszcza tylko człowieka przy terminalu, który wpisał „TAK <akcja>”. W każdym innym wypadku BlokadaLive."""
    env = os.environ if env is None else env
    auto = [k for k in ZMIENNE_AUTOMATU if str(env.get(k, "")).strip() not in ("", "0", "false", "False")]
    if auto:
        raise BlokadaLive(f"{akcja}: odmowa — proces uruchomiony przez automat ({', '.join(auto)}). "
                          "To działanie wykonuje wyłącznie człowiek przy terminalu.")
    s = sys.stdin if stdin is None else stdin
    if not (hasattr(s, "isatty") and s.isatty()):
        raise BlokadaLive(f"{akcja}: odmowa — brak interaktywnego terminala (cron, potok albo skrypt).")
    fraza = f"TAK {akcja}"
    try:
        wpis = (ask or input)(f"To działanie dotyczy prawdziwych pieniędzy. Aby potwierdzić, wpisz dokładnie: {fraza}\n> ")
    except EOFError:
        wpis = ""
    if (wpis or "").strip() != fraza:
        raise BlokadaLive(f"{akcja}: fraza niezgodna — nic nie zmieniono.")
