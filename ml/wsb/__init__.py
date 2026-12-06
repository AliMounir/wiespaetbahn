"""WieSpätBahn: gemeinsamer Code für Datenaufbereitung, Training und (später) den Prognose-Service.

Training und Service nutzen dieselben Funktionen, damit Merkmale beim Training und im Betrieb
garantiert gleich berechnet werden (kein „training/serving skew“).
"""
