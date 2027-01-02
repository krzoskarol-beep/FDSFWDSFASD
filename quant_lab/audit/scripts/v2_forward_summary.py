"""AUDIT V2: podsumowanie okresu forward (PAPER) z kopii bazy laboratorium.

Użycie: PYTHONPATH=. python quant_lab/audit/scripts/v2_forward_summary.py <KOPIA lab.sqlite>
Pracuje wyłącznie na kopii: wyniki decyzji są liczone od nowa bieżącym kodem (po poprawce V2-M5 wynik sprzedaży
jest symetryczny), więc tabela decision_outcomes kopii jest zastępowana. Nie uruchamiać na bazie produkcyjnej.
"""
import json
import sqlite3
import sys

from quant_lab import db, decision_log, l2_forward
from quant_lab.dashboard_v2 import baselines_live

path = sys.argv[1]
raw = sqlite3.connect(path)
if raw.execute("SELECT COUNT(*) FROM sqlite_master WHERE name='decision_outcomes'").fetchone()[0]:
    raw.execute("DROP TABLE decision_outcomes")          # tylko kopia; tabela odtworzona i przeliczona niżej
    raw.commit()
raw.close()
conn = db.connect(path)
out = {}
r = conn.execute("SELECT MIN(ts), MAX(ts), COUNT(*) FROM decisions d JOIN strategies s USING(strategy_id) "
                 "WHERE s.kind='main'").fetchone()
out["decisions_main"] = {"from_ts": r[0], "to_ts": r[1], "n": r[2]}
out["decisions_all"] = conn.execute("SELECT COUNT(*) FROM decisions").fetchone()[0]
out["fills_all"] = conn.execute("SELECT COUNT(*) FROM fills").fetchone()[0]
out["fills_main"] = conn.execute("SELECT COUNT(*) FROM fills f JOIN strategies s USING(strategy_id) "
                                 "WHERE s.kind='main'").fetchone()[0]
out["last_bar_ts"] = conn.execute("SELECT MAX(ts) FROM bars WHERE interval='1h'").fetchone()[0]
eq = {}
for sid, cap in conn.execute("SELECT strategy_id, capital FROM strategies WHERE kind='main' ORDER BY strategy_id"):
    row = conn.execute("SELECT ts, equity, exposure FROM equity WHERE strategy_id=? ORDER BY ts DESC LIMIT 1",
                       (sid,)).fetchone()
    eq[sid] = {"capital": cap, "equity": round(row[1], 2) if row else None, "ts": row[0] if row else None,
               "exposure": round(row[2], 4) if row and row[2] is not None else None}
out["main_equity"] = eq
out["main_equity_total"] = round(sum(v["equity"] or 0 for v in eq.values()), 2)
out["main_capital_total"] = round(sum(v["capital"] or 0 for v in eq.values()), 2)
out["baselines_same_window"] = baselines_live(conn)
out["l2_forward"] = l2_forward.summary(conn)
out["resolve"] = decision_log.resolve(conn)
out["outcomes"] = decision_log.report(conn)
print(json.dumps(out, ensure_ascii=False, default=str, indent=1))
