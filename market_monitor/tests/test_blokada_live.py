"""Blokada handlu na żywo egzekwowana w kodzie (nie tylko w dokumentacji) — testy bez sieci."""
import io
import re
from pathlib import Path

import pytest

from market_monitor import blokada_live, cli, db, killswitch, modes
from market_monitor.blokada_live import BlokadaLive

PKG = Path(__file__).resolve().parents[1]
ROOT = PKG.parent


class TTY(io.StringIO):
    def isatty(self):
        return True


@pytest.mark.parametrize("var", blokada_live.ZMIENNE_AUTOMATU)
def test_automation_is_refused_even_with_correct_phrase(var):
    with pytest.raises(BlokadaLive, match="automat"):
        blokada_live.operator("LIVE x US", env={var: "1"}, stdin=TTY(), ask=lambda _p: "TAK LIVE x US")


def test_no_terminal_is_refused():
    with pytest.raises(BlokadaLive, match="terminala"):
        blokada_live.operator("WZNOWIENIE", env={}, stdin=io.StringIO(), ask=lambda _p: "TAK WZNOWIENIE")


@pytest.mark.parametrize("typed", ["", "tak WZNOWIENIE", "TAK", "TAK WZNOWIENIE!", "TAK LIVE x US"])
def test_wrong_phrase_is_refused(typed):
    with pytest.raises(BlokadaLive, match="fraza"):
        blokada_live.operator("WZNOWIENIE", env={}, stdin=TTY(), ask=lambda _p: typed)


def test_eof_is_refused():
    def eof(_p):
        raise EOFError
    with pytest.raises(BlokadaLive):
        blokada_live.operator("WZNOWIENIE", env={}, stdin=TTY(), ask=eof)


def test_human_with_exact_phrase_passes():
    blokada_live.operator("POTWIERDZ 7", env={"CI": "", "GITHUB_ACTIONS": "false"}, stdin=TTY(),
                          ask=lambda _p: "  TAK POTWIERDZ 7 ")


def test_this_test_process_itself_cannot_pass_default_guard():
    """W CI i w sesji Claude Code (albo bez terminala) domyślna blokada zawsze odmawia."""
    with pytest.raises(BlokadaLive):
        blokada_live.operator("LIVE x US", ask=lambda _p: "TAK LIVE x US")


def test_cli_mode_live_refused_without_human(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(modes, "live_eligibility", lambda *_a: modes.Eligibility(True, ["ok"]))
    rc = cli.main(["--db", str(tmp_path / "m.db"), "tryb", "trend", "US", "live"])
    assert rc == 2 and "Odmowa trybu live" in capsys.readouterr().out
    conn = db.connect(tmp_path / "m.db")
    assert modes.get_mode(conn, "trend", "US") == "paper"


def test_paper_mode_never_needs_human(tmp_path):
    conn = db.connect(tmp_path / "p.db")
    assert modes.set_mode(conn, "trend", "US", "paper").ok


def test_resume_function_guarded(tmp_path):
    conn = db.connect(tmp_path / "r.db")
    with pytest.raises(BlokadaLive):
        killswitch.resume(conn, "2026-12-13T00:00:00Z", {"env": {"GITHUB_ACTIONS": "true"}, "stdin": TTY()})
    assert db.get_setting(conn, killswitch.RESUME_KEY) is None


# ------------------------------------------------------------------ brak ścieżki do brokera w kodzie

BROKER_SDK = ("alpaca", "alpaca_trade_api", "ib_insync", "ibapi", "ccxt", "robin_stocks", "tradier", "schwab",
              "oandapyV20", "binance", "xtb", "tda", "etrade", "webull", "degiro", "td_ameritrade")
BROKER_HOSTS = ("alpaca.markets", "interactivebrokers", "ibkr", "tradier.com", "schwabapi", "oanda.com",
                "binance.com", "xtb.com", "degiro", "webull")


def _sources():
    return [p for p in PKG.rglob("*.py") if "tests" not in p.parts]


def test_no_broker_sdk_imported_anywhere():
    pat = re.compile(r"^\s*(?:import|from)\s+(" + "|".join(BROKER_SDK) + r")\b", re.M)
    hits = [str(p) for p in _sources() if pat.search(p.read_text(encoding="utf-8"))]
    assert hits == []


def test_no_broker_api_host_in_code():
    hits = [(str(p), h) for p in _sources() for h in BROKER_HOSTS if h in p.read_text(encoding="utf-8").lower()]
    assert hits == []


def test_only_alerts_and_fixed_read_queries_use_post():
    """Poza alertami tylko odczyt /info. Format i lista zapytań sprawdzane w test_crypto_copy."""
    pat = re.compile(r"requests\.(post|put|delete|patch)|Request\([^)]*data=|urlopen\([^)]*data=")
    for p in _sources():
        if p == PKG / "alerts.py":
            continue
        src = p.read_text(encoding="utf-8")
        if p == PKG / "crypto_data.py":
            allowed = 'Request("https://api.hyperliquid.xyz/info", data=json.dumps(query).encode(),'
            assert src.count(allowed) == 1
            assert "/exchange" not in src
            src = src.replace(allowed, "")
        assert not pat.search(src), p


def test_control_center_is_read_only_and_local():
    src = (PKG / "control_center.py").read_text(encoding="utf-8")
    assert not re.search(r"def do_(POST|PUT|DELETE|PATCH)", src)
    assert '"127.0.0.1"' in src
    from market_monitor import control_center
    assert control_center.status()["live_ready"] is False


def test_workflows_never_enable_live_confirm_or_resume():
    for wf in (ROOT / ".github" / "workflows").glob("*.yml"):
        txt = wf.read_text(encoding="utf-8")
        for cmd in (r"market_monitor\S*\s+tryb\b", r"\bpotwierdz\b", r"market_monitor\S*\s+resume\b"):
            assert not re.search(cmd, txt), f"{wf.name}: {cmd}"


def test_guard_called_in_every_live_entry_point():
    src_modes = (PKG / "modes.py").read_text(encoding="utf-8")
    assert src_modes.count("blokada_live.operator(") >= 2          # set_mode(live) i confirm
    assert "blokada_live.operator(" in (PKG / "killswitch.py").read_text(encoding="utf-8")
    assert "db.set_setting(conn, killswitch.RESUME_KEY" not in (PKG / "cli.py").read_text(encoding="utf-8")
