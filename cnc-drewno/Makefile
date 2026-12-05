# Grawerka do drewna – regeneracja wyników. Uruchamiać z katalogu cnc-drewno/.
# Wersja do betonu (../cnc-beton) jest importowana, nie kopiowana – musi leżeć obok.
PY ?= python
# Python z modułem bpy (Blender 5.x jako moduł: Python 3.11 + pip install bpy)
BPY ?= python3.11

.PHONY: wszystko obliczenia testy symulacja weryfikacja nadzor cad bom blender blender-eksport blender-test szczegoly blender-1do1 film czysc

wszystko: obliczenia bom symulacja weryfikacja nadzor testy

obliczenia:
	$(PY) calc/mechanika_drewno.py

bom:
	$(PY) bom/bom.py

symulacja:
	$(PY) scripts/sim_drewno.py

# niezależna weryfikacja docs/02 (MES, bryły sztywne, Monte Carlo) -> docs/10
weryfikacja:
	$(PY) calc/weryfikacja.py

# nadzór pracy grblHAL na wirtualnym sterowniku -> docs/12
nadzor:
	$(PY) -m nadzor raport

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
	$(PY) ../cnc-beton/cad/blender/eksport.py drewno

blender-test:
	$(BPY) ../cnc-beton/cad/blender/kolizje.py cad/out/blender $(BLENDER_OPCJE)

# model 1:1 (śruby, nakrętki, krańcówki, elektronika, przewody) -> cad/out/model_1do1.json, grawerka_1do1.step.zip,
# cad/out/blender_1do1/*, docs/13_model_1do1.md; kod wyjścia 1 = kolizja montażowa (także w 8 położeniach
# skrajnych) albo krańcówka nie działa. Wymaga cadquery.
szczegoly:
	$(PY) ../cnc-beton/cad/szczegoly.py drewno
	$(PY) ../cnc-beton/cad/dok_1do1.py drewno

# model 1:1 w Blenderze: rendery widoków + .blend (materiały PBR) i test kolizji w ruchu (~1 h na 4 rdzeniach)
blender-1do1: szczegoly
	$(BPY) ../cnc-beton/cad/blender/szczegolowy.py cad/out/blender_1do1 --blend cad/out/blender_1do1/model_1do1.blend --obrazy docs/img
	$(PY) ../cnc-beton/cad/blender/eksport.py drewno_1do1
	$(BPY) ../cnc-beton/cad/blender/kolizje.py cad/out/blender_1do1_ruch --raport cad/out/kolizje_blender_1do1.md --bez-obrazow
	$(PY) ../cnc-beton/cad/dok_1do1.py drewno

# film MP4 z animacji ruchu (po make blender) -> cad/out/blender/cnc-drewno_ruch.mp4 (nie w repozytorium)
film:
	$(BPY) ../cnc-beton/cad/blender/film.py cad/out/blender/cnc-drewno_ruch.blend --co 8

czysc:
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
	rm -rf .pytest_cache
