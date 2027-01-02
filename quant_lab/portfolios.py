"""Etap 7: struktura kapitału symulacyjnego — 12 portfeli głównych i 100 strategii laboratorium,
każdy z własnym kontem 6000 USD (razem 672 000 USD).

Wycofane strategie zachowują konto i całą historię (nic nie jest kasowane), ale nie wliczają się do
kapitału bieżącego: ich miejsca zajmują nowe wersje z nowym kapitałem i bez historycznych wyników
poprzedników. Kapitał jest wyłącznie symulacyjny."""
from __future__ import annotations

from .config import load_research_config

EXPECTED = {"main": 12, "lab": 100}


def expected_capital(cfg: dict | None = None) -> dict:
    cfg = cfg or load_research_config()
    per = {"main": float(cfg["main_portfolio_capital"]), "lab": float(cfg["capital_per_strategy"])}
    return {"per": per, "total": sum(EXPECTED[k] * per[k] for k in EXPECTED)}


def summary(conn, cfg: dict | None = None) -> dict:
    """Kapitał i wynik aktywnych portfeli (osobno: wycofane) oraz kontrola struktury 12 + 100."""
    exp = expected_capital(cfg)
    rows = conn.execute("""SELECT s.strategy_id, s.kind, s.status, s.capital, a.initial, a.equity, a.cash, a.fees,
                                  a.halted
                           FROM strategies s LEFT JOIN accounts a USING(strategy_id)""").fetchall()
    active = [r for r in rows if r["status"] == "active"]
    retired = [r for r in rows if r["status"] != "active"]
    problems: list[str] = []
    counts = {k: sum(1 for r in active if r["kind"] == k) for k in EXPECTED}
    for k, n in EXPECTED.items():
        if counts[k] != n:
            problems.append(f"aktywne portfele {k}: {counts[k]} (wymagane {n})")
    for r in active:
        want = exp["per"].get(r["kind"])
        if want is not None and abs((r["capital"] or 0) - want) > 1e-9:
            problems.append(f"{r['strategy_id']}: kapitał {r['capital']:.0f} (wymagane {want:.0f})")
        if r["initial"] is not None and abs(r["initial"] - r["capital"]) > 1e-9:
            problems.append(f"{r['strategy_id']}: konto startowe {r['initial']:.0f} ≠ kapitał {r['capital']:.0f}")
    initial = sum(r["capital"] or 0.0 for r in active)
    with_acc = [r for r in active if r["equity"] is not None]
    equity = sum(r["equity"] for r in with_acc) + sum(r["capital"] or 0.0 for r in active if r["equity"] is None)
    by_kind = {}
    for k in EXPECTED:
        rr = [r for r in active if r["kind"] == k]
        ini = sum(r["capital"] or 0.0 for r in rr)
        eq = sum(r["equity"] if r["equity"] is not None else (r["capital"] or 0.0) for r in rr)
        by_kind[k] = {"count": len(rr), "initial": ini, "equity": eq, "net": eq - ini,
                      "fees": sum(r["fees"] or 0.0 for r in rr), "halted": sum(1 for r in rr if r["halted"])}
    if abs(initial - exp["total"]) > 1e-6:
        problems.append(f"kapitał aktywnych portfeli {initial:,.0f} (wymagane {exp['total']:,.0f})")
    return {"active": counts, "initial_total": initial, "equity_total": equity, "net_total": equity - initial,
            "by_kind": by_kind, "without_account": len(active) - len(with_acc),
            "retired": {"count": len(retired), "initial": sum(r["capital"] or 0.0 for r in retired),
                        "equity": sum(r["equity"] for r in retired if r["equity"] is not None)},
            "expected_total": exp["total"], "ok": not problems, "problems": problems}
