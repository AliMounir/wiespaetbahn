# ADR 0001: Historien-Merkmale nur aus abgeschlossenen Vormonaten

**Status:** angenommen · 06.12.2026

**Kontext:** Der Datensatz erscheint einmal im Monat. Mit rollierenden „letzte 7 Tage“-Merkmalen sähe das Modell beim Training frischere Daten als im Betrieb. Die Bewertung wäre dann zu gut (Leakage gegenüber der Realität).

**Entscheidung:** Für eine Fahrt im Monat M stammen alle Historien-Merkmale aus Daten **vor dem 1. von M**, über Fenster von 28 und 91 Tagen. Der Monat einer Fahrt richtet sich nach ihrem **Starttag**. So sieht eine Fahrt über Mitternacht am Monatsersten nie ihre eigenen früheren Halte.

**Folgen:**
- Die Bewertung entspricht dem Betrieb.
- Die Historie ist bis zu 30 Tage alt. Wird die Bahn gerade pünktlicher, ist das Modell zu pessimistisch (gemessen im Test 10–11/2026, siehe Model Card).
- Ausweg für später: tägliche Rohdaten (`raw_data/` im selben Datensatz) für eine frischere Historie.
