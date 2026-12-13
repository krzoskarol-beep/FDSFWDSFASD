"""Lokalny panel kontrolny tylko do odczytu (127.0.0.1): stan forward i integralność dziennika obserwacji.
Bez żadnych akcji handlowych ani zapisu — tylko GET; tryb zawsze PAPER, `live_ready` zawsze False."""
import argparse
import json
import sqlite3
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from .audit_ledger import AuditLedger, verify_jsonl

ROOT = Path(__file__).resolve().parents[1]
FORWARD = ROOT / "paper-trading" / "forward"

def _read(path, reader, default=None):
    try:
        return reader(path) if path.exists() else default
    except (OSError, ValueError, sqlite3.Error) as exc:
        return {"ok": False, "blad": str(exc)}


def _state(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Uszkodzony stan forward")
    json.dumps(data, allow_nan=False)
    return data


def status(forward_dir: Path = FORWARD):
    state = _read(forward_dir / "state.json", _state, {})
    audit = _read(forward_dir / "observations.sqlite", AuditLedger.verify_file)
    arch = _read(forward_dir / "obserwacje.jsonl", verify_jsonl)
    consistent = bool(audit and audit.get("head") and audit == arch)
    return {"mode": "PAPER", "live_ready": False, "forward": state, "audit": audit,
            "archiwum": arch, "zgodne_dzienniki": consistent}


HTML = """<!doctype html><html lang="pl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Panel kontrolny — handel papierowy</title><style>
body{background:#101822;color:#e2e8f0;font:16px system-ui;margin:24px auto;max-width:960px;padding:0 16px}h1{font-size:28px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}article,pre{background:#1e293b;padding:18px;border-radius:12px;overflow:auto}
small{color:#94a3b8}b{display:block;font-size:24px;margin-top:8px}.warn{color:#fbbf24}button{padding:10px}
</style><h1>Panel kontrolny</h1><p class="warn">PAPER — handel rzeczywisty zablokowany</p>
<div class="grid" id="metrics"></div><h2>Stan i integralność</h2><pre id="details"></pre><button id="refresh">Odśwież</button>
<script>
async function load(){try{const r=await fetch('/api/status',{cache:'no-store'});if(!r.ok)throw Error('Błąd statusu');const d=await r.json(),f=d.forward;
const metrics=[['Wynik PLN',f.net_pln],['Obsunięcie %',f.max_dd_pct],['Transakcje',f.trades],['Profit factor',f.profit_factor],['Zdarzenia audytu',d.audit?.events]];
document.getElementById('metrics').replaceChildren(...metrics.map(([k,v])=>{let a=document.createElement('article'),s=document.createElement('small'),b=document.createElement('b');s.textContent=k;b.textContent=v==null?'—':typeof v==='number'?Number(v.toFixed(2)):v;a.append(s,b);return a}));
document.getElementById('details').textContent=JSON.stringify(d,null,2)}catch(e){document.getElementById('details').textContent=String(e)}}
document.getElementById('refresh').onclick=load;load();setInterval(load,30000)
</script></html>"""

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            if self.path == "/":
                body, kind = HTML.encode(), "text/html; charset=utf-8"
            elif self.path == "/api/status":
                body, kind = json.dumps(status(), allow_nan=False).encode(), "application/json"
            else:
                self.send_error(404); return
        except Exception:
            self.send_error(503, "Stan niedostępny"); return
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

def main():
    p = argparse.ArgumentParser(description="Lokalny panel kontrolny (tylko odczyt).")
    p.add_argument("--port", type=int, default=8765, help="port na 127.0.0.1 (domyślnie 8765)")
    args = p.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        print(f"http://127.0.0.1:{args.port}")
        server.serve_forever()

if __name__ == "__main__":
    main()
