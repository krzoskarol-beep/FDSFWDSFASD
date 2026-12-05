"""Powtarzalne pliki wyjściowe (kosmetyka z przeglądu): ten sam model -> te same bajty STEP/ZIP.

OpenCASCADE wpisuje do nagłówka STEP bieżący czas, a zipfile – czas modyfikacji pliku. Oba zastępujemy stałą,
żeby diff w repozytorium pokazywał tylko zmiany geometrii.
"""
import re
import zipfile
from pathlib import Path

CZAS_STALY = "2026-01-01T00:00:00"
_ZIP_CZAS = (2026, 1, 1, 0, 0, 0)


def ustal_step(sciezka):
    p = Path(sciezka)
    t = p.read_text(encoding="latin-1")
    t2 = re.sub(r"(FILE_NAME\('[^']*',')[^']*(')", rf"\g<1>{CZAS_STALY}\g<2>", t, count=1)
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
