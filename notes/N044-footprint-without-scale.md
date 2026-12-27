Footprint ohne Maßstab: keine Richtung, Bewegung vor allem über den ATR
=========================================================================

Frage: Hängen Footprint und Kursbewegung zusammen,
wenn ein Netz nur die Form der Volumenprofile sieht
und sonst nichts über den Kursverlauf?

Anlass: Sobald ein Modell Kursdaten bekommt, lernt es den ATR ([N043](N043-atr-label-fee-and-time-of-day.md)).
Auch der Footprint der bisherigen Netze trug ihn: In Stufen fester Tickbreite ist ein breites Profil ein lebhafter Markt.
Breite (Stufen mit Volumen) gegen ATR, Spearman auf allen 189 Tagen: Stunde +0,53, kurze Stufe +0,84, lange Stufe +0,79.


Untersuchung
------------

 * **Daten:** Beispiele und Label von Lauf 4 ([N041](N041-run-4-direction-on-1s-candles.md)):
   189 Tage (02.01.–18.12.2026), 428.945 Beispiele auf 1-s-Kerzen.
   Label am Mittelkurs: Welche Schwelle ± max(k · ATR, 4 Ticks) berührt er in den nächsten 15 Kerzen zuerst?
   Seitwärts 40,0 %, auf 29,9 %, ab 30,1 %.
 * **Eingang:** nur die Volumenprofile der letzten Stunde, der kurzen Stufe (29 Kerzen zu 1 s)
   und der langen Stufe (29 Kerzen zu 5 s), je Volumen und Delta, ohne Maßstab (Bild 1):
    - Achse: Schlusskurs ± Spanne des Profils (höchster − tiefster Preis + 1 Tick) in 31 Stufen, der Schlusskurs in der mittleren.
    - Jeder Preis füllt seinen Tick gleichmäßig. Überspannt der Tick mehrere Stufen, wird sein Volumen anteilig verteilt.
    - Volumen und Delta als Anteile am Volumen des Profils.
    - Keine Kerzen, keine Spannen, kein Order-Flow, keine Uhrzeit. ATR und Schwelle nur für die Auswertung.

   Die Breite verrät den ATR nicht mehr: Stufen mit Volumen gegen ATR, Spearman auf allen 189 Tagen: −0,02 / +0,03 / +0,01
   (in Ticks +0,53 / +0,84 / +0,79).
 * **Netz:** `FootprintNet`, für jedes Profil der Profilzweig aus Lauf 4 und ein gemeinsamer Kopf, 45.523 Parameter
   (Lauf 4: 129.299). Die Anteile werden nur z-standardisiert, jedes Profil mit eigener Statistik.
 * **Training** wie in Lauf 4: 5 Folds aus zusammenhängenden Tagen, 8 Epochen, gewichtete Cross-Entropy.
   Kontrolle: dieselben Labels innerhalb jedes Tages gemischt.
   Epochen-Diagnose auf Fold 0: am besten nach 5 bis 8 Epochen (Bewegung 0,631 / 0,630),
   nach 20 Epochen 0,616 bei weiter fallendem Trainingsverlust.
 * **Bewertung** wie in N041: Richtung ist die AUC von p_auf − p_ab auf den Beispielen mit Bewegung,
   Bewegung die AUC von p_seitwärts für seitwärts gegen Bewegung.
 * **Gleicher ATR:** Gruppen aus gleichem Fold, gleicher Tagesphase und gleichem ATR, damit auch gleicher Schwelle.
   Der ATR ist auf ganze Ticks gerundet. 266 Gruppen mit 414.050 Beispielen, AUC nach Größe gewichtet.
 * **Code:** `scaled_profile_bins` (hephaistos/pyramid.py), `FootprintNet` (hephaistos/tcn.py),
   `FootprintNormalizer` (hephaistos/normalize.py), `analysis/footprint_dataset.py`, `analysis/train_footprint.py`.
   Auswertung: `eval_run4.py` aus Lauf 4, dazu `footprint_folds_eval.py`, `footprint_staircase.py`, `n044_numbers.py`,
   `run4_same_atr.py` und `n044_widths.py` in `../data/analysis/scratchpad_backup/`. Ausgaben in `../data/analysis/footprint/` (außerhalb des Repos).

![Footprint am 12.05.2026](resources/N044-figure-1.png)

Bild 1: Footprint am 12.05.2026 in einem ruhigen (ATR 1) und einem lebhaften Moment (ATR 9).
Jeweils oben die Stufen in Ticks, wie sie die Läufe 1 bis 4 sahen, darunter ohne Maßstab, wie sie das Footprint-Netz sieht.
Gestrichelt: der Schlusskurs.


Ergebnisse
----------

| AUC, 5 Folds                                  | Bewegung (seitwärts gegen Bewegung) | Richtung (auf gegen ab) |
|-----------------------------------------------|-------------------------------------|-------------------------|
| Lauf 4: Kerzen, Spannen, Order-Flow, Profile in Ticks | 0,696 bis 0,734             | 0,496 bis 0,507         |
| Schwelle des Labels allein                    | 0,658 bis 0,703                     | –                       |
| ATR allein                                    | 0,637 bis 0,689                     | –                       |
| **Footprint ohne Maßstab**                    | **0,602 bis 0,630**                 | **0,497 bis 0,507**     |
| Kontrolle                                     | 0,502 bis 0,516                     | 0,497 bis 0,505         |
| Lauf 4 bei gleichem ATR und gleicher Phase    | 0,611 bis 0,627                     | 0,495 bis 0,508         |
| Footprint bei gleichem ATR und gleicher Phase | 0,516 bis 0,534                     | 0,496 bis 0,508         |
| Kontrolle bei gleichem ATR und gleicher Phase | 0,501 bis 0,509                     | 0,496 bis 0,504         |

