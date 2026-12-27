Einstiegsmodell auf 3-s-Kerzen
================================

Idee aus [N039](N039-long-and-short-possible-at-once.md): Ist genau eine Vorbedingung erfüllt, steht die Richtung fest.
Das Modell entscheidet nur, ob Kairos einsteigt.
Was profitable von unprofitablen Einstiegen trennt, soll es selbst finden, statt dass wir eine Seitwärts-Sperre vorgeben.
Takt 3 s, weil es dort die meisten Einstiege gibt ([N040](N040-kairos-on-faster-candles.md)).


Bausteine
---------

| Schritt   | Skript (Branch `entry-model`)  | Inhalt                                                                                         |
|-----------|--------------------------------|------------------------------------------------------------------------------------------------|
| Label     | `analysis/kairos_labels.py`    | Kairos je Kerze ohne Modell und ohne Seitwärts-Sperre: Vorbedingung, Risiko, Ergebnis brutto, Ziel = Ergebnis > Risiko |
| Datensatz | `analysis/entry_dataset.py`    | Kerzen mit genau einer Vorbedingung und abgeschlossenem Trade, Pyramide wie in Lauf 4 ([N041](N041-run-4-direction-on-1s-candles.md)) |
| Netz      | `PyramidTCN(scalars=3)`        | die Seite (+1 long, −1 short) als dritte Zahl neben den Spannen, 2 Klassen                       |
| Training  | `analysis/train_entry.py`      | 5 Folds aus zusammenhängenden Tagen, Kontrolle mit innerhalb der Tage gemischten Labels, Endmodell |
| Bewertung | `analysis/evaluate_entry.py`   | AUC gegen Kontrolle und gegen ein einfaches Modell, Auswahl in Ticks, Schwelle auf den Eval-Tagen |
| Test      | `analysis/kairos_entry_model.py` | Kairos mit Modell auf den Testtagen, Charts für `plutos estimate`                             |

Pyramide auf 3 s: 29 Kerzen zu 3 s (87 s) mit Order-Flow, 29 Kerzen zu 15 s (7 min),
Volumenprofile der letzten Stunde (45 × 9 Ticks) und der beiden Stufen (77 × 3 und 105 × 5 Ticks).

Daten: 232 Tage ohne die Ausnahmen aus [N037](N037-contract-roll-and-data-quality.md),
aufgeteilt nach `datasetcategory`: 155 Training, 37 Eval, 40 Test.
Je Tag rund 7.600 Kandidaten, davon 17,3 % mit Ergebnis > Risiko, Win Rate brutto 31 %, brutto +0,9 Ticks je Kandidat.
Fürs Training bleiben 40 % der Kandidaten jedes Tages (Nachbarkerzen teilen meist denselben Trade): 583.355 Beispiele.
Die Testtage behalten alle Kandidaten und kamen erst im Schlusstest dran.


Ergebnis
--------

**Training:** Das Netz lernt in der ersten Epoche, danach lernt es die Trainingstage auswendig.
AUC auf den zurückgehaltenen Tagen von Fold 0 nach Epoche 1, 2, 3: 0,532, 0,524, 0,525, nach Epoche 8 nur noch 0,510.
Deshalb gilt alles Weitere für 1 Epoche. Gewählt wurde das auf Fold 0, dort ist die AUC leicht geschönt.

**Qualität:** Kreuzvalidierung über die 192 Trainings- und Eval-Tage.
„Einfach“ ist Gradient Boosting auf vier Zahlen: Risiko in ATR, ATR, Uhrzeit, Seite.

| AUC        | Fold 0 | Fold 1 | Fold 2 | Fold 3 | Fold 4 | Mittel |
|------------|--------|--------|--------|--------|--------|--------|
| Netz       | 0,532  | 0,521  | 0,514  | 0,513  | 0,511  | **0,518** |
| Kontrolle  | 0,504  | 0,504  | 0,499  | 0,503  | 0,501  | 0,502  |
| einfach    | 0,536  | 0,530  | 0,516  | 0,524  | 0,514  | 0,524  |

Das Netz liegt in jedem Fold über der Kontrolle, aber unter den vier einfachen Zahlen.
Long und Short sind gleich (0,517 / 0,516), ebenso die Tagesphasen (Nacht 0,516, Europa 0,520, USA 0,509).

Die besten Kandidaten je Fold nach dem Urteil des Netzes, je Kandidat und Kontrakt:

| Anteil | Win Rate brutto | brutto | Bereich (90 %) des Abstands zu allen | brutto der Kontrolle |
|--------|-----------------|--------|--------------------------------------|----------------------|
| 100 %  | 31,0 %          | +0,85  | –                                    | –                    |
| 50 %   | 31,6 %          | +1,02  | +0,10 bis +0,24                      | +0,88                |
| 20 %   | 33,0 %          | +1,13  | +0,18 bis +0,36                      | +0,92                |
| 10 %   | 34,0 %          | +1,14  | +0,18 bis +0,40                      | +1,02                |

Ein Teil des Vorteils ist schon in der Kontrolle: Das Netz erkennt bessere Tage, nicht nur bessere Kerzen.

**Schwelle**, vorab festgelegt: Endmodell nur auf den 155 Trainingstagen (AUC auf den Eval-Tagen 0,519).
Von den Anteilen 50, 30, 20 und 10 % der Eval-Tage gilt der mit dem besten Netto je Kandidat: 50 % (p ≥ 0,487).
Die Unterschiede sind klein: brutto +1,06, +1,02, +1,00, +0,93.

**Testtage**, 40 Tage, Kairos auf 3 s wie im Betrieb, 1 Kontrakt, Gebühr 4 Ticks.
„Zufall“ heißt: an jedem Tag so viele zufällige Signale wie das Modell.

