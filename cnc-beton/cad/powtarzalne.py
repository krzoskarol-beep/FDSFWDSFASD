"""Powtarzalne pliki wyjściowe (kosmetyka z przeglądu): ten sam model -> te same bajty STEP/ZIP.

OpenCASCADE wpisuje do nagłówka STEP bieżący czas, a zipfile – czas modyfikacji pliku. Oba zastępujemy stałą,
żeby diff w repozytorium pokazywał tylko zmiany geometrii. Do tego OpenCASCADE zapisuje bloki kolorów (MECHANICAL_
DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION → STYLED_ITEM → … → COLOUR_RGB) w kolejności zależnej od adresów
w pamięci – `_kolory_kanonicznie` przepisuje je posortowane po bryle, z tymi samymi numerami encji.
"""
import re
import zipfile
from pathlib import Path

CZAS_STALY = "2026-01-01T00:00:00"
_ZIP_CZAS = (2026, 1, 1, 0, 0, 0)


_ENC = re.compile(r"^#(\d+) = ", re.M)


def _kolory_kanonicznie(t: str) -> str:
    """Sekcja stylów od pierwszego MDGPR do ENDSEC → ta sama treść, bloki posortowane po (bryła, kontekst).
    Gdy struktura jest inna niż oczekiwana, zwraca tekst bez zmian."""
    i = t.find("MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION")
    if i < 0:
        return t
    a = t.rfind("\n#", 0, i) + 1
    b = t.index("ENDSEC;", a)
    sek = t[a:b]
    pozycje = [m.start() for m in _ENC.finditer(sek)]
    if not pozycje or pozycje[0] != 0:
        return t
    ent = {}
    for k, p0 in enumerate(pozycje):
        p1 = pozycje[k + 1] if k + 1 < len(pozycje) else len(sek)
        m = _ENC.match(sek, p0)
        ent[int(m.group(1))] = " ".join(sek[m.end():p1].split())
    ids = sorted(ent)
    if ids != list(range(ids[0], ids[0] + len(ids))):
        return t

    def ref(x):
        return [int(r) for r in re.findall(r"#(\d+)", x)]
    grupy = []
    try:
        for n, v in ent.items():
            if not v.startswith("MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION("):
                continue
            si, ctx = ref(v)
            psa, ksz = ref(ent[si])
            nazwa_si = re.match(r"STYLED_ITEM\('([^']*)'", ent[si]).group(1)
            ssu = ref(ent[psa])[0]
            uz = re.match(r"SURFACE_STYLE_USAGE\((\.[A-Z]+\.),", ent[ssu]).group(1)
            sss = ref(ent[ssu])[0]
            ssfa = ref(ent[sss])[0]
            fas = ref(ent[ssfa])[0]
            fasc = ref(ent[fas])[0]
            kol = ref(ent[fasc])[0]
            rgb = ent[kol]
            if not rgb.startswith("COLOUR_RGB("):
                return t
            grupy.append((ksz, ctx, nazwa_si, uz, rgb))
    except (KeyError, ValueError, AttributeError):
        return t
    grupy.sort(key=lambda g: (g[0], g[1]))
    nr = ids[0]
    out, kolory = [], {}
    for ksz, ctx, nazwa_si, uz, rgb in grupy:
        b0 = nr
        out += [f"#{b0} = MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION('',(#{b0 + 1}),#{ctx});",
                f"#{b0 + 1} = STYLED_ITEM('{nazwa_si}',(#{b0 + 2}),#{ksz});",
                f"#{b0 + 2} = PRESENTATION_STYLE_ASSIGNMENT((#{b0 + 3}));",
                f"#{b0 + 3} = SURFACE_STYLE_USAGE({uz},#{b0 + 4});",
                f"#{b0 + 4} = SURFACE_SIDE_STYLE('',(#{b0 + 5}));",
                f"#{b0 + 5} = SURFACE_STYLE_FILL_AREA(#{b0 + 6});",
                f"#{b0 + 6} = FILL_AREA_STYLE('',(#{b0 + 7}));"]
        nr = b0 + 8
        if rgb not in kolory:
            kolory[rgb] = nr + 0
            out.append(f"#{b0 + 7} = FILL_AREA_STYLE_COLOUR('',#{nr});")
            out.append(f"#{nr} = {rgb}")
            nr += 1
        else:
            out.append(f"#{b0 + 7} = FILL_AREA_STYLE_COLOUR('',#{kolory[rgb]});")
    if nr - ids[0] != len(ids):
        return t
    return t[:a] + "\n".join(out) + "\n" + t[b:]


def ustal_step(sciezka):
    p = Path(sciezka)
    t = p.read_text(encoding="latin-1")
    t2 = re.sub(r"(FILE_NAME\('[^']*',')[^']*(')", rf"\g<1>{CZAS_STALY}\g<2>", t, count=1)
    t2 = _kolory_kanonicznie(t2)
    if t2 != t:
        p.write_text(t2, encoding="latin-1")
    return p


def zip_staly(plik, cel=None):
    plik = Path(plik)
    cel = Path(cel) if cel else plik.with_suffix(plik.suffix + ".zip")
    info = zipfile.ZipInfo(plik.name, date_time=_ZIP_CZAS)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    with zipfile.ZipFile(cel, "w") as z:
        z.writestr(info, plik.read_bytes(), compresslevel=9)
    return cel