### Richtung

In Fold 0 liegt sie unter der Kontrolle, in den anderen höchstens 0,005 darüber.
Nach dem Maßstab aus [N038](N038-pattern-recognition-on-a-pyramid.md) (in allen Folds über der Kontrolle) zählt das nicht.
Je Tagesphase, alle Folds zusammen: 0,498 (18–22 Uhr), 0,501 (22–02), 0,499 (02–06), 0,505 (06–08:20), 0,504 (10–14:45).
Die Kontrolle liegt je Phase bei 0,499 bis 0,505.

Handeln nach p_auf − p_ab wie in N041, jeweils die sichersten Beispiele je Fold, Ausstieg nach 15 Kerzen am Mittelkurs, brutto je Trade:

| Anteil                 | 100 %  | 50 %   | 10 %   | 1 %    |
|------------------------|--------|--------|--------|--------|
| Trades pro Tag         | 2.270  | 1.135  | 227    | 23     |
| Ticks brutto           | +0,03  | +0,02  | −0,04  | +0,07  |
| Ticks brutto Kontrolle | +0,04  | +0,09  | +0,16  | −0,31  |

### Bewegung

Das Netz bleibt unter dem ATR allein und unter Lauf 4.
Seine Vorhersage p_seitwärts steigt mit dem ATR (Spearman +0,39 bis +0,59), bei der Kontrolle fast ebenso (+0,31 bis +0,56).
Das kommt also vor allem über Unterschiede zwischen den Tagen.
Bei gleichem ATR und gleicher Phase bleibt ein kleiner Rest: 0,527 gegen 0,505 der Kontrolle. Lauf 4 behält dort 0,621.

Kommt der Rest aus der Treppenform schmaler Profile? Bei höchstens 15 Preisen ist eine Stufe schmaler als ein Tick,
jeder Tick füllt mehrere Stufen, und die Treppe verrät die Spanne. Das betrifft 12,0 % der kurzen Profile (lange 0,08 %).

| Bei gleichem ATR und gleicher Phase, AUC Bewegung                 |                |
|-------------------------------------------------------------------|----------------|
| Footprint, kurze Profile mit höchstens 15 Preisen                  | 0,516          |
| Footprint, übrige                                                 | 0,533          |
| Kontrolle, beide                                                  | 0,501 / 0,505  |
| Spanne der kurzen Stufe allein (Lauf 4; je größer, desto eher Bewegung) | 0,554    |
| Spanne der langen Stufe allein (Lauf 4)                           | 0,586          |

Die schmalen Profile tragen nicht mehr bei als die übrigen. Eine einzelne Spanne weiß bei gleichem ATR mehr als das Netz.


Nebenbefunde
------------

 * **„Seitwärts“ misst vor allem die Schwelle.** Die Schwelle allein trennt seitwärts von Bewegung mit 0,658 bis 0,703.
   Seitwärts ist bei lebhaftem Markt häufiger, wie schon in N041: bei ATR 0 und 1 nur 17 und 11 %, bei ATR 3 40 %,
   ab ATR 5 mehr als die Hälfte (alle 189 Tage). Im ruhigen Markt greift der Boden von 4 Ticks, und 15 Kerzen dauern
   länger als 15 s (Median 25 s bei ATR 0, 20 s bei ATR 1, ab ATR 3 15 s), weil der Chart nur für Sekunden mit Handel
   eine Kerze anlegt.
 * **Das Stundenprofil der Läufe 1, 2 und 4 war oft abgeschnitten.** 45 Stufen zu 9 Ticks reichen ±202 Ticks um den Schlusskurs.
   Auf allen 189 Tagen hatte es bei 69 % der Beispiele Volumen in einer der beiden äußersten Stufen, Preise darüber hinaus fielen weg
   (Bild 1, lebhaft, Stunde). Das gilt auch für das Einstiegsnetz ([N042](N042-entry-model-on-3s-candles.md)).
 * 12 der 428.945 Beispiele haben im selben Tag denselben Kerzenindex (Rundung im Sample-Index, noch offen).


Schlussfolgerung
----------------

 * **Der Footprint allein zeigt keine Richtung:** 0,50 wie die Kontrolle, in jeder Tagesphase und auch bei gleichem ATR.
   Gehandelt liegt er brutto zwischen −0,07 und +0,07 Ticks je Trade (Kontrolle −0,31 bis +0,16), dazu kämen 4 Ticks Gebühr und der Spread.
 * **Über die Bewegung weiß er weniger als der ATR allein.** Was er weiß, folgt dem ATR. Bei gleichem ATR bleibt ein Rest von 0,527 (Lauf 4: 0,621),
   kleiner als das, was eine einzelne Spanne weiß, und nicht aus der Treppenform.
 * Zusammen mit N041: Weder Kurs, Volumen und Order-Flow noch die Form der Volumenprofile zeigen auf 1 s eine Richtung
   für die nächsten 15 Kerzen, die ein Netz findet.
 * Ein Label, dessen „seitwärts“ vor allem an der Schwelle hängt, misst Bewegung nur bedingt.
