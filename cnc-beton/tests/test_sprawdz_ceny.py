"""Kontrola cen BOM (W3): wiek ceny, niezapisana zmiana, alarm dryfu, status HTTP (bez sieci)."""
import datetime as dt
import io
import sys
import urllib.error
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bom"))
import sprawdz_ceny as S  # noqa: E402

D = dt.date(2026, 12, 5)
STAN_REPO = dt.date(2026, 12, 7)   # najnowsza data sprawdzenia w bom.csv (M1, M2: 2026-12-06) nie może być z przyszłości


def _p(k="A1", cena=10.0, data="2026-12-05", link="https://x.test/a", status="sprawdzona"):
    return {"klucz": k, "cena": cena, "status": status, "link": link, "data": data, "opis": k}


def _h(*ceny, link="https://x.test/a"):
    return {"A1": [{"id": "A1", "data": f"2026-12-0{i + 1}", "cena_opak_usd": f"{c:.2f}", "status_ceny": "sprawdzona",
                    "link": link, "zrodlo": "t"} for i, c in enumerate(ceny)]}


def test_repozytorium_bez_bledow():
    """Każda cena w bom.csv i katalogu ma wpis w historii; CI pada przy niezapisanej zmianie."""
    b, _, _ = S.kontrola(S.pozycje(), S.historia(), STAN_REPO)
    assert b == []
    h = S.historia()
    assert [w["cena_opak_usd"] for w in h["N2"]] == ["30.39", "28.89"]          # przegląd W3: zmiana N2 zapisana
    assert h["W2"][0]["link"] != h["W2"][-1]["link"]                           # W2: inny produkt, nie dryf


def test_niezapisana_zmiana_to_blad():
    b, _, _ = S.kontrola([_p(cena=11.0)], _h(10.0), D)
    assert len(b) == 1 and "niezapisana" in b[0]


def test_wiek_ceny_ostrzezenie_i_przyszlosc():
    _, o, _ = S.kontrola([_p(data="2026-08-01")], _h(10.0), D)
    assert o and "dni" in o[0]
    b, _, _ = S.kontrola([_p(data="2027-01-01")], _h(10.0), D)
    assert any("przyszłości" in x for x in b)


def test_sprawdzona_bez_linku_lub_daty():
    b, _, _ = S.kontrola([_p(link="-", data="")], _h(10.0, link="-"), D)
    assert len([x for x in b if "bez" in x]) == 2


def test_szacunek_bez_daty_dozwolony_ale_w_historii():
    b, o, _ = S.kontrola([_p(status="szacunek", link="-", data="")], _h(10.0, link="-"), D)
    assert b == [] and o == []
    b, _, _ = S.kontrola([_p(k="NOWA")], {}, D)
    assert "brak w historii" in b[0]


def test_dryf_tylko_przy_tym_samym_linku():
    _, _, d = S.kontrola([_p(cena=12.0)], _h(10.0, 12.0), D)
    assert d and d[0][3] == pytest.approx(0.2)
    _, _, d = S.kontrola([_p(cena=11.0)], _h(10.0, 11.0), D)
    assert d == []                                        # 10 % < próg 15 %
    h = _h(10.0, 30.0)
    h["A1"][0]["link"] = "-"
    _, _, d = S.kontrola([_p(cena=30.0)], h, D)
    assert d == []


def test_dopisz_i_main(tmp_path, monkeypatch):
    hist = tmp_path / "h.csv"
    assert S.dopisz([_p()], {}, "t", hist) == 1
    assert S.dopisz([_p()], S.historia(hist), "t", hist) == 0
    assert S.dopisz([_p(cena=9.0)], S.historia(hist), "t", hist) == 1
    assert [w["cena_opak_usd"] for w in S.historia(hist)["A1"]] == ["10.00", "9.00"]
    monkeypatch.setattr(S, "HISTORIA", hist)
    monkeypatch.setattr(S, "pozycje", lambda: [_p(cena=9.0, data="2026-01-01")])
    out = tmp_path / "c.md"
    assert S.main(["--dzis", "2026-12-05", "--wyjscie", str(out)]) == 0
    assert "starsza" in out.read_text(encoding="utf-8") or "dni temu" in out.read_text(encoding="utf-8")
    assert S.main(["--dzis", "2026-12-05", "--wyjscie", str(out), "--scisle"]) == 1
    monkeypatch.setattr(S, "pozycje", lambda: [_p(cena=8.0)])
    assert S.main(["--dzis", "2026-12-05", "--wyjscie", str(out)]) == 1
    assert S.main(["--dzis", "2026-12-05", "--wyjscie", str(out), "--zapisz"]) == 0
    monkeypatch.setattr(S, "status_http", lambda u: "200")
    assert S.main(["--dzis", "2026-12-05", "--wyjscie", str(out), "--online"]) == 0
    assert "| A1 | 200 |" in out.read_text(encoding="utf-8")


def test_status_http_bez_sieci():
    class R(io.BytesIO):
        status = 200
    assert S.status_http("https://x.test", otworz=lambda req, timeout: R()) == "200"

    def e404(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 404, "nf", {}, None)
    assert S.status_http("https://x.test", otworz=e404) == "404"

    def brak(req, timeout):
        assert req.get_header("User-agent") == "bom-link-check/1.0"
        raise urllib.error.URLError("dns")
    assert S.status_http("https://x.test", otworz=brak).startswith("błąd")
