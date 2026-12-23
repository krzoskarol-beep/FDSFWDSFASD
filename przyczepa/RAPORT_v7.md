# Przyczepa motocyklowa v7: co było źle i co jest poprawione

> **Jest nowsza, tańsza wersja v8:** [`RAPORT.md`](RAPORT.md). Wersja v7 zostaje jako wariant z rampą na stałe.

Aktualne pliki: [`v7/`](v7/). Poprzednia wersja (v6) ma błędy, przez które **nie dałoby się jej złożyć**,
dlatego nie wycinaj z niej części. Stary raport: [`RAPORT_v6.md`](RAPORT_v6.md).

![v7](obrazy/v7_iso.png)

## 1. Błędy znalezione w v6

| # | Problem | Skutek | v7 |
|---|---|---|---|
| 1 | Oś przesunięto o 150 mm, ale **otwory w podłużnicach R2 zostały w starym miejscu** (półosie, błotniki, usunięta poprzeczka R5-5) | Osi i błotników nie da się przykręcić do ramy wyciętej z plików | ✅ otwory na nowych pozycjach |
| 2 | **Rampa dalej się nie składała.** Stopka zawiasu T3 uderzała w śruby blachy T4 i w siatkę. Kontrola v6 pomijała śruby, stąd „0 kolizji” | Rampy nie da się złożyć do jazdy | ✅ nowy zawias środkowy |
| 3 | Po wycięciu przekładki T4P jedna z dwóch śrub T4 ściskała pustą szczelinę 6 mm | Luźny zawias | ✅ T4 przylega do szyny |
| 4 | **Szyny zewnętrzne rampy wisiały na płaskownikach 50×5** | Stopa kierowcy (100 kg) na skraju rampy trwale wygina płaskownik | ✅ uszy na sworzniu i drugi komplet zawiasu ze stopkami |
| 5 | Dyszel 100×40×4: zakres naprężeń zmęczeniowych 95–114 MPa przy dopuszczalnych ok. 67 MPa | Ryzyko pęknięcia po dłuższej jeździe | ✅ 100×80×4: 42–49 MPa |
| 6 | Połączenie dyszla z poprzeczką osi R4 bez śrub i otworów | Dyszel nie był tam przymocowany | ✅ 5 śrub M12 |
| 7 | Nic nie trzymało podniesionej rampy | Może opaść w czasie jazdy | ✅ 2 sworznie fi12 z zawleczką |
| 8 | Śruby wchodzące w siebie (T3 i szczebel, wkręt podłogi i W5-2) oraz wkręty podłogi w kątownik osi | Nie da się ich włożyć | ✅ przesunięte |
| 9 | Raport liczył ramę jako rury zamknięte 2 mm. W modelu to **ceowniki otwarte 3 mm** | Błędne naprężenia i zalecenia | ✅ obliczenia poprawione |

## 2. Zmiany w częściach

**Rama**
- **R2-P, R2-L:** mocowanie półosi fi13 na X 2041,5 i 2161,5 (Y 247, 301). Błotniki fi11 na X 1953 i 2547 (Y 265, 305).
- **P1 (podłoga):** nowe otwory nad R4 (X 2125). Wkręty brzegowe X 2100 → 2230 i X 1200 → 1290.
- **D1:** rura 100×80×4, L = 1820. Góra i szerokość bez zmian, więc blachy N1, kątowniki K2 i poprzeczki pasują.
- **G1:** ta sama blacha, 40 mm niżej. **D3 (2 szt., nowe):** podkładki z rury 40×40×4, L = 160, między G1 a R2.
- **S1:** nowy kształt z otworem na sworzeń blokady. **S2:** krótsza o 11 mm od strony rampy. Uchwyt tablicy 3 mm dalej.

**Rampa**
- **T4 (4 szt.):** nowy kształt, śruby 115 i 185 mm od osi zawiasu. **T3 (4 szt.):** jeden otwór przesunięty o 12 mm.
- **T3P (4 szt., nowe):** przekładki 6 mm. **T6 (4 szt.):** po jednym uchu na każdą szynę.
- Sworzeń fi20 × 560 zamiast 340, stal min. S355, z zawleczkami. **T8-PZ, T8-LZ (nowe):** tuleje fi30/fi21 × 97.
- Siatka segmentu 2: dwa wycięcia 45×14 mm na przejście stopek.

