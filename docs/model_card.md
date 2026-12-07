# Model Card: WieSpätBahn-Verspätungsorakel

**Version:** 0.1 (06.12.2026) · **Typ:** LightGBM, Mehrklassen-Klassifikation mit Temperatur-Kalibrierung · **Code:** `ml/`

## Zweck
Sagt für eine **geplante Ankunft eines Fernzugs an einem Halt** voraus, mit welcher Wahrscheinlichkeit sie in jede dieser Klassen fällt:

`pünktlich (<6 Min.) · 6–15 · 16–30 · 31–60 · >60 · fällt aus`

Die Prognose entsteht **vorab** (am Vortag oder Tag der Fahrt, bevor der Zug losfährt). Live-Informationen über den Zug gehen nicht ein.

**Gedacht für:** Unterhaltung und als ehrliche Einschätzung „wie riskant ist dieser Zug normalerweise“.
**Nicht gedacht für:** Reiseplanung mit Anschlussgarantie, Entschädigungsfragen, irgendetwas mit echten Konsequenzen.

## Daten
- **Quelle:** [piebro/deutsche-bahn-data](https://huggingface.co/datasets/piebro/deutsche-bahn-data), CC BY 4.0, Ursprung: DB-Timetables-API. 29 Monate (07/2024–11/2026).
- **Filter:** nur Fernverkehr (ICE, IC, EC, ECE, RJ, RJX, NJ, EN, TGV), nur Halte mit geplanter Ankunft.
- **Bereinigung:**
  - Fahrten, bei denen jeder Halt exakt 0 Minuten hat (vermutlich keine Echtzeitdaten), sind entfernt.
  - Stunden, in denen der Datensammler ausgefallen ist, sind entfernt.
  - Halte an Monatsgrenzen sind dedupliziert.
  - Details in [datenqualitaet.md](datenqualitaet.md).
- **Abdeckung:** Bis 10/2025 nur die ~100 größten Bahnhöfe, ab 11/2025 alle.

## Merkmale
Alle Historien-Merkmale stammen nur aus **abgeschlossenen Vormonaten**, also vor dem 1. des Monats der Fahrt. Der Datensatz erscheint monatlich, deshalb ist das im Betrieb genauso. Ein Zug am 30. sieht dadurch eine bis zu 30 Tage alte Historie.

| Gruppe | Merkmale |
|---|---|
| Zug und Halt | Zugart, Bahnhof (kategorial), Position des Halts auf der Route, Anzahl Halte, Minuten seit Fahrtbeginn |
| Kalender | Stunde, Wochentag, Monat, Wochenende, Anzahl Bundesländer mit Feiertag (heute, morgen, gestern) |
| Historie, 28 und 91 Tage | Anzahl, Klassenanteile, mittlere Verspätung für: **diesen Zug an diesem Halt**, **gleiches Zeitfenster** (Halt + Richtung + Stunde), **diesen Zug insgesamt**, **diesen Bahnhof**, **das ganze Netz** |
| Datenphase | ob die alte (große Bahnhöfe) oder neue Abdeckung (alle Bahnhöfe) gilt |

Die Merkmale „Zeitfenster“ und „Bahnhof“ sind der Plan B für den Fahrplanwechsel: Bekommt ein Zug eine neue Nummer, fehlt seine eigene Historie, aber die Historie seiner Strecke zur gleichen Uhrzeit bleibt.

## Bewertung
**Zeitlicher Split, kein Zufallssplit:**

| Abschnitt | Monate | Ankünfte |
|---|---|---|
| Training | 08/2024–07/2026 | 5,0 Mio. |
| Validierung | 08–09/2026 | 0,50 Mio. (für Early Stopping und Temperatur-Kalibrierung) |
| **Test** | **10–11/2026** | **472.875**, vorher nie angefasst |

Vollständige, automatisch erzeugte Tabellen: [`ml/reports/bewertung.md`](../ml/reports/bewertung.md).

| Verfahren | RPS ↓ | Log-Loss ↓ | Brier „> 15 Min.“ ↓ | Brier „fällt aus“ ↓ | Trefferquote ↑ |
|---|---|---|---|---|---|
| A: „Der Fahrplan stimmt“ | 0,2150 | 17,2 | 0,2445 | 0,0438 | 50,2 % |
| Netz-Durchschnitt (28 Tage) | 0,1423 | 1,402 | 0,1852 | 0,0420 | 50,2 % |
| **B: Historie dieses Zugs an diesem Halt** (91 Tage, geglättet) | 0,1281 | 1,307 | 0,1618 | 0,0425 | 50,8 % |
| **LightGBM, kalibriert** | **0,1234** | **1,266** | **0,1562** | **0,0413** | **51,7 %** |

**Was die Zahlen sagen:**
- **Das Modell schlägt den ehrlichen Gegner, aber knapp.** Gegenüber der Historie des Zugs ist der RPS um 3,7 % besser, der Log-Loss um 3,1 % und der Brier-Score für „> 15 Min.“ um 3,5 %. Gegenüber „Der Fahrplan stimmt“ ist der RPS 43 % besser. Bei einer Vorab-Prognose ohne Live-Daten ist ein kleiner Vorsprung realistisch.
- **Am stärksten ist das Modell genau da, wo es gebraucht wird.** Bei Zügen ohne eigene Historie (neue oder umbenannte Züge) ist es 9,0 % besser als die Baseline. Das ist der Fall nach dem Fahrplanwechsel. Bei IC sind es 5,1 %, abends 3,9 %, bei fremden Bahnen nur 1,6 %.
- **Die Trefferquote ist fast wertlos.** „Pünktlich“ ist fast immer die wahrscheinlichste Klasse, daher landet die Trefferquote kaum über 50 %. Der Nutzen liegt in der Verteilung („mit 30 % mehr als 15 Min.“), nicht in einer einzelnen Klasse. Das ist auch der Grund für RPS und Brier als Hauptmaße.
- **Kalibrierung: Das Orakel ist zu pessimistisch.** Sagt es 35 % „pünktlich“ voraus, waren es im Test 40 %. Der Grund ist eine echte Verschiebung: Oktober und November 2026 waren deutlich pünktlicher (50,7 % bzw. 49,7 % aller Ankünfte inkl. Ausfälle) als die Sommermonate davor (45–46 %), aus denen die Historie stammt. Die Historie hinkt also hinterher. Gegenmittel:
  - monatliches Neutrainieren (schon geplant)
  - in Phase 2 eine frischere Historie aus den täglichen Rohdaten
  - mit mehr Jahren an Daten: Saisonmerkmale
- **Wichtigste Merkmale** (Anteil am Gain):
  - mittlere Verspätung dieses Zugs an diesem Halt in den letzten 91 Tagen: 25 %
  - der Bahnhof: 17 %
  - dieselbe Größe über 28 Tage: 5 %
  - das Zeitfenster: 4 %
  - die Minuten seit Fahrtbeginn: 4 %

**Beispiel ICE 615 → München Hbf (60 Fahrten im Test):** Im Schnitt sagte das Modell 25 % „pünktlich“ voraus, die reine Historie 29 %. Tatsächlich waren es 47 %. Der Zug war im Sommer deutlich schlechter. Kurz gesagt: Das Orakel ist Pessimist, und meistens hat es damit recht, nur diesmal nicht.

**Betrieb:** Das Training dauert auf einem 4-Kern-Laptop ~4 Minuten (Early Stopping bei Runde 121). Das Modell ist 5,8 MB groß und passt bequem in den Container.

## Grenzen und bekannte Schwächen
- **Keine Ursachen in den Daten:** Baustellen, Streiks, Wetter und Großstörungen kennt das Modell nicht, außer indirekt über die jüngste Historie. Eine neue Baustelle merkt es erst einen Monat später.
- **Bis zu 30 Tage alte Historie:** Folgt aus dem monatlichen Datensatz. Phase 2 kann tägliche Rohdaten nutzen (`raw_data/` im selben Datensatz wird täglich aktualisiert).
- **„0 Minuten“ ist seit 11/2025 überrepräsentiert** (siehe [datenqualitaet.md](datenqualitaet.md), Abschnitt 4). Die Klasse „pünktlich“ ist davon kaum betroffen, die mittlere Verspätung als Merkmal schon leicht.
- **Fahrplanwechsel 13.12.2026:** Neue Zugnummern haben keine eigene Historie. Wie gut das Modell dann ist, zeigt das Segment „ohne eigene Zughistorie“ in der Bewertung.
- **Ausfälle:** Die Klasse „fällt aus“ zählt Ausfälle am Halt, auch Teilausfälle. Ob ein Ersatzzug fuhr, bleibt unberücksichtigt.
- **Fremde Bahnen:** ÖBB, SNCF und SBB sind enthalten, ihre Daten stammen aber nur von deutschen Bahnhöfen.

## Reproduzieren
```bash
uv sync
uv run python -I ml/fetch_data.py       # 29 Monate laden (5,6 GB Download, danach ~205 MB)
uv run python -I ml/build_features.py   # Trainingstabelle (~6 Mio. Zeilen, ~30 s)
uv run python -I ml/train.py            # Baselines + LightGBM + Bewertung → ml/reports/
```
**macOS-Hinweis:** LightGBM braucht `libomp`. Normalerweise kommt sie über `brew install libomp`. Ohne Homebrew-Schreibrechte reicht es, die von scikit-learn mitgelieferte Bibliothek neben das Projekt-Python zu kopieren:
`cp .venv/lib/python3.12/site-packages/sklearn/.dylibs/libomp.dylib ~/.local/share/uv/python/cpython-3.12.*/lib/`
Nur das Training braucht LightGBM. Die API wertet das gespeicherte Textmodell mit `ml/wsb/trees.py` aus (reines Python/NumPy, identisch zu LightGBM bis auf 1e-12, geprüft in `tests/test_trees.py`).
