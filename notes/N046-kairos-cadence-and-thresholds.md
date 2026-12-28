Takt und Schwellen von Kairos: 12 s schlägt 36 s, feiner bringt nichts mehr
===========================================================================

Frage: Welcher Basistakt ist für Kairos der richtige
und lassen sich seine Schwellen für einen anderen Takt verbessern?

Anlass: Der 1-s-Takt von Lauf 4 und vom Lauf ohne Maßstab ([N041](N041-run-4-direction-on-1s-candles.md), [N045](N045-candles-without-scale.md)) ist zu kurz.
Dort setzt der 4-Tick-Boden des Labels bei 15,7 % der Beispiele die Schwelle,
auf 12 s praktisch nie (ATR-Median 19 Ticks).

Vom Gefühl her passt 12 s. Aber warum nicht 6 s oder wieder 36 s?
[N040](N040-kairos-on-faster-candles.md) beantwortet das nicht:
Alle Schwellen von Kairos sind in Kerzen und in der ATR der Basiskerze angegeben.
Mit dem Takt ändern sich also zugleich alle Schwellen.
Von 36 s auf 12 s verdreifacht sich die Zahl der Trades (129 → 385 am Tag),
die ATR schrumpft aber nur um den Faktor 1,8 (34 → 19 Ticks).
Takt und Schwellen müssen deshalb getrennt untersucht werden.


Untersuchung
------------

 * **Daten:** die 155 Trainings- und Eval-Tage der 189 neuen Tage aus N040, davon 126 Training und 29 Eval.
   Gewählt wird auf den Trainingstagen, geprüft auf den Eval-Tagen. Die 34 Testtage bleiben unberührt.
 * **Kairos ohne Modell** wie in N040: beide Signale an, Einstieg nur bei genau einer Vorbedingung, eine Position zugleich,
   ohne Seitwärts-Sperre, mit den Zeitsperren.
 * **Heutiger Code:** Einstieg zum Open der nächsten Kerze, gegen die Position gerundet; Kerzenpreise sind exakte Durchschnitte.
   Dadurch ist Kairos auf 12 s brutto 0,36 Ticks je Trade schlechter als in N040 (−0,35 statt +0,01 auf denselben 155 Tagen),
   bei gleicher Zahl der Trades (384,0 statt 384,6 am Tag).
 * **Kriterium:** Gewinn je Trade netto, also brutto für einen Kontrakt minus 4 Ticks Gebühr.
   Unterschiede zwischen zwei Läufen gepaart über die Tage:
   Dieselben Tage für beide Läufe mit Zurücklegen gezogen (2.000-mal), 90-%-Bereich.
   Die 29 Eval-Tage sind knapp: Ihr 90-%-Bereich ist meist ±0,3 bis ±0,7 Ticks breit,
   bei den Takt-Vergleichen bis ±2 Ticks.
 * **Maßstab s:** Kairos im Takt T mit den Schwellen eines s-mal längeren Takts.
   Die Swing-Erkennung nimmt 2·s Kerzen vor und nach dem Extrem, das Höchstalter des Swings ist 5·s Kerzen,
   die ATR kommt aus 9 rollenden Kerzen zu s Takten. Die Faktoren in ATR bleiben.
   s = 3 im 12-s-Takt nutzt also dieselben Zeiträume und Abstände wie Kairos auf 36 s.
   Anders bleibt nur: Kairos entscheidet alle 12 s, und der Stop folgt dem Tief oder Hoch der 12-s-Kerze.
 * **Kontrollen:** Die rollende ATR mit 1 Takt gleicht auf allen 1.069.466 Kerzen der ATR des Charts.
   s = 1 liefert genau die 59.521 Trades des Grundlaufs.
 * **Code:** `kairos_scan.py` (speichert die Kerzen einmal je Tag und lässt Kairos mit geänderten Parametern darüber laufen),
   `kairos_scan_runs.sh`, `kairos_scan_diff.py` und `floor_share.py` in `../data/analysis/scratchpad_backup/`.
   Ausgaben in `../data/analysis/kairos_scan/` (außerhalb des Repos).


Ergebnisse
----------

**Einzelne Parameter auf 12 s:** je ein Parameter geändert, alle anderen wie heute.
Grundlauf auf den Trainingstagen: 384 Trades am Tag, Win Rate 29,2 %, netto −4,33 Ticks je Trade (Eval −4,42).

