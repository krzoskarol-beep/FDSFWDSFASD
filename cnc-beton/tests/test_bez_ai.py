"""Bezpieczeństwo działa bez AI (pkt 4 zlecenia): model językowy nie ma ścieżki do sterownika.

Sprawdzane statycznie (AST) na kodzie, który rozmawia z grblHAL:
  * analiza.py (jedyne miejsce z tekstem dla AI) importuje tylko json i statistics – bez transportu, sterownika,
    plików ustawień;
  * moduły sterujące (nadzorca, strumien, sekcje, autolevel) nie importują analiza.py;
  * żaden moduł sterujący nie wysyła wznowienia `~` (RT_CYKL_START), resetu ani `$X`/`$H` – po wstrzymaniu,
    alarmie i STOP wznowienie robi wyłącznie człowiek (brak samoczynnego restartu).
Wirtualny grblHAL (wirtualny.py) obsługuje te komendy jako odbiorca – jest wyłączony z listy nadawców.
"""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STERUJACE = [ROOT / "nadzor" / n for n in ("nadzorca.py", "strumien.py", "sekcje.py", "scenariusze.py",
                                           "__main__.py")] + sorted((ROOT / "autolevel").glob("*.py"))
ZAKAZANE_NAZWY = {"RT_CYKL_START", "RT_RESET"}
ZAKAZANE_TEKSTY = {"~", "$X", "$H", "\x18"}


def _drzewo(p):
    return ast.parse(p.read_text(encoding="utf-8"), filename=str(p))


def _importy(t):
    out = set()
    for w in ast.walk(t):
        if isinstance(w, ast.Import):
            out |= {a.name for a in w.names}
        elif isinstance(w, ast.ImportFrom):
            out.add(("." * w.level) + (w.module or ""))
            out |= {a.name for a in w.names}
    return out


def test_analiza_bez_dostepu_do_sterownika():
    imp = _importy(_drzewo(ROOT / "nadzor" / "analiza.py"))
    assert imp <= {"__future__", "annotations", "json", "statistics"}, imp


def test_sterowanie_nie_importuje_analizy_poza_raportem():
    for p in STERUJACE:
        imp = _importy(_drzewo(p))
        uzyte = {i for i in imp if "analiza" in i or i in ("prompt_dla_ai",)}
        if p.name == "__main__.py" and p.parent.name == "nadzor":
            assert uzyte <= {".analiza", "prompt_dla_ai"}     # tylko wydruk tekstu dla AI (polecenie `prompt`)
            continue
        if p.name == "scenariusze.py":
            assert uzyte <= {".analiza", "podsumowanie", "propozycje"}   # deterministyczne, po zadaniu
            continue
        assert not uzyte, (p.name, uzyte)


def test_brak_samoczynnego_wznowienia():
    for p in STERUJACE:
        t = _drzewo(p)
        for w in ast.walk(t):
            if isinstance(w, ast.Name):
                assert w.id not in ZAKAZANE_NAZWY, (p.name, w.id, w.lineno)
            if isinstance(w, ast.Attribute):
                assert w.attr not in ZAKAZANE_NAZWY, (p.name, w.attr, w.lineno)
            if isinstance(w, ast.Constant) and isinstance(w.value, (str, bytes)):
                v = w.value.decode("latin-1") if isinstance(w.value, bytes) else w.value
                assert v.strip() not in ZAKAZANE_TEKSTY, (p.name, v, w.lineno)


def test_prompt_zakazuje_sterowania_i_wylaczania_blokad():
    from nadzor.analiza import prompt_dla_ai
    t = prompt_dla_ai({"koniec": "zakonczone"}, ["x"])
    assert "tylko propozycje" in t and "nie wydajesz poleceń maszynie" in t
    for blokada in ("E-stopu", "osłony", "odciągu", "blokad sondy"):
        assert blokada in t
