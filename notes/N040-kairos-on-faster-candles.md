Kairos auf schnelleren Kerzen
===============================

Für das neue Einstiegsmodell (siehe [N039](N039-long-and-short-possible-at-once.md)) wollen wir mehr Lernbeispiele
und mehr Einstiege. Kürzere Kerzen liefern beides.

Frage: Erreicht Kairos auf 12-, 6- und 3-s-Kerzen eine vergleichbare Win Rate wie auf 36 s?
Maßstab ist die Win Rate **brutto**. Sie zeigt, was Kairos am Markt erzielt, unabhängig von den Kosten des Brokers.


Was genau untersucht wurde
----------------------------

 * **Daten:** 
   Die 189 neuen Tage aus [N034](N034-sideways-lock-and-kairos-without-model.md).
   Bewertet wird nur auf den 155 Trainings- und Eval-Tagen.
   Die 34 Testtage (`datasetcategory`) bleiben für das neue Modell unberührt.
 * **Kairos ohne Modell:**
   Wie im Betrieb: Beide Signale an, Einstieg nur bei genau einer Vorbedingung,
   eine Position zugleich.
   Ohne Seitwärts-Sperre, mit den Zeitsperren.
 * **Parameter unverändert:**
   Sie sind alle in Kerzen (Swing-Alter, Swing-Erkennung, ATR-Fenster)
   oder in ATR angegeben (Abstände, Trailing-Stop).
   Nur die Kerzenlänge ändert sich.
 * **Ergebnis:**
   Brutto in Ticks für einen Kontrakt:
   Einstieg zum Open der nächsten Kerze, Ausstieg am aktiven Stop.
   Gewinner heißt: Differenz (Ausstieg - Einstieg) > 0.
 * **Kontrolle:**
   Auf 36 s kommen über alle 189 Tage genau die Werte aus N034 heraus
   (129 Trades pro Tag, 29,1 %, 87 / -38 Ticks, brutto -1,6 je Trade).


Ergebnisse
------------

| 155 Tage                      | 36 s           | 12 s           | 6 s            | 3 s            |
|-------------------------------|----------------|----------------|----------------|----------------|
| Trades pro Tag                | 129            | 385            | 766            | 1532           |
| **Win Rate brutto**           | **29,1 %**     | **29,5 %**     | **30,1 %**     | **31,4 %**     |
| Gewinn / Verlust brutto       | 87 / -38       | 50 / -21       | 35 / -14       | 24 / -9        |
| brutto je Trade               | -1,7           | 0,0            | +0,6           | +1,0           |
| ... Bereich (90 %)            | -2,7 bis -0,6  | -0,3 bis +0,3  | +0,4 bis +0,7  | +0,9 bis +1,1  |
| Haltedauer (Median)           | 288 s          | 96 s           | 42 s           | 21 s           |
| ATR (Median)                  | 34 Ticks       | 19 Ticks       | 13 Ticks       | 8 Ticks        |
| Gewinnschwelle nach Gebühren  | 33,6 %         | 35,1 %         | 37,0 %         | 40,5 %         |
| netto pro Tag                 | -730           | -1536          | -2639          | -4641          |

Die Win Rate hält in jedem Monat.
Abstand zu 36 s, Mittel und Bereich über die Monate:
 * 12s: +0,5 (-1,8 bis +2,9)
 * 6s: +1,0 (-0,5 bis +3,0)
 * 3s: +2,3 (+0,5 bis +4,5).

Warum das so ist: Alle Parameter von Kairos sind in Kerzen und ATR angegeben.
Die ATR schrumpft mit der Kerzenlänge, und mit ihr schrumpft der ganze Trade.
Seine Form bleibt: Er dauert auf jeder Kerzenlänge 7 bis 8 Kerzen, und die Win Rate bleibt gleich.


Schlussfolgerung
------------------

 * **Kairos braucht im schnellen Takt keine neuen Parameter.**
   Es genügt, die Kerzenlänge zu ändern.
   Die Zeitsperren rechnen sich über `CANDLE_SIZE` von selbst um.
 * **Am Markt ist Kairos auf kurzen Kerzen sogar etwas besser:**
   Brutto +1,0 Tick je Trade auf 3s statt -1,7 auf 36 s.
 * **Die Gebühr wiegt schwerer**, weil die Trades kleiner werden.
   Die Gewinnschwelle steigt von 33,6 % auf 40,5 %, und ohne Modell verliert Kairos auf 3 s netto sechsmal so viel pro Tag.
 * **Für das neue Einstiegsmodell nehmen wir 3s**, denn dort gibt es die meisten Einstiege.
   Die Gebühr spielt bei dieser Wahl bewusst keine Rolle.
 * **Vorsicht:** Die Simulation füllt zum Open der nächsten Kerze und genau am Stop.
   Bei Gewinnen von 24 Ticks fällt jeder Tick Schlupf ins Gewicht:
   1 Tick mehr Kosten je Trade hebt die Gewinnschwelle auf 3s auf 43,5 %.