| Parameter (heute)                              | geprüft                            | Trades/Tag | Win Rate    | Δ netto je Trade (Training) | bester Wert: Training → Eval |
|------------------------------------------------|------------------------------------|------------|-------------|-----------------------------|------------------------------|
| Alter des Swings `MAX_SWING_AGE` (5)           | 2 / 3 / 4 / 6 / 8 / 10             | 358–383    | 28,8–29,4 % | −0,05 bis +0,29             | 3: **+0,29** → **−0,70**     |
| Mindestabstand `MIN_SWING_DISTANCE_ATR` (0,5)  | 0 / 0,25 / 0,75 / 1,0 / 1,5        | 277–409    | 27,7–33,2 % | **−0,51** bis +0,08         | 0: +0,08 → **+0,43**         |
| Höchstabstand `MAX_RISK_ATR` (2,0)             | 1,0 / 1,5 / 2,5 / 3,0 / 4,0        | 342–396    | 23,8–31,7 % | −0,31 bis **+0,46**         | 1,0: **+0,46** → +0,01       |
| Nachziehen `TRAILING_STOP_ATR` (1,5)           | 0,75 / 1,0 / 2,0 / 2,5 / 3,0 / 4,0 | 324–537    | 26,6–32,1 % | +0,04 bis +0,21             | 0,75: +0,21 → +0,41          |
| Puffer `SWING_STOP_BUFFER_ATR` (0,25)          | 0 / 0,5 / 1,0                      | 345–415    | 28,6–29,4 % | −0,05 bis +0,11             | 0: +0,11 → +0,26             |
| Swing-Erkennung `SWING_DETECTION_TIME` (2)     | 1 / 3 / 4                          | 256–488    | 29,3–29,8 % | −0,21 bis +0,09             | 3: +0,09 → +0,06             |

Trades/Tag und Win Rate auf den Trainingstagen über die geprüften Werte. Fett: Der 90-%-Bereich schließt die Null aus.

 * **Keine Änderung bringt mehr als etwa einen halben Tick je Trade.** Die Bestwerte aus dem Training halten auf Eval nicht.
 * Deutlich und in beiden Tagesgruppen gleich gerichtet ist nur: Ein größerer Mindestabstand zum Swing kostet, späte Einstiege sind schlechter.
 * Die Win Rate schwankt zwischen 23,8 und 33,2 %, das Brutto je Trade bleibt aber zwischen −0,85 und +0,12.
   Win Rate und Gewinn je Treffer verschieben sich gegeneinander.
   Beispiel Nachziehen: Mit 0,75 ATR gewinnen 32,1 % der Trades im Mittel 37 Ticks, mit 4,0 ATR 26,6 % im Mittel 60 Ticks.
 * Swing-Erkennung und Nachziehen ändern vor allem die Zahl der Trades (256 bis 537 am Tag).

**Maßstab und Takt:**

| Trainingstage                       | Trades/Tag | Win Rate | Gewinn / Verlust | Haltedauer | netto je Trade | netto je Trade (Eval) | netto pro Tag |
|-------------------------------------|------------|----------|------------------|------------|----------------|-----------------------|---------------|
| 12 s, s = 1 (heute)                 | 384        | 29,2 %   | 50 / −21         | 84 s       | **−4,33**      | −4,42                 | −1664         |
| 12 s, s = 2 (Schwellen von 24 s)    | 230        | 31,0 %   | 64 / −30         | 168 s      | −4,96          | −3,96                 | −1142         |
| 12 s, s = 3 (Schwellen von 36 s)    | 166        | 32,1 %   | 75 / −37         | 240 s      | −5,06          | −4,81                 | −842          |
| 6 s, s = 6 (Schwellen von 36 s)     | 188        | 32,8 %   | 71 / −36         | 216 s      | −5,04          | −4,69                 | −946          |
| 3 s, s = 12 (Schwellen von 36 s)    | 206        | 33,1 %   | 69 / −35         | 195 s      | −4,98          | −4,35                 | −1027         |
| Kairos auf 24-s-Kerzen              | 192        | 29,2 %   | 70 / −31         | 192 s      | −5,40          | −5,78                 | −1039         |
| Kairos auf 36-s-Kerzen              | 129        | 28,9 %   | 86 / −38         | 288 s      | −6,08          | −6,48                 | −784          |

Gewinn / Verlust: mittlerer Gewinn der Treffer und mittlerer Verlust in Ticks. Haltedauer: Median.

| Vergleich, gepaart über die Tage      | Training                       | Eval                           |
|---------------------------------------|--------------------------------|--------------------------------|
| *Maßstab bei gleichem Takt (12 s)*    |                                |                                |
| s = 2 gegen s = 1                     | −0,63 (−1,26 bis +0,01)        | +0,45 (−1,09 bis +1,95)        |
| s = 3 gegen s = 1                     | −0,73 (−1,61 bis +0,12)        | −0,40 (−1,96 bis +1,10)        |
| *Takt bei gleichen Schwellen*         |                                |                                |
| 12 s (s = 2) gegen Kairos auf 24 s    | +0,44 (−0,17 bis +0,97)        | **+1,82** (+0,95 bis +2,71)    |
| 12 s (s = 3) gegen Kairos auf 36 s    | **+1,02** (+0,17 bis +1,93)    | +1,66 (−0,27 bis +3,45)        |
| 6 s (s = 6) gegen Kairos auf 36 s     | **+1,05** (+0,02 bis +2,08)    | +1,79 (−0,18 bis +3,76)        |
| 3 s (s = 12) gegen Kairos auf 36 s    | +1,10 (−0,02 bis +2,18)        | **+2,12** (+0,02 bis +4,26)    |
| 6 s (s = 6) gegen 12 s (s = 3)        | +0,03 (−0,52 bis +0,56)        | +0,12 (−1,08 bis +1,35)        |
| 3 s (s = 12) gegen 12 s (s = 3)       | +0,08 (−0,52 bis +0,67)        | +0,46 (−0,79 bis +1,66)        |