**Śruby do dokupienia lub zmiany:** W20 → 6× M10×110, W20P/L → 6× M10×70, W21-2100 → 1× M12×140 i 4× M12×35,
drugi komplet śrub zawiasu i uszu T6 (12× M10×70, 2× M16×35), 2 sworznie fi12×100 z zawleczką.

![zawias](obrazy/v7_zawias.png)

## 3. Wyniki kontroli

| Kontrola | v6 | v7 |
|---|---|---|
| Śruby trafiające w pełną blachę | 23 | **0** (331 trzpieni) |
| Śruby wchodzące w siebie | 4 pary | **0** |
| Składanie rampy, z kompletem śrub i siatek (co 1,5°) | 6 kolizji | **0** |
| Podnoszenie rampy względem całej przyczepy (co 1,5°) | 0 | **0** |
| Masa własna | 322 kg | 333 kg |

W v7 kontrola nadal pokazuje 12 „otworów bez śruby”. To otwory na sworzeń rampy i blokadę, tak ma być.

## 4. Obliczenia z Fat Boyem (317 kg)

| Wielkość | v6 | v7 |
|---|---|---|
| Masa przyczepy z motocyklem (DMC 750 kg) | 639 kg | 650 kg |
| Nacisk na hak | 42 kg | 42 kg |
| Naprężenie w dyszlu D1 (×2,5 dynamicznie) | 124 MPa | **53 MPa** |
| Podłużnice R2 za osią (×2,5) | – | 125 MPa (S235: 235) |
| Szyna rampy pod tylnym kołem | 50 MPa | 50 MPa |
| Sworzeń rampy, ucho zewnętrzne | – | 195 MPa (dlatego S355) |

Przyjęte, nie zmierzone: 47,5% masy motocykla na przednim kole. Sprawdź nacisk na hak wagą po złożeniu.
To szacunki belkowe, nie MES. Założenia są w `narzedzia/obliczenia.py`.

### Uwaga: prześwit pod motocyklem

Fat Boy ma 115 mm prześwitu. Na krawędzi rampa/podłoga zostaje:

| Rampa | Prowadzony obok | Z kierowcą (zawieszenie −20 mm) |
|---|---|---|
| **obecna 1,73 m** | 22 mm | **2 mm** |
| 2,0 m | 33 mm | 13 mm |
| 2,2 m | 40 mm | 20 mm |
| 2,5 m | 47 mm | 27 mm |

Na obecnej rampie **nie wjeżdżaj, siedząc na motocyklu**. Wprowadzaj go obok, na silniku, z pomocnikiem.
Jeśli chcesz wjeżdżać, rampa musi mieć co najmniej 2,2 m.

Przy wjeździe zaczep jest podrywany siłą ok. 70 kg, a pusta przyczepa dociska go tylko ok. 18 kg.
**Ładuj wyłącznie z przyczepą podpiętą do auta** albo dodaj tylne podpory.

## 5. Do decyzji i do sprawdzenia przed cięciem

1. Długość rampy (tabela wyżej). Dłuższa będzie cięższa i wyższa po złożeniu. Obecna waży ok. 50 kg.
2. Za motocyklem zostaje ok. 60 mm do złożonej rampy. Zmierz swój egzemplarz, zwłaszcza z akcesoriami.
3. Dyszel i węzeł N1–D1–G1: MES albo ocena konstruktora. Przyczepa wymaga badania technicznego do rejestracji.
4. Otwory w B1 i S3 pod błotniki, lampy obrysowe i trójkąty nie są zamodelowane. Wierć je przy montażu.
5. Tylko D1, D2, S2 i szyny rampy to profile zamknięte. Przed ocynkiem potrzebują otworów odpływowych.

## 6. Odtworzenie

```bash
pip install -r requirements.txt
python3 narzedzia/popraw_v7.py   v6 v7
python3 narzedzia/sruby.py       v7/przyczepa_v7_zlozenie.step v7/przyczepa_v7_zaladunek.glb wyniki/sruby_v7.json
python3 narzedzia/ruch_pelny.py  v7/przyczepa_v7_zaladunek.glb 1.5
python3 narzedzia/kolizje_glb.py v7/przyczepa_v7_transport.glb
python3 narzedzia/analiza.py     v7 v7/przyczepa_v7_zlozenie.step v7/przyczepa_v7_transport.glb wyniki/analiza_v7.json
python3 narzedzia/obliczenia.py  wyniki/analiza_v5.json wyniki/analiza_v6.json wyniki/analiza_v7.json wyniki/obliczenia.json
python3 narzedzia/obrazy_v7.py   v6 v7 obrazy
```
