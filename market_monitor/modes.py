"""Tryby pracy: paper (domyślny) i live — z twardymi warunkami i ręcznym potwierdzeniem każdego zlecenia.

Live dla pary (strategia, rynek) jest możliwy TYLKO gdy:
1. strategia jest dopuszczona przez bramkę badania (research.approved);
2. ma ≥ 30 dni handlu papierowego;
3. wynik papierowy nie odbiega znacząco od sprawdzianu: |średnie R papier − expectancy OOS| ≤ 0,30 R
   (przy co najmniej 10 zamkniętych transakcjach papierowych);
4. wyłącznik obsunięcia nie jest aktywny.
Nawet wtedy każde zlecenie ma status „do potwierdzenia”; bez polecenia `potwierdz <id>` nic nie powstaje
dla brokera. System nie łączy się z żadnym brokerem — po potwierdzeniu zapisuje bilet zlecenia do ręcznego
wprowadzenia. Klucze (alerty, ewentualny broker) tylko w pliku .env, nigdy w repozytorium ani w logach.
"""
from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from . import config, db, research, risk

log = logging.getLogger(__name__)

MODE_KEY = "mode:{strategy}:{market}"
ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
TICKETS_DIR = Path(__file__).resolve().parent / "store" / "tickets"
SECRET_NAMES = ("TOKEN", "KEY", "SECRET", "PASSWORD", "PASS")


# ------------------------------------------------------------------ .env i maskowanie sekretów

def load_env(path: Path | None = None) -> dict[str, str]:
    """Czyta KLUCZ=wartość z .env (bez nadpisywania już ustawionych zmiennych środowiska)."""
    p = path or ENV_FILE
    out: dict[str, str] = {}
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    for k, v in out.items():
        os.environ.setdefault(k, v)
    return {k: os.environ.get(k, v) for k, v in out.items()}


def secret_values() -> list[str]:
    return [v for k, v in os.environ.items() if any(s in k.upper() for s in SECRET_NAMES) and len(v) >= 6]


class SecretFilter(logging.Filter):
    """Zamienia wartości sekretów na *** w każdym wpisie logu."""

    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        for v in secret_values():
            msg = msg.replace(v, "***")
        msg = re.sub(r"bot\d+:[A-Za-z0-9_-]{20,}", "bot***", msg)
        record.msg, record.args = msg, ()
        return True


def install_secret_filter() -> None:
    root = logging.getLogger()
    if not any(isinstance(f, SecretFilter) for f in root.filters):
        root.addFilter(SecretFilter())
    for h in root.handlers:
        if not any(isinstance(f, SecretFilter) for f in h.filters):
            h.addFilter(SecretFilter())


# ------------------------------------------------------------------ tryb

def get_mode(conn, strategy: str, market: str) -> str:
    return db.get_setting(conn, MODE_KEY.format(strategy=strategy, market=market), config.MODE_DEFAULT)


@dataclass
class Eligibility:
    ok: bool
    reasons: list[str]


def live_eligibility(conn, strategy: str, market: str) -> Eligibility:
    from . import paper

    paper.ensure_schema(conn)
    reasons = []
    appr = research.approved(conn).get(strategy, {}).get(market)
    if appr is None:
        reasons.append("strategia nie jest dopuszczona przez bramkę badania")
    days = conn.execute("SELECT COUNT(DISTINCT day) FROM book_equity WHERE strategy=? AND market=?",
                        (strategy, market)).fetchone()[0]
    if days < config.LIVE_MIN_PAPER_DAYS:
        reasons.append(f"{days} dni handlu papierowego (wymagane ≥ {config.LIVE_MIN_PAPER_DAYS})")
    rs = [r[0] for r in conn.execute("SELECT r FROM book_trades WHERE strategy=? AND market=? AND exit_day IS NOT NULL"
                                     " AND mode='paper' AND r IS NOT NULL", (strategy, market))]
    if len(rs) < 10:
        reasons.append(f"{len(rs)} zamkniętych transakcji papierowych — za mało do porównania z backtestem (min. 10)")
    elif appr is not None and appr.get("oos_expectancy_r") is not None:
        dev = abs(sum(rs) / len(rs) - appr["oos_expectancy_r"])
        if dev > config.LIVE_MAX_DEVIATION_R:
            reasons.append(f"wynik papierowy odbiega od sprawdzianu o {dev:.2f} R (limit {config.LIVE_MAX_DEVIATION_R} R)")
    ks = risk.kill_switch(paper.equity_series(conn, strategy, market))
    if not ks.ok:
        reasons.append(ks.reason)
    return Eligibility(not reasons, reasons or ["wszystkie warunki spełnione"])


