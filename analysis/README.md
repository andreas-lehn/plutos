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
| `kairos_entries.py DBN OUT_CSV` | jeder mögliche Einstieg mit den Einstiegsbedingungen und dem Nachziehen des aktuellen Kairos; mit `run_with.py` z. B. verschiedene `TRAILING_STOP_ATR` vergleichen |
| `early_stop.py DBN OUT_CSV` | jeder mögliche Einstieg zweimal: Kairos wie er ist und mit vollem Anfangsrisiko, bis der Kurs im Gewinn ist. Zeigt, ob der Trailing-Stop direkt nach dem Einstieg fälschlich ausstoppt |
| `regressor.py DBN_DIR` | Classifier (Gewinn/Risiko > 1) gegen Regressoren, die das Verhältnis selbst schätzen: Netto-Ergebnis der am besten bewerteten Einstiege auf unbekannten Tagen. Rechnet mit den Features und Labels von `hephaistos prepare` |
| `data_cost.py [START END]` | fragt bei Databento ab, was TBBO, Trades und 1-Sekunden-Kerzen für einen Zeitraum kosten; kauft und lädt nichts |

## Ergebnisse vom 18.12.2026 (44 Tage, Stand des PositionManager bei Commit be479b2)

- Ohne Modell bei jeder Gelegenheit einsteigen: 12 s **−359**/Tag netto, 60 s **−13**/Tag.
- Hellseher (nur Einstiege mit Ergebnis ≥ 50): mehrere Tausend Ticks/Tag. Der PositionManager ist nicht der Engpass.
- Das Ergebnis-Label ist von selbst unabhängig von ATR und Tageszeit.
- Kurs-, Orderflow- und Volumenprofil-Merkmale ändern die Trefferquote, das mittlere Ergebnis bleibt aber bei etwa 0, auf 12 s wie auf 60 s.
- Ein XGBoost über alle Merkmale zeigt auf den Testtagen keinen stabilen Vorteil.
- Vorsicht am Tag des Kontraktwechsels: Das Profil der Vorsession stammt dann aus dem anderen Kontrakt (`model_test.py` blendet es dort aus).

## Ergebnisse vom 19.12.2026 (44 Tage, Kairos mit Trailing-Stop)

- `kairos_entries.py` mit `TRAILING_STOP_ATR` 1,0 bis 3,0 gegen die alte Anpassung (Faktor 0,5, Mindestabstand 1,5 ATR):
  über alle Einstiege kaum Unterschied (etwa −3,1 netto/Einstieg). Bei Einstiegen, die die ersten 5 Kerzen überstehen,
  ist der engere Trailing-Stop besser (1,5 ATR: 9,7 statt 9,2 netto/Einstieg). Gewählt: 1,5 ATR.
- `early_stop.py`: Bei 9,5 % der Einstiege zieht der Trailing-Stop schon in der ersten Kerze nach (Anfangsrisiko > 1,5 ATR).
  Fälschlich ausgestoppt werden nur 0,16 %, im Ergebnis neutral. Bei kleinerem `TRAILING_STOP_ATR` erneut prüfen.

## Ergebnisse vom 20.12.2026 (44 Tage, Label Gewinn/Risiko > 1, 13 Features)

- `regressor.py`: Weder der Classifier noch ein Regressor findet mit den heutigen Features Einstiege mit Gewinn.
  Bei den besten 5 % liegen alle Varianten zwischen −1,9 und −3,3 netto/Einstieg, ohne Modell sind es −3,5 (Long) und −2,7 (Short).
- Das Verhältnis hat wenige große Ausreißer: Die besten 5 % der Einstiege bringen 53 % aller Gewinne.
  Ein Regressor braucht deshalb eine Kappung oder den absoluten Fehler.
- Wiederholen, sobald ein neues Feature einen Vorteil zeigt.
