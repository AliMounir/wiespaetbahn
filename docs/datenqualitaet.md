# Datenqualität (Phase 0)

**Stand:** 06.12.2026 · **Geprüft:** `data-2025-10.parquet` (alte Abdeckung, nur große Bahnhöfe) und `data-2026-11.parquet` (neue Abdeckung, alle Bahnhöfe) aus [piebro/deutsche-bahn-data](https://huggingface.co/datasets/piebro/deutsche-bahn-data) (CC BY 4.0)
**Reproduzieren:** `uv run python -I ml/phase0_datencheck.py data/raw/data-2025-10.parquet data/raw/data-2026-11.parquet`

## Ergebnis: GO ✅

Die Daten tragen die Idee. Die Pünktlichkeit im Datensatz liegt nah an der offiziellen DB-Statistik und folgt demselben Trend. Für den Beispielzug Stuttgart → München gibt es pro Monat 20 bis 30 Fahrten je Zug. Der Fernverkehr ist nach dem Filtern nur ~7–8 MB pro Monat groß. Es gibt fünf Fallstricke, die wir in Phase 1 abfangen müssen (Abschnitt „Konsequenzen“). Keiner davon blockiert das Projekt.

## 1. Umfang

| | Okt. 2025 | Nov. 2026 |
|---|---|---|
| Halte gesamt (alle Zugarten) | 2.018.378 | 14.423.067 |
| davon Fernverkehr* | 213.200 (10,6 %) | 254.879 (1,8 %) |
| Fernverkehrs-Fahrten (Zug an einem Tag) | 30.648 | 29.475 |
| Bahnhöfe mit Fernverkehr | 98 | 339 |
| Dateigröße roh → nur Fernverkehr | 61 MB → 6,7 MB | 348 MB → 7,8 MB |

\* Fernverkehr = ICE, IC, EC, ECE, RJ, RJX, NJ, EN, TGV.

**Hochrechnung:** 29 Monate Fernverkehr ≈ **200–230 MB**. Das passt locker auf den Laptop und in einen Container. Der Rohdownload ist aber 5,64 GB groß. Wir verarbeiten deshalb Monat für Monat und löschen die Rohdatei danach.

## 2. Was die Spalten wirklich bedeuten

| Befund | Beleg | Folge |
|---|---|---|
| `delay_in_min` ist die **Abfahrts**verspätung, nur ohne Abfahrt (Endhalt) die Ankunftsverspätung | stimmt in 100 % der Zeilen mit `coalesce(dep_delay, arr_delay)` überein | Ankunftsverspätung selbst rechnen: `arrival_change_time − arrival_planned_time` |
| `train_line_ride_id` ist ein **wiederkehrendes Zugmuster**, keine einzelne Fahrt | dieselbe ID über viele Tage | Fahrt-Schlüssel = `id` ohne das letzte Segment (`<ride>-<YYMMDDHHmm>`) |
| `change_time` ist **nie leer**, wenn es eine Planzeit gibt | 0,0 % leer | „Keine Meldung“ steht vermutlich als Ist = Soll (0 Min.) drin → siehe Abschnitt 4 |
| Ausfälle | 4,2 % (Okt. 2025) bzw. 4,1 % (Nov. 2026) der Halte | eigene Klasse „fällt aus“ |
| `has_plan_record = false` | 5,5 % bzw. 8,6 % der Halte, fast nur ICE, deutlich unpünktlicher (42 % statt 54 %) | vermutlich Zusatz- und Entlastungszüge (z. B. einmalige ICE 28xx). Behalten, als Merkmal nutzen |

Eine einzelne Fahrt verfolgt (ICE 616 Stuttgart → Hamburg-Altona): Die Halte sind korrekt nach `train_line_station_num` sortiert, und die Verspätung baut sich von Halt zu Halt plausibel auf.

## 3. Plausibilität gegen die offizielle DB-Statistik

Ankunft unter 6 Min. an allen Unterwegs- und Endhalten, ohne Ausfälle:

| Monat | **Unser Wert** | **DB offiziell** (Fernverkehr) | Abstand |
|---|---|---|---|
| Okt. 2025 | 45,9 % | 51,5 % | −5,6 Pp. |
| Nov. 2026 | 52,4 % | 55,0 % (vorläufig) | −2,6 Pp. |

Quelle der DB-Werte: [deutschebahn.com, Pünktlichkeitswerte](https://www.deutschebahn.com/de/konzern/im_blick/puenktlichkeit-6878476), abgerufen am 06.12.2026. Definition der DB: Anteil der Halte, an denen die Ankunft höchstens 5:59 Min. nach Plan liegt. Ob die DB Ausfälle mitzählt, steht dort nicht.

**Warum wir etwas darunter liegen:**
- **Große Bahnhöfe sind unpünktlicher.** In beiden Monaten liegen Bahnhöfe mit > 2.000 Fernverkehrs-Ankünften rund 5 Pp. unter den kleinen (Okt. 2025: 44,5 % gegen 49,0 %; Nov. 2026: 49,7 % gegen 55,6 %). Die alte Datei enthält **nur** große Bahnhöfe. Deshalb ist der Abstand im Oktober 2025 größer.
- **Unser Fernverkehr enthält fremde Züge** (ÖBB-Nightjet 40 %, TGV, Railjet). Die DB zählt nur DB Fernverkehr.

**Bewertung:** Unsere Werte liegen in derselben Größenordnung wie die offiziellen und folgen demselben Trend (Oktober 2025 schlechter als November 2026). ✅

## 4. Der wichtigste Fallstrick: Ist „0 Minuten“ echt?

| | Okt. 2025 | Nov. 2026 |
|---|---|---|
| Ankünfte mit **exakt 0 Min.** | 7,8 % | **16,9 %** |
| Verhältnis 0 Min. zu 1 Min. | 14.076 / 11.991 = 1,2× | 37.365 / 17.130 = **2,2×** |
| nur große Bahnhöfe, exakt 0 Min. | 7,5 % | 15,9 % |
| Fahrten (≥ 3 Halte), bei denen **jeder** Halt 0 Min. hat (ohne Ausfall) | 23 (0,1 %) | 402 (1,5 %) |

Im November 2026 gibt es eine deutliche Spitze bei genau 0 Minuten. Es liegt nicht an den neuen, kleinen Bahnhöfen, denn auch die großen haben sich verdoppelt. Wahrscheinlich hat sich ab 11/2025, als der Datensatz auf alle Bahnhöfe erweitert wurde, die Datensammlung geändert. Ein Teil der Halte ohne Echtzeitmeldung landet dann als „0 Min.“ im Datensatz.

**Warum das trotzdem kein Showstopper ist:**
1. Unsere Klasse „pünktlich“ umfasst ohnehin alles unter 6 Minuten. Ob ein Zug 0 oder 3 Minuten zu spät war, ändert die Klasse nicht.
2. **Worst-Case-Rechnung:** Der Überschuss bei 0 Min. beträgt höchstens ~7–8 % der Ankünfte. Wären das alles in Wahrheit verspätete Züge, läge unsere Pünktlichkeit bei ~45 % statt 52,4 %. Wir liegen aber schon **unter** dem offiziellen Wert (55,0 %). Die Nullen können also nicht in großem Stil echte Verspätungen verstecken.
3. Fahrten, bei denen **jeder** Halt 0 Min. hat, sind fast sicher „keine Daten“. Es sind nur 1,5 %, und wir nehmen sie aus dem Training.

Echte frühe Ankünfte sind plausibel: Mehr als 5 Min. zu früh kommen nur 1,2 % bzw. 0,8 % der Ankünfte. Erwartungsgemäß am häufigsten früh sind Leipzig, Erfurt und Halle (25–28 %), alle an der Schnellfahrstrecke Berlin–München.

## 5. Lücken

| Monat | Auffällige Stunden (< 50 % des üblichen Volumens) |
|---|---|
| Okt. 2025 | keine (nur der Monatsanfang, siehe unten) |
| Nov. 2026 | 02.11. 14 Uhr (15 %) · 23.11. 16–17 Uhr (12 %) · 30.11. 17–20 Uhr (6–11 %), zusammen **7 Stunden** |

- In diesen Stunden **fehlen die Zeilen** (Ausfall des Sammlers). Sie stehen nicht mit 0 Min. drin. Das ist gut: Fehlendes wird nicht als pünktlich gezählt.
- **Monatsgrenze:** Jede Datei beginnt schon am Vorabend gegen 22 Uhr. Beim Zusammenführen mehrerer Monate deshalb nach `id` deduplizieren.

## 6. Dein Beispiel: Fernzüge Stuttgart Hbf → München Hbf ab 19 Uhr

Den „IC 671 um 22:00“ gibt es nicht. Das Gegenstück ist **ICE 615 um 22:17**.

| Zug | Abfahrt (Nov. 2026) | Fahrten | Pünktlich | Median | 90 % kommen spätestens nach | Zum Vergleich Okt. 2025: pünktlich / Median |
|---|---|---|---|---|---|---|
| ICE 691 | 19:17 | 29 | 34 % | 11 Min. | 78 Min. | 6 % / 43 Min. |
| TGV 9577 | 19:20 | 20 | 45 % | 8,5 Min. | 33 Min. | 0 % / 28 Min. |
| ICE 1013 | 19:43 | 22 | 55 % | 4 Min. | 41 Min. | 29 % / 18 Min. (damals 19:28) |
| ICE 1097 | 19:58 | 21 | 52 % | 4 Min. | 27 Min. | (damals ICE 1099: 33 % / 22 Min.) |
| ICE 613 | 20:17 | 29 | 34 % | 13 Min. | 51 Min. | 10 % / 37 Min. |
| ICE 693 | 21:17 | 28 | 25 % | 25,5 Min. | 51 Min. | **0 % / 46 Min.** |
| ICE 1015 | 21:43 | 26 | 50 % | 7 Min. | 40 Min. | 27 % / 14 Min. (damals 21:28) |
| **ICE 615** | **22:17** | 29 | 52 % | 5 Min. | 33 Min. | 27 % / 27 Min. (damals 22:45) |

Was die Tabelle zeigt:
- **Genug Historie:** 20–30 Fahrten pro Zug und Monat, also ~250–350 pro Jahr.
- **Fahrplanwechsel verschieben alles:** ICE 615 fuhr im Oktober 2025 um 22:45, heute um 22:17. Aus ICE 1099 wurde ICE 1097. Der nächste Wechsel ist am **13.12.2026**, also bevor die Website live geht.
- **Starke Schwankungen je Strecke:** Im Oktober 2025 war die Strecke deutlich schlechter (ICE 693: null pünktliche Ankünfte in 26 Fahrten). Woran das lag (Baustelle? Störung?), steht nicht in den Daten.
- Nebenbei bestes Material für die Textbank.

## Konsequenzen für Phase 1 (ML)

1. **Zielgröße selbst berechnen** aus `arrival_change_time − arrival_planned_time`, nicht aus `delay_in_min`.
2. **Fahrt-Schlüssel** = `id` ohne Halt-Index. Beim Zusammenführen von Monaten nach `id` deduplizieren.
3. **Bereinigen:** Fahrten mit lauter Nullen (ohne Ausfall) und die Stunden mit Sammler-Ausfall aus dem Training nehmen. Den Anteil „exakt 0 Min.“ pro Monat als Drift-Kennzahl mitloggen.
4. **Zwei Datenphasen:** Bis 10/2025 gibt es nur große Bahnhöfe, ab 11/2025 alle. Das Merkmal „Datenphase“ aufnehmen oder Strecken zwischen kleinen Bahnhöfen nur ab 11/2025 trainieren.
5. **Fahrplanwechsel:** Historie nicht nur über die Zugnummer suchen, sondern auch über **Strecke + Zeitfenster (±30 Min.) + Zugart**. Nach dem 13.12.2026 haben viele Züge neue Nummern ohne eigene Historie. Dann springt die Historie der Strecke und des Zeitfensters ein.
6. **Zeitlicher Split anpassen** (die Daten reichen jetzt bis 11/2026): trainieren 07/2024–07/2026, validieren 08–09/2026, testen 10–11/2026.
7. **Gewichtung nach Aktualität:** Die Strecken schwanken stark von Monat zu Monat. Rollierende 7- und 28-Tage-Merkmale sind wichtiger als Langzeitmittel. Baseline B („die letzten Fahrten dieses Zugs“) wird ein harter Gegner. Gut so.

**Nächster Schritt:** Alle 29 Monate laden (5,64 GB, monatsweise filtern und Rohdateien löschen), Trainingstabelle bauen, Baselines und LightGBM.