|                          | ohne Modell | Modell 50 % (gewählt) | Zufall 50 % | Modell 10 % | Zufall 10 % |
|--------------------------|-------------|-----------------------|-------------|-------------|-------------|
| Trades pro Tag           | 1.535       | 1.029                 | 1.225       | 256         | 379         |
| Win Rate brutto          | 31,1 %      | 31,5 %                | 31,3 %      | 33,6 %      | 32,0 %      |
| Gewinn / Verlust brutto  | 24,0 / −9,6 | 17,3 / −6,4           | 21,7 / −8,8 | 9,3 / −3,2  | 17,4 / −6,8 |
| brutto je Trade          | +0,82       | +1,04                 | +0,74       | +1,02       | +0,95       |
| Gewinnschwelle           | 40,6 %      | 44,0 %                | 42,0 %      | 57,4 %      | 44,7 %      |
| **netto pro Tag**        | **−4.882**  | **−3.047**            | −3.999      | −764        | −1.157      |

Mit gleich vielen Signalen macht das Modell weniger Trades als der Zufall:
Seine Signale folgen öfter direkt aufeinander (bei 43,5 % ist auch die Kerze davor ein Signal, beim Zufall bei 26,8 %),
und während Kairos in einer Position ist, verfallen sie.

`plutos estimate` mit der Positionsgröße von Kairos (im Mittel 8,5 bzw. 9,5 Kontrakte): −40.659 Ticks pro Tag ohne Modell, −28.892 mit Modell (50 %).
Gegenprobe: Mit dem Label als Signal gewinnt Kairos jeden Trade, +13.046 Ticks pro Tag.
Die Simulation setzt die Signale also richtig um.


Variante 12 s
-------------

Ein Gegenversuch mit derselben Kette auf 12-s-Kerzen. Pyramide und Label bleiben in Kerzen und ATR gleich.
Weil es auf 12 s viermal weniger Kandidaten gibt (2.170 pro Tag), bleiben dort alle im Training.
Die Epochen wurden wieder auf Fold 0 gewählt (0,515, **0,520**, 0,513, ...), die Schwelle auf den Eval-Tagen.

|                                    | 3 s                 | 12 s                    |
|------------------------------------|---------------------|-------------------------|
| Trainingsbeispiele                 | 583.355 (40 %)      | 415.379 (alle)          |
| Epochen                            | 1                   | 2                       |
| AUC Netz, Mittel (Folds)           | 0,518 (0,511–0,532) | 0,509 (0,500–0,520)     |
| AUC Kontrolle / einfach            | 0,502 / 0,524       | 0,502 / 0,514           |
| über der Kontrolle in allen Folds  | ja                  | nein (Fold 3: 0,500 zu 0,501) |
| AUC Eval-Tage, gewählter Anteil    | 0,519, 50 %         | 0,509, 20 %             |
| Testtage: Trades pro Tag           | 1.029               | 146                     |
| Testtage: Win Rate brutto          | 31,5 %              | 30,0 %                  |
| Testtage: brutto je Trade (ohne Modell) | +1,04 (+0,82)  | +0,99 (+0,51)           |
| **Testtage: netto pro Tag**        | **−3.047**          | **−439**                |
| ... ohne Modell / Zufall           | −4.882 / −3.999     | −1.331 / −776           |
| ... `plutos estimate` mit Größe    | −28.892             | −3.336 (ohne Modell −7.064) |

Auf 12 s trennt das Netz eher schlechter. Je Trade verliert es netto wieder rund 3 Ticks.
Pro Tag verliert es weniger, weil es viel weniger handelt.


Schlussfolgerung
------------------

 * **Das Netz trennt kaum:** AUC 0,52, so viel wie vier einfache Zahlen und nicht mehr.
   Mit mehr Training wird es schlechter. Das passt zu [N033](N033-labeling-and-limits-of-price-features.md) (Gradient Boosting, 0,49 bis 0,52).
 * **Es wählt vor allem kleinere Trades:** Die Win Rate steigt auf den Testtagen um bis zu 2,5 Punkte, die Gewinne schrumpfen aber stärker.
   Brutto bleibt es bei rund +1 Tick je Trade, die Gewinnschwelle steigt.
 * **Kairos mit Modell verliert weniger**, vor allem, weil es weniger handelt.
   Gegen den Zufall mit gleich vielen Signalen bringt es +0,1 bis +0,3 Ticks brutto je Trade.
 * **Netto verliert jeder Trade rund 3 Ticks**, auf 3 s wie auf 12 s. Die Gebühr von 4 Ticks frisst alles.
   250 Ticks am Tag sind so nicht erreichbar.
 * Wie bei der Richtung (N041) steckt die Trennung nicht in Kurs, Volumen, Order-Flow und Profil der letzten Minuten.
   Das Potenzial wäre da (Gegenprobe), die Vorhersage fehlt.


Nebenbefund
-----------

An 6 von 232 Tagen kommt auf 3 s ein Kerzenindex doppelt vor (z. B. 2026-12-07, Index 25715).
Ursache: `cme.sample_index` rechnet über `datetime.fromtimestamp(float)` und rundet dabei auf Mikrosekunden.
Ein Trade in den letzten 0,5 µs einer Sekunde bekommt den Index der nächsten Sekunde,
der `SampleBuilder` legt ihn aber nach `ts_event // 10**9` noch in die alte.
Dann haben zwei aufeinanderfolgende Samples denselben Index, und an einer Kerzengrenze entstehen zwei Kerzen mit gleichem Index.
Für die Versuche ist das bedeutungslos. Vorschlag: den Index aus den ganzzahligen Nanosekunden berechnen.