def set_mode(conn, strategy: str, market: str, mode: str, now: datetime | None = None,
             straz: dict | None = None) -> Eligibility:
    """Powrót do paper zawsze wolno. Live: warunki z `live_eligibility` ORAZ człowiek przy terminalu
    (blokada_live.operator — odmowa dla automatów, bez TTY albo bez dokładnej frazy; wtedy BlokadaLive)."""
    if mode not in ("paper", "live"):
        raise ValueError("tryb musi być 'paper' albo 'live'")
    if mode == "live":
        el = live_eligibility(conn, strategy, market)
        if not el.ok:
            return el
        from . import blokada_live
        blokada_live.operator(f"LIVE {strategy} {market}", **(straz or {}))
    db.set_setting(conn, MODE_KEY.format(strategy=strategy, market=market), mode)
    _log(conn, now, strategy, market, mode, "zmiana trybu na żądanie")
    return Eligibility(True, [f"tryb {mode}"])


def enforce_kill_switch(conn, strategy: str, market: str, now: datetime | None = None) -> str | None:
    """Po przekroczeniu maks. obsunięcia: tryb live → paper automatycznie. Zwraca komunikat albo None."""
    from . import paper

    ks = risk.kill_switch(paper.equity_series(conn, strategy, market))
    if not ks.ok and get_mode(conn, strategy, market) == "live":
        db.set_setting(conn, MODE_KEY.format(strategy=strategy, market=market), "paper")
        _log(conn, now, strategy, market, "paper", ks.reason)
        return f"[{strategy} {market}] tryb live wyłączony: {ks.reason}"
    return None


def _log(conn, now, strategy, market, mode, reason) -> None:
    from . import learn

    learn.log(conn, now or datetime.now(timezone.utc), strategy, "mode", "", mode, f"{market}: {reason}", {})


# ------------------------------------------------------------------ potwierdzanie zleceń live

def confirm(conn, order_id: int, now: datetime | None = None, tickets_dir: Path | None = None,
            straz: dict | None = None) -> Path:
    """Ręczne potwierdzenie zlecenia live. Tylko po nim powstaje bilet dla brokera (do ręcznego wprowadzenia).
    Wymaga człowieka przy terminalu (blokada_live.operator) — automat dostaje BlokadaLive."""
    from . import paper

    paper.ensure_schema(conn)
    o = conn.execute("SELECT * FROM book_orders WHERE id=?", (order_id,)).fetchone()
    if o is None:
        raise ValueError(f"brak zlecenia #{order_id}")
    if o["status"] != "do potwierdzenia":
        raise ValueError(f"zlecenie #{order_id} ma status „{o['status']}” — nie czeka na potwierdzenie")
    if o["mode"] != "live" or get_mode(conn, o["strategy"], o["market"]) != "live":
        raise ValueError("zlecenie nie jest w trybie live")
    from . import blokada_live
    blokada_live.operator(f"POTWIERDZ {order_id}", **(straz or {}))
    now = now or datetime.now(timezone.utc)
    conn.execute("UPDATE book_orders SET status='potwierdzone', confirmed_at=? WHERE id=?",
                 (now.strftime("%Y-%m-%dT%H:%M:%SZ"), order_id))
    conn.commit()
    d = tickets_dir or TICKETS_DIR
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"zlecenie-{order_id}.txt"
    path.write_text(
        f"Zlecenie #{order_id} — POTWIERDZONE RĘCZNIE {now:%Y-%m-%d %H:%M} UTC\n"
        f"Strategia: {o['strategy']} ({o['market']})\nSpółka: {o['symbol']}\nSposób: {o['how']}\n"
        f"Cena odniesienia: {o['ref_price']:.2f}\nStop orientacyjny: {o['stop_est']:.2f}\n"
        f"Wielkość: wylicz z ryzyka {config.RISK_PCT_BY_MARKET.get(o['market'], config.RISK_PCT) * 100:.2f}% kapitału.\n",
        encoding="utf-8")
    return path


def reject(conn, order_id: int) -> None:
    conn.execute("UPDATE book_orders SET status='odrzucone', note='odrzucone ręcznie' WHERE id=? AND "
                 "status='do potwierdzenia'", (order_id,))
    conn.commit()
