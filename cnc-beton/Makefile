# Grawerka do betonu – regeneracja wyników. Uruchamiać z katalogu cnc-beton/.
PY ?= python
# Python z modułem bpy (Blender 5.x jako moduł: Python 3.11 + pip install bpy)
BPY ?= python3.11

.PHONY: wszystko obliczenia weryfikacja nadzor testy symulacja cad bom blender blender-eksport blender-test film czysc

wszystko: obliczenia weryfikacja bom symulacja nadzor testy

obliczenia:
	$(PY) calc/mechanika.py

# docs/09 – niezależna weryfikacja (pełny łańcuch, bryły sztywne, MES, Monte Carlo, ulepszenia)
weryfikacja:
	$(PY) calc/weryfikacja.py

# docs/11 – nadzór pracy grblHAL na wirtualnym sterowniku (docs/10)
nadzor:
	$(PY) -m nadzor raport

bom:
	$(PY) bom/bom.py

symulacja:
	$(PY) scripts/sim_raport.py

testy:
	$(PY) -m pytest -q tests

# wymaga cadquery (pip install cadquery)
cad:
	$(PY) cad/model.py
	$(PY) cad/plaskie.py
	$(PY) cad/podglad.py

# test kolizji w Blenderze -> cad/out/kolizje_blender.md, cad/out/blender/*.blend, docs/img/blender_*.png
# eksport siatek i kinematyki: cadquery ($(PY)); test: bpy ($(BPY)); BLENDER_OPCJE=--bez-obrazow bez renderów
blender: blender-eksport blender-test

blender-eksport:
	$(PY) cad/blender/eksport.py beton

blender-test:
	$(BPY) cad/blender/kolizje.py cad/out/blender $(BLENDER_OPCJE)

# film MP4 z animacji ruchu (po make blender) -> cad/out/blender/cnc-beton_ruch.mp4 (nie w repozytorium)
film:
	$(BPY) cad/blender/film.py cad/out/blender/cnc-beton_ruch.blend --co 3

czysc:
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
	rm -rf .pytest_cache
