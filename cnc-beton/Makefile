# Grawerka do betonu – regeneracja wyników. Uruchamiać z katalogu cnc-beton/.
PY ?= python
# Python z modułem bpy (Blender 5.x jako moduł: Python 3.11 + pip install bpy)
BPY ?= python3.11

.PHONY: wszystko obliczenia weryfikacja nadzor testy symulacja cad bom blender blender-eksport blender-test szczegoly blender-1do1 blender-cykl film czysc

wszystko: obliczenia weryfikacja bom symulacja nadzor testy

obliczenia:
	$(PY) calc/mechanika.py
	$(PY) calc/kotwienie.py

# docs/09 – niezależna weryfikacja (pełny łańcuch, bryły sztywne, MES, Monte Carlo, ulepszenia)
weryfikacja:
	$(PY) calc/weryfikacja.py

# docs/11 – nadzór pracy grblHAL na wirtualnym sterowniku (docs/10)
nadzor:
	$(PY) -m nadzor raport

bom:
	$(PY) bom/bom.py
	$(PY) bom/koszt_pl.py

symulacja:
	$(PY) scripts/sim_raport.py
	$(PY) scripts/symulacja_cyklu.py --md docs/18_symulacja_cyklu.md > /dev/null

testy:
	$(PY) -m pytest -q tests

# wymaga cadquery (pip install cadquery)
cad:
	$(PY) cad/model.py
	$(PY) cad/plaskie.py
	$(PY) cad/podglad.py
	$(PY) cad/akcesoria.py

# test kolizji w Blenderze -> cad/out/kolizje_blender.md, cad/out/blender/*.blend, docs/img/blender_*.png
# eksport siatek i kinematyki: cadquery ($(PY)); test: bpy ($(BPY)); BLENDER_OPCJE=--bez-obrazow bez renderów
blender: blender-eksport blender-test

blender-eksport:
	$(PY) cad/blender/eksport.py beton

blender-test:
	$(BPY) cad/blender/kolizje.py cad/out/blender $(BLENDER_OPCJE)

# model 1:1 (śruby, nakrętki, krańcówki, elektronika, przewody) -> cad/out/model_1do1.json, grawerka_1do1.step.zip,
# cad/out/blender_1do1/*, docs/12_model_1do1.md; kod wyjścia 1 = kolizja montażowa (także w 8 położeniach
# skrajnych) albo krańcówka nie działa. Wymaga cadquery.
szczegoly:
	$(PY) cad/szczegoly.py beton
	$(PY) cad/dok_1do1.py beton

# model 1:1 w Blenderze: rendery widoków + .blend (materiały PBR) i test kolizji w ruchu (~1 h na 4 rdzeniach)
blender-1do1: szczegoly
	$(BPY) cad/blender/szczegolowy.py cad/out/blender_1do1 --blend cad/out/blender_1do1/model_1do1.blend --obrazy docs/img
	$(PY) cad/blender/eksport.py beton_1do1
	$(BPY) cad/blender/kolizje.py cad/out/blender_1do1_ruch --raport cad/out/kolizje_blender_1do1.md --bez-obrazow
	$(PY) cad/dok_1do1.py beton

# cały cykl pracy w jednej scenie: model 1:1 jedzie po ruchu z symulacji programów (skan, podkładka, punkty
# wejścia, czujnik długości, grawer) -> cad/out/blender_cykl/grawerka_cykl.blend, docs/img/cykl_*.jpg
blender-cykl:
	$(PY) scripts/cykl_do_blendera.py
	$(BPY) cad/blender/scena_cyklu.py --obrazy docs/img

# film MP4 z animacji ruchu (po make blender) -> cad/out/blender/cnc-beton_ruch.mp4 (nie w repozytorium)
film:
	$(BPY) cad/blender/film.py cad/out/blender/cnc-beton_ruch.blend --co 3

czysc:
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
	rm -rf .pytest_cache
