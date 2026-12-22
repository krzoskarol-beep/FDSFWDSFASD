"""Polecenia: python -m quant_lab <polecenie> [opcje]."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import (auditor, counterfactual, dashboard, db, evolution, health, l2, lab, market_data, memory, pipeline,
               readiness, report, service)
from .config import CRYPTO, Paths


def resume_trading(conn, confirm: bool) -> dict:
    """Zdjęcie wstrzymania handlu PAPER (V2-K1/V2-I3: wstrzymania, których system nie zdejmuje sam). Wyłącznie
    człowiek w terminalu, z potwierdzeniem; odmowa w CI i w sesji AI; wpis w incydentach."""
    from . import guard
    halted, why = db.trading_halt(conn)
    if not halted:
        return {"halted": False}
    if guard.is_automation() or not sys.stdin.isatty():
        raise SystemExit("odmowa: wznowienie handlu wymaga człowieka w terminalu (nie CI, nie sesja AI)")
    if not confirm:
        return {"halted": True, "reason": why, "hint": "po wyjaśnieniu przyczyny: resume --confirm"}
    db.set_control(conn, "halt", "0")
    db.set_control(conn, "halt_reason", "")
    db.incident(conn, "manual_resume", "info", {"previous_reason": why}, resolution="wznowienie przez człowieka")
    return {"halted": False, "previous_reason": why}


def _out(x) -> None:
    print(json.dumps(x, indent=1, ensure_ascii=False, default=str))


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="quant_lab", description="AI Quant Lab — laboratorium papierowe")
    ap.add_argument("--home", help="katalog roboczy (domyślnie QUANT_LAB_HOME lub quant_lab/store)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init", help="baza, 100 wariantów i 12 głównych portfeli")
    d = sub.add_parser("data", help="synchronizacja danych rynkowych (jeden strumień dla wszystkich strategii)")
    d.add_argument("--days", type=int, default=730)
    d.add_argument("--no-intraday", action="store_true")
    d.add_argument("--no-macro", action="store_true")
    w = sub.add_parser("ws", help="odbiór danych WebSocket")
    w.add_argument("--provider", default="coinbase", choices=["coinbase", "binance", "kraken"])
    w.add_argument("--seconds", type=float, default=30)
    h = sub.add_parser("hourly", help="pełny cykl godzinowy (dane, detektory, forward, audyt, raport)")
    h.add_argument("--no-sync", action="store_true")
    h.add_argument("--ws", type=float, default=0, help="sekundy odbioru WebSocket")
    h.add_argument("--extras", action="store_true", help="księga zleceń i instrumenty pochodne")
    h.add_argument("--news", action="store_true", help="pobierz oficjalne kanały RSS")
    h.add_argument("--report", action="store_true", help="wymuś raport")
    h.add_argument("--no-evolve", action="store_true")
    b = sub.add_parser("backtest", help="backtest aktywnych wariantów")
    b.add_argument("--kind", default="lab", choices=["lab", "main", "all"])
    sub.add_parser("forward", help="krok forward (nowe świece)")
    e = sub.add_parser("evolve", help="ranking i ewolucja tygodniowa")
    e.add_argument("--week")
    sub.add_parser("audit", help="audyt księgowy i danych")
    sub.add_parser("health", help="zasoby i dostawcy")
    bk = sub.add_parser("backup", help="kopia zapasowa + weryfikacja")
    rs = sub.add_parser("restore", help="odtworzenie bazy z kopii (usługa musi być zatrzymana; po nim handel wstrzymany)")
    rs.add_argument("file")
    rsm = sub.add_parser("resume", help="zdjęcie wstrzymania handlu PAPER — wyłącznie człowiek w terminalu")
    rsm.add_argument("--confirm", action="store_true", help="potwierdzenie, że przyczyna wstrzymania jest wyjaśniona")
    cf = sub.add_parser("counterfactual", help="scenariusze alternatywne i koszt błędów")
    cf.add_argument("--horizon", default="24h")
    rp = sub.add_parser("report", help="raport dzienny")
    rp.add_argument("--day")
    rp.add_argument("--preview", action="store_true", help="podgląd bez zapisu w tabeli raportów")
    sub.add_parser("dashboard", help="zapisz dashboard HTML")
    sv = sub.add_parser("serve", help="serwuj dashboard lokalnie")
    sv.add_argument("--port", type=int, default=8766)
    sv.add_argument("--bind", default="127.0.0.1", help="adres nasłuchu (w kontenerze 0.0.0.0)")
    ex = sub.add_parser("explain", help="zapis informacji w chwili decyzji")
    ex.add_argument("ref", help="Decision ID albo ID wykonania")
    si = sub.add_parser("similar", help="podobne sytuacje historyczne")
    si.add_argument("symbol")
    si.add_argument("--horizon", type=int, default=24)
    rd = sub.add_parser("readiness", help="poziomy gotowości strategii")
    rd.add_argument("--limit", type=int, default=20)
    sub.add_parser("status", help="stan laboratorium")
    ev = sub.add_parser("evidence", help="dowody działania: zapytania SQL na bazie i ich wyniki")
    ev.add_argument("--out", default=None)
    lb = sub.add_parser("l2", help="księgi L2 i parametry instrumentów (Kraken, Coinbase, Binance); test PAPER")
    lb.add_argument("--paper-test", type=float, default=0.0, metavar="BTC",
                    help="kup tyle BTC na każdej giełdzie na koncie PAPER L2-CHECK (6000 USD) i uzgodnij saldo")
    lb.add_argument("--crosscheck", action="store_true", help="porównaj wykonania modelu z księgami L2")
    sv2 = sub.add_parser("service", help="etap 8: praca ciągła — cykl co godzinę w osobnym procesie, puls, "
                                         "odzyskiwanie po awarii, codzienna kopia (wyłącznie papier)")
    sv2.add_argument("--interval", type=int, default=3600)
    sv2.add_argument("--offset", type=int, default=6 * 60, help="sekundy po pełnej godzinie (świeca zamknięta)")
    sv2.add_argument("--timeout", type=float, default=50 * 60, help="limit czasu jednego cyklu")
    sv2.add_argument("--max-cycles", type=int, default=None)
    sv2.add_argument("--wait-first", action="store_true", help="pierwszy cykl o najbliższym terminie, nie od razu")
    sk = sub.add_parser("soak", help="etap 8: raport testu ciągłego działania (domyślnie 72 h)")
    sk.add_argument("--hours", type=float, default=72)
    hc = sub.add_parser("healthcheck", help="etap 8: stan zdrowia (kod wyjścia 0/1)")
    hc.add_argument("--max-bar-age-h", type=float, default=3.0)
    hc.add_argument("--no-service", action="store_true", help="nie wymagaj pulsu usługi (np. cykl z crona/CI)")
    sub.add_parser("portfolios", help="etap 7: 12 głównych + 100 laboratorium = 672 000 USD (kontrola struktury)")
    so = sub.add_parser("sources", help="etap 6: stan źródeł informacji (dostępne / niedostępne z przyczyną)")
    so.add_argument("--collect", action="store_true", help="odczytaj źródła teraz (z poszanowaniem odstępów)")
    va = sub.add_parser("validate", help="etap 5: pełna walidacja strategii (WF, purged CV, DSR, PBO, MC, koszty, "
                                         "odporność, zamrożony zbiór, benchmarki)")
    va.add_argument("ids", nargs="+", help="identyfikatory strategii, np. M09 L014")
    va.add_argument("--n-mc", type=int, default=10_000)
    va.add_argument("--n-boot", type=int, default=10_000)
    return ap


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    paths = Paths(Path(a.home)) if a.home else Paths()
    paths.ensure()
    if a.cmd == "healthcheck":               # tylko odczyt: nie tworzy bazy, kod wyjścia dla Dockera/systemd
        rep = service.health_report(paths, max_bar_age_h=a.max_bar_age_h, require_service=not a.no_service)
        _out(rep)
        return 0 if rep["ok"] else 1
    if a.cmd == "service":
        pipeline.setup_logging(paths)
        _out(service.run(paths, interval_s=a.interval, offset_s=a.offset, max_cycles=a.max_cycles,
                         timeout_s=a.timeout, run_first_now=not a.wait_first))
        return 0
    conn = db.connect(paths.db)
    if a.cmd == "l2":
        import time
        syms = [x.symbol for x in CRYPTO]
        t0 = int(time.time() * 1000)                       # chwila decyzji: przed pobraniem ksiąg
        res = {"specs": l2.refresh_specs(conn, syms), "books": {k: v.get("error", "ok") for k, v in
                                                               l2.collect_books(conn, syms).items()}}
        if a.paper_test > 0:
            ex_ = l2.PaperExchange(conn)
            if ex_.account("L2-CHECK") is None:
                ex_.open_account("L2-CHECK", 6000.0)
            res["paper"] = {v: ex_.submit_market("L2-CHECK", v, "BTC", "buy", a.paper_test, f"cli-{v}-{t0}",
                                                 decision_ms=t0, latency_ms=250)
                            for v in ("kraken", "coinbase", "binance")}
            res["reconcile"] = ex_.reconcile("L2-CHECK")
        if a.crosscheck:
            res["crosscheck"] = l2.crosscheck_fills(conn)
        _out(res)
        return 0
    if a.cmd == "init":
        _out({"added": lab.init_population(conn), "db": str(paths.db)})
    elif a.cmd == "data":
        lab.init_population(conn)
        _out(pipeline.sync_data(conn, a.days, not a.no_intraday, not a.no_macro))
    elif a.cmd == "ws":
        _out(market_data.ws_capture(conn, a.provider, CRYPTO[:5], a.seconds))
    elif a.cmd == "hourly":
        pipeline.setup_logging(paths)
        conn.close()
        _out(pipeline.hourly(paths, sync=not a.no_sync, ws_seconds=a.ws, extras=a.extras, news_fetch=a.news,
                             force_report=a.report, evolve=not a.no_evolve))
    elif a.cmd == "backtest":
        ctx = lab.load_context(conn)
        kinds = ["lab", "main"] if a.kind == "all" else [a.kind]
        specs = [s for k in kinds for s in lab.load_specs(conn, k)]
        res = lab.run_backtest(conn, ctx, specs)
        _out({k: {x: v.get(x) for x in ("net_return", "max_drawdown", "n_trades", "oos_return", "dsr", "error")}
              for k, v in res.items()})
    elif a.cmd == "forward":
        _out(lab.forward_step(conn))
    elif a.cmd == "evolve":
        _out(evolution.evolve(conn, a.week))
    elif a.cmd == "audit":
        _out(auditor.run(conn))
    elif a.cmd == "health":
        _out({"resources": health.check_resources(conn, paths.base), "providers": health.provider_health(conn)})
    elif a.cmd == "backup":
        man = health.backup(paths.db, paths.backups)
        _out({"manifest": man, "verify": health.verify_backup(paths.backups / man["file"])})
    elif a.cmd == "restore":
        conn.close()
        _out(service.safe_restore(paths, Path(a.file)))
    elif a.cmd == "resume":
        _out(resume_trading(conn, a.confirm))
    elif a.cmd == "counterfactual":
        _out({"run": counterfactual.run(paths.db, paths.experiments),
              "error_costs": counterfactual.error_costs(paths.experiments, a.horizon).to_dict("records")})
    elif a.cmd == "report":
        print(report.build(conn, a.day, paths.experiments, base=paths.base / "raporty", record=not a.preview))
    elif a.cmd == "dashboard":
        print(dashboard.build(conn, paths.base / "dashboard.html"))
    elif a.cmd == "serve":
        p = dashboard.build(conn, paths.base / "dashboard.html")
        conn.close()
        dashboard.serve(p, a.port, bind=a.bind, home=paths)
    elif a.cmd == "explain":
        _out(memory.explain(conn, a.ref))
    elif a.cmd == "similar":
        ctx = lab.load_context(conn)
        _out(memory.similar(ctx, a.symbol, len(ctx.index) - 1, a.horizon))
    elif a.cmd == "readiness":
        rows = conn.execute("SELECT strategy_id, family, level, status FROM strategies WHERE status='active' ORDER BY "
                            "level DESC, strategy_id LIMIT ?", (a.limit,)).fetchall()
        _out([dict(r) for r in rows])
    elif a.cmd == "status":
        _out({"strategies": {f"{r[0]}:{r[1]}": r[2] for r in conn.execute(
                "SELECT kind, status, COUNT(*) FROM strategies GROUP BY kind, status")},
              "bars": {f"{r[0]}": r[1] for r in conn.execute("SELECT interval, COUNT(*) FROM bars GROUP BY interval")},
              "fills": conn.execute("SELECT COUNT(*) FROM fills").fetchone()[0],
              "decisions": conn.execute("SELECT COUNT(*) FROM decisions").fetchone()[0],
              "halt": db.get_control(conn, "halt", "0"), "last_run": db.get_meta(conn, "last_run")})
    elif a.cmd == "soak":
        _out(service.soak_report(conn, hours=a.hours))
    elif a.cmd == "portfolios":
        from . import portfolios
        _out(portfolios.summary(conn))
    elif a.cmd == "sources":
        from . import sources
        out = {"collect": sources.collect(conn)} if a.collect else {}
        out["status"] = [{k: r[k] for k in ("source", "category", "status", "reason", "last_ok_at", "observations",
                                            "official")} for r in sources.status(conn)]
        _out(out)
    elif a.cmd == "validate":
        from . import validation
        ctx = lab.load_context(conn)
        specs = {s.strategy_id: s for s in lab.load_specs(conn, "lab") + lab.load_specs(conn, "main")}
        out = {}
        for sid in a.ids:
            if sid not in specs:
                out[sid] = {"error": "brak aktywnej strategii"}
                continue
            rep = validation.validate(conn, specs[sid], ctx, n_mc=a.n_mc, n_boot=a.n_boot)
            out[sid] = {"passed": rep["passed"], "failed": rep["failed"], "dev": rep["dev"],
                        "frozen": rep["frozen"].get("strategy"), "pbo": rep["pbo"].get("pbo")}
        _out(out)
    elif a.cmd == "evidence":
        from . import evidence
        print(evidence.export(conn, Path(a.out) if a.out else paths.base / "dowody.md"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
