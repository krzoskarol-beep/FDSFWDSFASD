# Mapowanie CUSIP → ticker dla 13F Berkshire (hipoteza 8)

Zakres: emitenci z top 20 każdego raportu 13F Berkshire 2013-06-30 … 2026-09-30 (54 raporty). Mapowanie ręczne po CUSIP,
sprawdzone z nazwą spółki w Yahoo (13.12.2026) i z zakresem notowań od 2013. Spółki bez poprawnych notowań są pominięte —
zgodnie ze specyfikacją v6 ich miejsce zostaje w gotówce (to zaniża wynik tam, gdzie spółkę przejęto z premią).

| CUSIP | Emitent w 13F | Ticker | Nazwa w Yahoo |
|---|---|---|---|
| 00287Y109 | ABBVIE INC | ABBV | AbbVie Inc. |
| 02005N100 | ALLY FINL INC | ALLY | Ally Financial Inc. |
| 02079K305 | ALPHABET INC | GOOGL | Alphabet Inc. |
| 02079K107 | ALPHABET INC | GOOG | Alphabet Inc. |
| 023135106 | AMAZON COM INC | AMZN | Amazon.com, Inc. |
| 02376R102 | AMERICAN AIRLS GROUP INC | AAL | American Airlines Group, Inc. |
| 025816109 | AMERICAN EXPRESS CO | AXP | American Express Company |
| G0403H108 | AON PLC | AON | Aon plc |
| 037833100 | APPLE INC | AAPL | Apple Inc. |
| 00206R102 | AT&T INC | T | AT&T Inc. |
| 060505104 | BANK AMER CORP | BAC | Bank of America Corporation |
| 064058100 | BANK OF NEW YORK MELLON CORP | BNY | The Bank of New York Mellon Cor |
| 110122108 | BRISTOL-MYERS SQUIBB CO | BMY | Bristol-Myers Squibb Company |
| 14040H105 | CAPITAL ONE FINL CORP | COF | Capital One Financial Corporati |
| 16117M305 | CHARTER COMMUNICATIONS INC D | CHTR | Charter Communications, Inc. |
| 16119P108 | CHARTER COMMUNICATIONS INC N | CHTR | Charter Communications, Inc. |
| 166764100 | CHEVRON CORP NEW | CVX | Chevron Corporation |
| H1467J104 | CHUBB LIMITED | CB | Chubb Limited |
| 172967424 | CITIGROUP INC | C | Citigroup, Inc. |
| 191216100 | COCA COLA CO | KO | Coca-Cola Company (The) |
| 20825C104 | CONOCOPHILLIPS | COP | ConocoPhillips |
| 21036P108 | CONSTELLATION BRANDS INC | STZ | Constellation Brands, Inc. |
| 22160K105 | COSTCO WHSL CORP NEW | COST | Costco Wholesale Corporation |
| 23918K108 | DAVITA HEALTHCARE PARTNERS I | DVA | DaVita Inc. |
| 244199105 | DEERE & CO | DE | Deere & Company |
| 247361702 | DELTA AIR LINES INC DEL | DAL | Delta Air Lines, Inc. |
| 25754A201 | DOMINOS PIZZA INC | DPZ | Domino's Pizza Inc |
| 30231G102 | EXXON MOBIL CORP | XOM | ExxonMobil Holdings Corporation |
| 37045V100 | GENERAL MTRS CO | GM | General Motors Company |
| 38141G104 | GOLDMAN SACHS GROUP INC | GS | Goldman Sachs Group, Inc. (The) |
| 384637104 | GRAHAM HLDGS CO | GHC | Graham Holdings Company |
| 40434L105 | HP INC | HPQ | HP Inc. |
| 459200101 | INTERNATIONAL BUSINESS MACHS | IBM | International Business Machines |
| 46625H100 | JPMORGAN CHASE & CO | JPM | JP Morgan Chase & Co. |
| 500754106 | KRAFT HEINZ CO | KHC | The Kraft Heinz Company |
| 501044101 | KROGER CO | KR | Kroger Company (The) |
| 526057104 | LENNAR CORP | LEN | Lennar Corporation |
| 526057302 | LENNAR CORP | LEN-B | Lennar Corporation |
| G5480U104 | LIBERTY GLOBAL PLC | LBTYA | Liberty Global Ltd. |
| G5480U120 | LIBERTY GLOBAL PLC | LBTYK | Liberty Global Ltd. |
| 530909308 | LIBERTY LIVE HOLDINGS INC | LLYVK | Liberty Live Holdings, Inc. - S |
| 530909100 | LIBERTY LIVE HOLDINGS INC | LLYVA | Liberty Live Holdings, Inc. - S |
| 55261F104 | M & T BK CORP | MTB | M&T Bank Corporation |
| 57636Q104 | MASTERCARD INC | MA | Mastercard Incorporated |
| 58933Y105 | MERCK & CO. INC | MRK | Merck & Company, Inc. |
| 615369105 | MOODYS CORP | MCO | Moody's Corporation |
| 637071101 | NATIONAL OILWELL VARCO INC | NOV | NOV Inc. |
| 650111107 | NEW YORK TIMES CO MTN BE | NYT | New York Times Company (The) |
| G6683N103 | NU HLDGS LTD | NU | Nu Holdings Ltd. |
| 674599105 | OCCIDENTAL PETE CORP | OXY | Occidental Petroleum Corporatio |
| 68389X105 | ORACLE CORP | ORCL | Oracle Corporation |
| 718546104 | PHILLIPS 66 | PSX | Phillips 66 |
| 742718109 | PROCTER & GAMBLE CO | PG | Procter & Gamble Company (The) |
| 829933100 | SIRIUS XM HOLDINGS INC | SIRI | SiriusXM Holdings Inc. |
| 833445109 | SNOWFLAKE INC | SNOW | Snowflake Inc. |
| 844741108 | SOUTHWEST AIRLS CO | LUV | Southwest Airlines Company |
| 867224107 | SUNCOR ENERGY INC NEW | SU | Suncor Energy  Inc. |
| 874039100 | TAIWAN SEMICONDUCTOR MFG LTD | TSM | Taiwan Semiconductor Manufactur |
| 910047109 | UNITED CONTL HLDGS INC | UAL | United Airlines Holdings, Inc. |
| 91324P102 | UNITEDHEALTH GROUP INC | UNH | UnitedHealth Group Incorporated |
| 902973304 | US BANCORP DEL | USB | U.S. Bancorp |
| 92343E102 | VERISIGN INC | VRSN | VeriSign, Inc. |
| 92343V104 | VERIZON COMMUNICATIONS INC | VZ | Verizon Communications Inc. |
| 92826C839 | VISA INC | V | Visa Inc. |
| 931142103 | WAL MART STORES INC | WMT | Walmart Inc. |
| 939640108 | WASHINGTON POST CO | GHC | Graham Holdings Company |
| 949746101 | WELLS FARGO & CO NEW | WFC | Wells Fargo & Company |