Δ netto je Trade in Ticks, in Klammern der 90-%-Bereich. Fett: Er schließt die Null aus.

 * **Maßstab:** Größere Schwellen im selben Takt machen den Trade nicht besser, auf Training eher schlechter.
   Einen Sweet Spot zwischen den Schwellen von 12 s und 36 s gibt es nicht.
   Pro Tag verliert Kairos mit größeren Schwellen weniger, aber nur weil es weniger Trades gibt.
 * **Takt:** Bei gleichen Schwellen ist der feinere Takt besser, um etwa 1 Tick je Trade auf Training und 1,7 bis 2,1 auf Eval.
   Alle vier Vergleiche gegen den gröberen Takt zeigen in dieselbe Richtung.
   Der ganze Vorteil steckt im Schritt von 36 s auf 12 s. 6 s und 3 s bringen nichts mehr dazu, nur mehr Trades.
 * Mit feinerem Takt steigt die Win Rate (28,9 → 33,1 %), der mittlere Gewinn sinkt (86 → 69 Ticks).
 * Ein grober Vorläufer vom 20.12. zeigte ebenfalls keinen Sweet Spot: Einstieg im 12-s-Takt, Swing, ATR und Stop aus festen 24- bis 120-s-Charts,
   jeder Einstieg einzeln gezählt, 44 alte Tage. Brutto je Einstieg +0,91 (12 s), −0,14 (36 s), −1,29 (60 s).


Schlussfolgerung
----------------

 * **12 s ist der richtige Takt für Kairos.**
   Bei gleichen Schwellen ist er je Trade etwa 1 Tick besser als 36 s,
   feinere Takte bringen nichts mehr dazu. 12 s ist der gröbste Takt mit dem vollen Vorteil.
   Auch der 4-Tick-Boden des Labels stört auf 12 s nicht mehr.
   **Entscheidung: 12 s ist ab jetzt der Basistakt.**
 * Mit dem Faktor 5 der Pyramide ([N038](N038-pattern-recognition-on-a-pyramid.md)) ergibt sich aus 12 s die 1-min-Kerze,
   mit einer dritten Stufe auch die 5-min-Kerze.
   Beide Kerzenlängen sind im Trading verbreitet.
   Weil die Session zur vollen Stunde beginnt, endet jede 5. 12-s-Kerze genau mit einer 1-min-Kerze.
 * **Takt und Schwellen sind zwei getrennte Regler.** N040 hat beide zugleich verändert.
 * **Die Schwellen schaffen keinen Vorteil.** Sie bestimmen vor allem,
   wie viele Trades es gibt und wie sich Treffer und Gewinne verteilen.
   Einzeln geändert bringen sie höchstens einen halben Tick, und die Bestwerte aus dem Training halten nicht.
 * **Brutto liegen alle Varianten auf den Trainingstagen zwischen −2,08 und +0,12 Ticks je Trade,
   netto also zwischen −6,08 und −3,88.**
   Vermutung: Der Kurs läuft nach dem Einstieg wie ein Zufallspfad,
   Stop und Ausstieg verteilen den Erwartungswert nur anders.
   Ein Vorteil müsste aus dem Einstieg kommen.
 * **Die Zahl der Trades lässt sich steuern**, auf 12 s zwischen 166 und 537 am Tag,
   bei netto −5,1 bis −3,9 Ticks je Trade.
   Heute bringen mehr Trades nur mehr Verlust.
   Ist Kairos je Trade im Mittel profitabel, kann die Zahl über die Parameter steigen,
   am saubersten über die Swing-Erkennung (von 4 auf 1: 256 → 488 Trades am Tag bei fast gleichem Risiko, Median 24 → 22 Ticks).
   Voraussetzung: Der Vorteil hält auch bei den zusätzlichen Trades.
 * Offen: Woher der eine Tick des feineren Takts kommt,
   aus dem früheren Einstieg oder aus dem engeren Nachziehen am 12-s-Tief.
   Beides lässt sich mit je einer Änderung trennen.
   Zum früheren Einstieg passt, dass späte Einstiege kosten.
