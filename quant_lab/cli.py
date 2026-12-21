"""Polecenia: python -m quant_lab <polecenie> [opcje]."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import (auditor, counterfactual, dashboard, db, evolution, health, lab, market_data, memory, pipeline,
               readiness, report)
from .config import CRYPTO, Paths


def _out(x) -> None:
    print(json.dumps(x, indent=1, ensure_ascii=False, default=str))


def main(argv: list[str] | None = None) -> int:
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
    rs = sub.add_parser("restore", help="odtworzenie bazy z kopii")
    rs.add_argument("file")
    cf = sub.add_parser("counterfactual", help="scenariusze alternatywne i koszt błędów")
    cf.add_argument("--horizon", default="24h")
    rp = sub.add_parser("report", help="raport dzienny")
    rp.add_argument("--day")
    rp.add_argument("--preview", action="store_true", help="podgląd bez zapisu w tabeli raportów")
    sub.add_parser("dashboard", help="zapisz dashboard HTML")
    sv = sub.add_parser("serve", help="serwuj dashboard lokalnie")
    sv.add_argument("--port", type=int, default=8766)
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
    a = ap.parse_args(argv)
    paths = Paths(Path(a.home)) if a.home else Paths()
    paths.ensure()
    conn = db.connect(paths.db)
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
        _out(health.restore(Path(a.file), paths.db))
    elif a.cmd == "counterfactual":
        _out({"run": counterfactual.run(paths.db, paths.experiments),
              "error_costs": counterfactual.error_costs(paths.experiments, a.horizon).to_dict("records")})
    elif a.cmd == "report":
        print(report.build(conn, a.day, paths.experiments, base=paths.base / "raporty", record=not a.preview))
    elif a.cmd == "dashboard":
        print(dashboard.build(conn, paths.base / "dashboard.html"))
    elif a.cmd == "serve":
        p = dashboard.build(conn, paths.base / "dashboard.html")
        dashboard.serve(p, a.port)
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
    elif a.cmd == "evidence":
        from . import evidence
        print(evidence.export(conn, Path(a.out) if a.out else paths.base / "dowody.md"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
