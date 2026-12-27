Richtung auf 1-s-Kerzen
=================================

Frage: Erkennt das Pyramiden-TCN aus [N038](N038-pattern-recognition-on-a-pyramid.md) die Richtung,
wenn es auf 1-s-Kerzen mit Order-Flow und feinen Volumenprofilen arbeitet?

Anlass: Auf 36-s-Kerzen fand es keine Richtung.
Der Order-Flow wirkt nur wenige Sekunden (Zerfallstest vom 22.12.),
also vielleicht erst im schnellen Takt.


Was genau untersucht wurde
----------------------------

 * **Daten:** die 189 neuen Tage auf 1-s-Kerzen.
   Beispiele sind die erste Kerze jedes 30-s-Abschnitts in den Handelsfenstern von Kairos
   (18:00–08:20 und 10:00–14:45 Chicago): 428.945 Beispiele, 2.270 pro Tag.
 * **Eingang:** Pyramide aus 29 Kerzen zu 1 s mit Order-Flow und 29 Kerzen zu 5 s.
   Volumenprofile: letzte Stunde 45 × 9 Ticks, kurze Stufe 77 × 3 Ticks, lange Stufe 105 × 5 Ticks.
 * **Label am Mittelkurs** (Bid + Ask) / 2, damit nicht der Bid-Ask-Bounce das Label bestimmt.
   Start ist das erste Quote nach der Entscheidung.
   Welche Schwelle ± max(k · ATR, 4 Ticks) berührt der Mittelkurs in den nächsten 15 Kerzen zuerst? Keine: seitwärts.
   k je Tagesphase für 30/40/30 (auf/seitwärts/ab), erreicht in jeder Phase.
   Die Schwelle liegt im Median bei 7,8 (22–02 Uhr) bis 15,3 Ticks (10–14:45 Uhr).
 * **Training:** 5 Folds aus zusammenhängenden Tagen, 8 Epochen, gewichtete Cross-Entropy.
   Kontrolle: dieselben Labels innerhalb jedes Tages gemischt.
 * **Richtung** ist die AUC von p_auf − p_ab, nur auf den Beispielen mit Bewegung (auf gegen ab).
   Die AUC „auf gegen den Rest“ steigt schon, wenn das Netz nur „Bewegung oder nicht“ erkennt.


Ergebnisse
------------

| AUC, 5 Folds             | Lauf 4              | Kontrolle        |
|--------------------------|---------------------|------------------|
| Bewegung oder nicht      | 0,696 bis 0,734     | 0,500 bis 0,521  |
| **Richtung**             | **0,496 bis 0,507** | 0,498 bis 0,507  |

Die Richtung liegt in Fold 3 unter der Kontrolle, in den anderen höchstens 0,007 darüber.
Nach dem Maßstab aus N038 (in allen Folds über der Kontrolle) zählt das nicht.

Richtung je Tagesphase, alle Folds zusammen:
0,501 (18–22 Uhr), 0,505 (22–02), 0,504 (02–06), 0,504 (06–08:20), 0,505 (10–14:45).
Die Kontrolle liegt je Phase bei 0,498 bis 0,509.

Handeln nach p_auf − p_ab, jeweils die sichersten Beispiele je Fold, Ausstieg nach 15 s am Mittelkurs, brutto je Trade:

| Anteil                 | 100 %  | 50 %   | 10 %   | 1 %    |
|------------------------|--------|--------|--------|--------|
| Trades pro Tag         | 2.270  | 1.135  | 227    | 23     |
| Ticks brutto           | −0,02  | +0,05  | +0,03  | −0,39  |
| Ticks brutto Kontrolle | 0,00   | −0,01  | −0,22  | −0,81  |

Dazu kämen 4 Ticks Gebühr und die Spanne zwischen Bid und Ask:
Vor den Trades liegt sie im Median bei 1 bis 3 Ticks,
im Mittel bei 1,5 bis 3,4 (7 Stichtage über das Jahr).

„Bewegung oder nicht“ ist vor allem die ATR:
Sie allein erreicht dafür 0,67 (je kleiner, desto eher Bewegung), das Netz 0,72.
Das gilt relativ zur Schwelle, nicht in Ticks: Bei großer ATR liegt die Schwelle k · ATR hoch,
und die nächsten 15 Kerzen bleiben eher darunter.
Seitwärts sind bei ATR 0 und 1 nur 17 und 11 %, bei ATR 3 40 %, ab ATR 5 mehr als die Hälfte (alle 189 Tage).
Bei kleiner ATR greift der Boden von 4 Ticks, und 15 Kerzen dauern länger als 15 s,
weil es nur für Sekunden mit Handel eine Kerze gibt (am 12.05. bei ATR 1 im Median 20 s).

Bei gleicher ATR und gleicher Tagesphase, also gleicher Schwelle in Ticks, erreicht das Netz noch 0,621
(je Fold 0,611 bis 0,627), die Kontrolle 0,506. Es weiß also mehr über die kommende Bewegung
als die auf ganze Ticks gerundete ATR. Gerechnet in Gruppen aus gleichem Fold, gleicher Phase und gleicher ATR
mit allen drei Labels und mindestens 200 Beispielen: 266 Gruppen mit 414.050 Beispielen, AUC nach Größe gewichtet.

Vergleich mit den früheren Versuchen, Richtung überall gleich gerechnet:

| Versuch                                            | Takt   | Richtung        | Kontrolle       |
|----------------------------------------------------|--------|-----------------|-----------------|
| Gradient Boosting, Kursfolge und Indikatoren ([N036](N036-tcn-versus-gradient-boosting.md)) | 36 s | 0,498 bis 0,507 | –  |
| Lauf 1: TCN, Trend-Label                           | 36 s   | 0,506 bis 0,518 | 0,504 bis 0,514 |
| Lauf 2: TCN, Barriere 3 Kerzen                     | 36 s   | 0,497 bis 0,505 | 0,496 bis 0,505 |
| Lauf 3: TCN, Barriere am Trade-Kurs (nur Fold 0)   | 1 s    | 0,525           | –               |
| **Lauf 4: TCN, Barriere am Mittelkurs**            | 1 s    | 0,496 bis 0,507 | 0,498 bis 0,507 |

Lauf 3 wurde abgebrochen. Seine Richtung ist der Bid-Ask-Bounce:
Der Trade-Kurs springt zwischen Bid und Ask, am Mittelkurs verschwindet sie.
Für die Einstiege von Kairos (gut oder schlecht, kein Richtungs-Label) fand Gradient Boosting in
[N033](N033-labeling-and-limits-of-price-features.md) auf 12 s 0,505 bis 0,517 und auf 36 s 0,489 bis 0,518.


Schlussfolgerung
------------------

 * **Auch auf 1 s erkennt das Netz keine Richtung**, trotz Order-Flow und feiner Profile:
   0,50 wie die Kontrolle, in jeder Tagesphase.
 * Es erkennt gut, ob sich der Kurs bewegt (0,72).
   Ein großer Teil davon ist die ATR, aber auch bei gleicher ATR bleiben 0,621.
   Über die Richtung sagt das nichts.
 * Weder auf 36 s noch auf 1 s steckt in Kurs, Volumen, Order-Flow und Profil eine Richtung, die ein Modell findet.
   Auf 12 s fand Gradient Boosting auch für die Einstiege von Kairos nichts (N033).
