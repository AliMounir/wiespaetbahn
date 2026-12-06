# Modellbewertung (automatisch erzeugt am 06.12.2026)

Training 2024-08–2026-07 (5,009,418 Ankünfte) · Validierung 2026-08–2026-09 (495,561) · **Test 2026-10–2026-11 (472,875)**. Beste Runde 121, Temperatur 1.030. Kleiner ist besser, außer bei accuracy.

## Test: alle Verfahren
| Verfahren | log_loss | rps | brier_ueber_15 | brier_ausfall | ece_puenktlich | accuracy |
|---|---|---|---|---|---|---|
| A: „Der Fahrplan stimmt“ | 17.2012 | 0.2150 | 0.2445 | 0.0438 | 0.4980 | 0.5020 |
| Netz-Durchschnitt (letzte 28 Tage) | 1.4022 | 0.1423 | 0.1852 | 0.0420 | 0.0298 | 0.5020 |
| B: Historie dieses Zugs (91 Tage, α=10) | 1.3068 | 0.1281 | 0.1618 | 0.0425 | 0.0319 | 0.5084 |
| LightGBM (kalibriert) | 1.2660 | 0.1234 | 0.1562 | 0.0413 | 0.0365 | 0.5168 |

## Test: Modell gegen Baseline B nach Segment (RPS)
| Segment | Ankünfte | RPS Historie | RPS Modell | Verbesserung |
|---|---|---|---|---|
| früh (5–9 Uhr) | 78,028 | 0.1095 | 0.1051 | 4.0 % |
| tagsüber (9–16) | 187,993 | 0.1244 | 0.1199 | 3.7 % |
| abends (16–21) | 134,345 | 0.1363 | 0.1309 | 3.9 % |
| spät (21–5) | 72,509 | 0.1428 | 0.1382 | 3.2 % |
| ICE | 338,427 | 0.1282 | 0.1236 | 3.6 % |
| IC | 91,566 | 0.1287 | 0.1221 | 5.1 % |
| andere (EC, RJ, NJ, TGV …) | 42,882 | 0.1264 | 0.1243 | 1.6 % |
| mit eigener Zughistorie | 449,827 | 0.1265 | 0.1222 | 3.4 % |
| ohne eigene Zughistorie (neu/umbenannt) | 23,048 | 0.1598 | 0.1455 | 9.0 % |
| große Bahnhöfe | 227,428 | 0.1283 | 0.1243 | 3.1 % |
| kleinere Bahnhöfe | 245,447 | 0.1280 | 0.1225 | 4.3 % |

## Kalibrierung von P(pünktlich) im Test
| bereich | n | vorhergesagt | eingetreten |
|---|---|---|---|
| 0.0–0.1 | 6769 | 0.082 | 0.078 |
| 0.1–0.2 | 46710 | 0.156 | 0.164 |
| 0.2–0.3 | 68018 | 0.252 | 0.289 |
| 0.3–0.4 | 72212 | 0.35 | 0.404 |
| 0.4–0.5 | 71893 | 0.45 | 0.495 |
| 0.5–0.6 | 69583 | 0.549 | 0.595 |
| 0.6–0.7 | 61590 | 0.649 | 0.682 |
| 0.7–0.8 | 48991 | 0.747 | 0.775 |
| 0.8–0.9 | 25716 | 0.841 | 0.86 |
| 0.9–1.0 | 1393 | 0.911 | 0.946 |

## Wichtigste Merkmale (Anteil am Gain)
| Merkmal | Anteil |
|---|---|
| zug_halt_91_mean_delay | 25.1 % |
| eva | 16.5 % |
| zug_halt_28_mean_delay | 5.1 % |
| fenster_91_mean_delay | 4.4 % |
| run_minutes | 4.2 % |
| zug_halt_91_p1 | 3.3 % |
| zug_halt_91_p5 | 2.7 % |
| zug_halt_91_p3 | 2.2 % |
| netz_91_p5 | 2.0 % |
| hour | 1.9 % |
| zug_halt_91_p2 | 1.9 % |
| stop_num | 1.8 % |
| is_weekend | 1.7 % |
| netz_28_n | 1.3 % |
| zug_halt_91_n | 1.1 % |

## Beispiel: ICE 615 → München Hbf, 60 Fahrten im Test
| Klasse | Modell (Mittel) | Historie (Mittel) | eingetreten |
|---|---|---|---|
| pünktlich (<6) | 0.253 | 0.287 | 0.467 |
| 6–15 | 0.154 | 0.16 | 0.167 |
| 16–30 | 0.182 | 0.163 | 0.133 |
| 31–60 | 0.245 | 0.224 | 0.15 |
| >60 | 0.141 | 0.14 | 0.067 |
| fällt aus | 0.025 | 0.026 | 0.017 |
