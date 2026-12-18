# Analyse: Lohnt sich ein Einstieg?

Diese Skripte prüfen Ideen für Einstiege, **bevor** ein Modell trainiert wird.
Grundgedanke: An jeder Kerze, an der der PositionManager einsteigen *dürfte*, wird der Trade
mit dem echten PositionManager durchgespielt. Das Ergebnis in Ticks ist das Label.
Gegen dieses Label werden Merkmale getestet.

**Maßstab ist das mittlere Ergebnis pro Trade nach Gebühren (4 Ticks), nicht die Trefferquote.**
Viele Merkmale erhöhen die Trefferquote, ohne dass das mittlere Ergebnis steigt.

Alle Skripte laufen aus dem Projektordner mit `uv run python -I analysis/<skript>.py ...`.
Die Ergebnisse gehören nach `../data/analysis/...`, also außerhalb des Repos.

## Alles auf einmal

```sh
analysis/run_all.sh ../data/analysis/c12                              # 12-s-Kerzen, Config wie sie ist
analysis/run_all.sh ../data/analysis/c60 CANDLE_SIZE=60 RISK=100      # andere Kerzengröße
```

Das dauert etwa 6 Minuten für 44 Tage. Es erzeugt die Tabellen pro Tag, `all_entries.csv`
und eine Übersicht (Verteilung, Hellseher-Obergrenze, Verteilung nach Stunde und ATR).

## Tabellen pro Tag

| Skript | Inhalt | Ordner |
|---|---|---|
| `entries.py` | jeder mögliche Einstieg (Kerze, Seite) mit Ergebnis, Dauer und Art des Ausstiegs | `out/` |
| `situation.py` | Kursmerkmale: Momentum, EMA, Swing-Struktur, Range, Squeeze, Kerze | `sit/` |
| `orderflow.py` | Kauf- und Verkaufsvolumen der Aggressoren pro Kerze (Feld `side` der Trades) | `flow/` |
| `profile.py` | Volumenprofil: POC, Knoten voraus/dahinter, Dichte; laufende Session und Vorsession | `prof/` |

Alle Preis-Merkmale sind durch die ATR geteilt und in Handelsrichtung gedreht (positiv = in Richtung des Trades).

## Auswertungen

| Skript | Frage |
|---|---|
| `analyze.py OUT_DIR/out` | Wie viele mögliche Einstiege gibt es, wie verteilen sich die Ergebnisse, was holt ein Hellseher? Schreibt `all_entries.csv`. |
| `starts.py DIR` | Was kennzeichnet den Start eines lohnenden Trends? |
| `quintiles.py DIR` | Trefferquote und mittleres Ergebnis je Fünftel der Kursmerkmale |
| `flow_analyze.py DIR` | dasselbe für den Orderflow |
| `prof_analyze.py DIR` | dasselbe für das Volumenprofil |
| `model_test.py DIR` | XGBoost über alle Merkmale: Training auf training, Schwelle auf eval, Ergebnis auf test |

`DIR` ist der Ausgabeordner von `run_all.sh`.

## Werkzeuge

| Skript | Zweck |
|---|---|
| `run_with.py KEY=VALUE ... SKRIPT ARGS` | ein Skript mit geänderter Config ausführen (z. B. `CANDLE_SIZE=60`) |
| `signal_log.py [KEY=VALUE ...] DBN CHART LOG` | `hephaistos sim` mit geänderter Config; protokolliert für jede Signalkerze, warum (nicht) eingestiegen wurde |
| `trail_replay.py CHART_DIR close\|extreme` | Nachziehen des Stops mit verschiedenen Mindestabständen nachspielen (Logik ist eine Kopie eines älteren Stands) |

## Ergebnisse vom 18.12.2026 (44 Tage, Stand des PositionManager bei Commit be479b2)

- Ohne Modell bei jeder Gelegenheit einsteigen: 12 s **−359**/Tag netto, 60 s **−13**/Tag.
- Hellseher (nur Einstiege mit Ergebnis ≥ 50): mehrere Tausend Ticks/Tag. Der PositionManager ist nicht der Engpass.
- Das Ergebnis-Label ist von selbst unabhängig von ATR und Tageszeit.
- Kurs-, Orderflow- und Volumenprofil-Merkmale ändern die Trefferquote, das mittlere Ergebnis bleibt aber bei etwa 0, auf 12 s wie auf 60 s.
- Ein XGBoost über alle Merkmale zeigt auf den Testtagen keinen stabilen Vorteil.
- Vorsicht am Tag des Kontraktwechsels: Das Profil der Vorsession stammt dann aus dem anderen Kontrakt (`model_test.py` blendet es dort aus).
