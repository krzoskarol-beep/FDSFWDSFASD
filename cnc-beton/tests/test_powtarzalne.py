"""Powtarzalne STEP/ZIP (kosmetyka z przeglądu): stały czas w nagłówku i kolejność bloków kolorów niezależna od
kolejności, w jakiej zapisał je OpenCASCADE."""
import importlib.util
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_s = importlib.util.spec_from_file_location("powtarzalne", ROOT / "cad" / "powtarzalne.py")
PW = importlib.util.module_from_spec(_s)
_s.loader.exec_module(PW)


def _blok(n, ksz, ctx, kol_ref=None, rgb=None):
    k = kol_ref if kol_ref is not None else n + 8
    t = [f"#{n} = MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION('',(\n    #{n + 1}),#{ctx});",
         f"#{n + 1} = STYLED_ITEM('color',(#{n + 2}),#{ksz});", f"#{n + 2} = PRESENTATION_STYLE_ASSIGNMENT((#{n + 3}));",
         f"#{n + 3} = SURFACE_STYLE_USAGE(.BOTH.,#{n + 4});", f"#{n + 4} = SURFACE_SIDE_STYLE('',(#{n + 5}));",
         f"#{n + 5} = SURFACE_STYLE_FILL_AREA(#{n + 6});", f"#{n + 6} = FILL_AREA_STYLE('',(#{n + 7}));",
         f"#{n + 7} = FILL_AREA_STYLE_COLOUR('',#{k});"]
    if rgb:
        t.append(f"#{n + 8} = COLOUR_RGB('',{rgb});")
    return t


def _plik(kolejnosc):
    """Trzy bryły (#10, #20, #30), dwa kolory; pierwszy blok w pliku definiuje kolor A, ostatni – kolor B."""
    gl = "ISO-10303-21;\nHEADER;\nFILE_NAME('x','2030-05-05T10:00:00',(''),(''),'','','');\nENDSEC;\nDATA;\n#1 = X();\n"
    n, t, kol = 100, [], {}
    for ksz, kolor in kolejnosc:
        rgb = {"A": "1.,0.,0.", "B": "0.,0.,1."}[kolor]
        if kolor in kol:
            t += _blok(n, ksz, ksz + 1, kol_ref=kol[kolor]); n += 8
        else:
            kol[kolor] = n + 8
            t += _blok(n, ksz, ksz + 1, rgb=rgb); n += 9
    return gl + "\n".join(t) + "\nENDSEC;\nEND-ISO-10303-21;\n"


def test_kolejnosc_blokow_kolorow_nie_zmienia_pliku(tmp_path):
    p1, p2 = tmp_path / "a.step", tmp_path / "b.step"
    p1.write_text(_plik([(30, "B"), (10, "A"), (20, "A")]), encoding="latin-1")
    p2.write_text(_plik([(20, "A"), (30, "B"), (10, "A")]), encoding="latin-1")
    PW.ustal_step(p1)
    PW.ustal_step(p2)
    t1 = p1.read_text(encoding="latin-1")
    assert t1 == p2.read_text(encoding="latin-1")
    assert PW.CZAS_STALY in t1 and "2030-05-05" not in t1
    assert t1.count("COLOUR_RGB") == 2 and t1.index("#10);") < t1.index("#20);") < t1.index("#30);")


def test_nieznana_struktura_zostaje_bez_zmian():
    t = "DATA;\n#5 = MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION('',(#6),#1);\n#6 = INNE(#1);\nENDSEC;\n"
    assert PW._kolory_kanonicznie(t) == t


def test_zip_staly(tmp_path):
    f = tmp_path / "m.step"
    f.write_text("abc")
    z1 = PW.zip_staly(f).read_bytes()
    f.touch()
    assert PW.zip_staly(f).read_bytes() == z1
    with zipfile.ZipFile(f.with_suffix(".step.zip")) as z:
        assert z.infolist()[0].date_time == (2026, 1, 1, 0, 0, 0)