Uwagi do niejednoznacznych:

- 064058100 Bank of New York Mellon: w Yahoo pod tickerem BNY (BK nie ma już notowań); historia od 2013 zgodna.
- 16117M305 i 16119P108 Charter: stary i nowy CUSIP (fuzja z TWC 2016) — ta sama seria CHTR.
- 939640108 Washington Post Co → Graham Holdings (zmiana nazwy 2013) — GHC.
- 829933100 Sirius XM Holdings: nowy CUSIP po połączeniu z Liberty SiriusXM (09.2024); Berkshire ma ją w top 20 od 2024-09-30.
- 02079K305 / 02079K107 Alphabet A i C; 526057104 / 526057302 Lennar A i B — sumowane jako jeden emitent (specyfikacja).

## Pominięte (bez tickera)

- 00507V109 ACTIVISION BLIZZARD INC: ATVI — przejęta przez Microsoft (2023), brak notowań w Yahoo
- 167250109 CHICAGO BRIDGE & IRON CO N V: CBI — przejęta przez McDermott (2018), brak notowań w Yahoo
- 25490A309 DIRECTV: DTV — przejęta przez AT&T (2015), brak notowań w Yahoo
- 531229102 LIBERTY MEDIA CORP DELAWARE: LMCA (stara Liberty Media, przed rekapitalizacją 2016) — brak notowań w Yahoo
- 531229607 LIBERTY MEDIA CORP DELAWARE: LSXMK (Liberty SiriusXM) — połączona z SIRI (2024), brak notowań w Yahoo
- 531229409 LIBERTY MEDIA CORP DELAWARE: LSXMA (Liberty SiriusXM) — połączona z SIRI (2024), brak notowań w Yahoo
- 531229789 LIBERTY MEDIA CORP DEL: LSXMK (Liberty SiriusXM, nowy CUSIP 2023) — połączona z SIRI (2024), brak notowań w Yahoo
- 61166W101 MOSANTO CO NEW: MON — przejęta przez Bayer (2018), brak notowań w Yahoo
- 740189105 PRECISION CASTPARTS CORP: PCP — przejęta przez Berkshire (2016), brak notowań w Yahoo
- 92553P201 VIACOM INC NEW: VIAB — połączona z CBS (2019), brak notowań w Yahoo
- 903293405 U S G CORP: USG — przejęta przez Knauf (2019); ticker USG w Yahoo to dziś inny fundusz — nie mapujemy (błędne dane)
- 92556H206 PARAMOUNT GLOBAL: PARA (Paramount Global) — ticker PARA w Yahoo to dziś inna spółka, PSKY ma notowania dopiero od 2025 — nie mapujemy
- T19377109 BENDING SPOONS SPA: Bending Spoons — brak notowań w Yahoo (tylko raport 2026-09-30)
