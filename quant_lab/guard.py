"""Strażnik limitów ryzyka (rozdz. 35): AI ani automat nie może ich poluzować.

BASELINE jest zapisany w kodzie. risk_limits.json może limity tylko zaostrzać. Poluzowanie wymaga
pliku akceptacji człowieka `risk_limits.approval.json` z dokładnym skrótem nowej wersji — testy i
uruchomienie odmawiają w przeciwnym razie. Automaty (CI) nie mogą utworzyć akceptacji (sprawdzane).
"""
from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path

from .config import PKG

LIMITS_FILE = PKG / "risk_limits.json"
APPROVAL_FILE = PKG / "risk_limits.approval.json"

# Kierunek "ostrzejszy": "max" = mniejsza wartość jest ostrzejsza, "min" = większa jest ostrzejsza.
BASELINE = {
    "max_position_weight": (0.35, "max"),
    "max_gross_exposure": (1.0, "max"),
    "max_sector_weight": (0.6, "max"),
    "stop_loss_max_pct": (0.15, "max"),
    "strategy_max_drawdown_halt": (0.35, "max"),
    "crash_block_buys_at": (61, "max"),
    "manipulation_reject_at": (70, "max"),
    "min_cash_weight_when_critical": (0.5, "min"),
    "kelly_fraction_cap": (0.25, "max"),
    "max_participation": (0.1, "max"),
    # etap 3 — ochrona kapitału
    "daily_loss_limit": (0.05, "max"),
    "weekly_loss_limit": (0.10, "max"),
    "flash_crash_drop": (0.10, "max"),
    "flash_crash_cooldown_bars": (24, "min"),
    "close_cooldown_bars": (6, "min"),
    "data_failure_frac": (0.5, "max"),
    "max_corr_cluster_weight": (0.6, "max"),
    "corr_cluster_threshold": (0.7, "max"),
    "defensive_target_scale": (0.5, "max"),
}


class GuardViolation(RuntimeError):
    pass


def _digest(data: dict) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def loosened(limits: dict) -> list[str]:
    out = []
    for key, (base, direction) in BASELINE.items():
        if key not in limits:
            out.append(f"{key}: brak limitu")
            continue
        try:
            v = float(limits[key])
        except (TypeError, ValueError):
            out.append(f"{key}: wartość nieliczbowa {limits[key]!r}")
            continue
        if not math.isfinite(v):                          # V2-I6: NaN/inf — porównania z NaN są zawsze fałszywe
            out.append(f"{key}: wartość nieskończona lub NaN ({v})")
            continue
        if (direction == "max" and v > base) or (direction == "min" and v < base):
            out.append(f"{key}: {v} luźniej niż {base}")
    return out


def load_limits(path: Path = LIMITS_FILE, approval: Path = APPROVAL_FILE) -> dict:
    limits = json.loads(Path(path).read_text(encoding="utf-8"))
    bad = loosened(limits)
    nonfinite = [b for b in bad if "NaN" in b or "nieliczbowa" in b]
    if nonfinite:                                         # V2-I6: żadna akceptacja nie czyni NaN limitem
        raise GuardViolation("Niepoprawne limity ryzyka: " + "; ".join(nonfinite))
    if bad:
        ok = False
        if Path(approval).exists():
            a = json.loads(Path(approval).read_text(encoding="utf-8"))
            ok = a.get("sha256") == _digest(limits) and bool(a.get("approved_by_human"))
        if not ok:
            raise GuardViolation("Poluzowanie limitów ryzyka bez akceptacji człowieka: " + "; ".join(bad))
    return limits


def is_automation() -> bool:
    return any(os.environ.get(k) for k in ("CI", "GITHUB_ACTIONS", "CLAUDECODE", "CLAUDE_CODE_REMOTE"))


def write_approval(limits: dict, who: str, path: Path = APPROVAL_FILE) -> None:
    if is_automation():
        raise GuardViolation("Akceptację poluzowania limitów może zapisać tylko człowiek w terminalu.")
    Path(path).write_text(json.dumps({"sha256": _digest(limits), "approved_by_human": who}, indent=1),
                          encoding="utf-8")
