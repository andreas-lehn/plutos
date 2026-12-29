Kerzen ohne Maßstab auf 12 s: keine Richtung, Bewegung fast nur Schwankungsbreite
=================================================================================

Seit [N046](N046-kairos-cadence-and-thresholds.md) ist 12 s der Basistakt von Kairos.
[N045](N045-candles-without-scale.md) lief auf 1 s.

Frage: Ändert sich das Ergebnis von N045,
wenn das Netz 12-s-Kerzen statt 1-s-Kerzen sieht?

Erwartung vorher: keine wesentliche Änderung der Erkenntnisse.


Untersuchung
------------

Alles wie in N045, nur der Takt ist 12 s statt 1 s. Was in Kerzen gezählt wird, bleibt gleich:

 * **Fenster:** 29 Kerzen zu 1 Takt (5,8 min) und 29 rollende Kerzen zu 5 Takten (je 1 min, zusammen 29 min).
   Der ATR (9 Kerzen) umfasst 108 s, das Stundenprofil 300 Kerzen.
 * **Label** wie Lauf 4 ([N041](N041-run-4-direction-on-1s-candles.md)) am Mittelkurs:
   Welche Schwelle ± max(k · ATR, 4 Ticks)
   berührt der letzte Mittelkurs je Kerze in den nächsten 15 Kerzen (180 s) zuerst?
   k je Tagesphase so, dass 40 % seitwärts sind:
   2,15 / 2,25 / 2,25 / 2,15 / 2,10 (1 s: 3,20 / 3,90 / 3,75 / 3,05 / 2,55).
   Die Schwelle liegt im Median bei 40,5 Ticks (1 s: 11,7),
   der 4-Tick-Boden greift nie (1 s: bei 15,7 % der Beispiele).
   Zählten auch Berührungen innerhalb der Kerze (Mittelkurs je Sekunde), änderten sich 9,5 % der Labels;
   wie in Lauf 4 zählt nur der letzte Mittelkurs je Kerze.
 * **Daten:**
   189 Tage (02.01.–18.12.2026), 541.098 Beispiele,
   jeweils die erste 12-s-Kerze eines 24-s-Abschnitts (2.863 je Tag).
   Seitwärts 40,1 %, auf 29,8 %, ab 30,1 %. ATR-Quartile 12 / 18 / 27 Ticks.
   Weggelassen: an 9 Tagen je eine Entscheidungskerze, deren Kerzenindex zwei Kerzen tragen.
   Ursache ist ein Rundungsfehler in `cme.sample_index`: Der Chart schließt eine Kerze eine Sekunde zu früh,
   und die letzte Sekunde beginnt eine zweite Kerze mit demselben Index. Vor dem Live-Betrieb zu beheben.
 * **Netz, Kontrolle, Bewertung, Vergleichsmodelle, Vertauschung:** wie in N045.
 * **Training** wie in N045, 8 Epochen, 5 Folds, 6,9 Stunden. Neu: die AUC nach jeder Epoche in allen Folds.
   Die Bewegung ist je Fold nach 3 bis 7 Epochen am besten, Epoche 8 liegt höchstens 0,006 darunter.
   Der Trainingsverlust fällt weiter (1,085 → 1,057),
   auf und ab fallen ab Epoche 2: Danach lernt das Netz die Trainingstage.


Ergebnisse
----------

| AUC, 5 Folds                                   | Bewegung 1 s (N045) | Bewegung 12 s       | Richtung 1 s (N045) | Richtung 12 s       |
|------------------------------------------------|---------------------|---------------------|---------------------|---------------------|
| Schwelle des Labels allein                     | 0,658 bis 0,703     | 0,546 bis 0,569     | –                   | –                   |
| ATR allein                                     | 0,637 bis 0,689     | 0,545 bis 0,568     | –                   | –                   |
| **Kerzen ohne Maßstab**                        | 0,690 bis 0,728     | **0,598 bis 0,609** | 0,495 bis 0,505     | **0,500 bis 0,507** |
| Kontrolle                                      | 0,503 bis 0,517     | 0,499 bis 0,504     | 0,498 bis 0,503     | 0,500 bis 0,506     |
| **Kerzen bei gleichem ATR und gleicher Phase** | 0,613 bis 0,627     | **0,580 bis 0,584** | 0,494 bis 0,510     | **0,499 bis 0,504** |
| Kontrolle bei gleichem ATR und gleicher Phase  | 0,501 bis 0,509     | 0,500 bis 0,504     | 0,497 bis 0,504     | 0,497 bis 0,505     |

Gleicher ATR wie in N045: Gruppen aus gleichem Fold, gleicher Tagesphase und gleichem ATR, bei 12 s 710 Gruppen mit 491.422 Beispielen.

### Richtung

Über der Kontrolle liegt das Netz nur in Fold 0 und 4 (+0,0001 / +0,0005), in Fold 1 bis 3 darunter.
Je Tagesphase, alle Folds zusammen: 0,498 (18–22 Uhr), 0,499 (22–02), 0,506 (02–06), 0,500 (06–08:20), 0,509 (10–14:45).
Die Kontrolle liegt je Phase bei 0,501 bis 0,507.
Nach der ersten Epoche lag die Richtung bei 0,509 (Kontrolle 0,505) und in 4 von 5 Folds über der Kontrolle, danach fiel sie auf 0,503.
Die Epoche nachträglich nach den zurückgehaltenen Tagen zu wählen, wäre kein fairer Test.

Handeln nach p_auf − p_ab wie in N045, jeweils die sichersten Beispiele je Fold, Ausstieg nach 15 Kerzen am Mittelkurs, brutto je Trade:

| Anteil                 | 100 %        | 50 %         | 10 %         | 1 %          |
|------------------------|--------------|--------------|--------------|--------------|
| Trades pro Tag         | 2.863        | 1.431        | 286          | 29           |
| Ticks brutto           | +0,23 ± 0,18 | +0,57 ± 0,24 | +0,77 ± 0,39 | +1,02 ± 0,96 |
| Ticks brutto Kontrolle | −0,19 ± 0,17 | −0,23 ± 0,23 | −0,67 ± 0,53 | −2,93 ± 1,39 |

± ist der Standardfehler mit den Trades eines Tages als Einheit, weil sich die Pfade überlappen (alle 24 s ein Beispiel, das 180 s vorausschaut).
Wie in N045 gerechnet, jeder Trade für sich, wäre er kleiner (±0,09 bis ±0,75). Ein Trade streut um rund 64 Ticks (1 s: 19,5).
Das Netz liegt bei 50 % und 10 % in allen Folds im Plus. Die Kontrolle, die keine Richtung kennen kann, weicht aber ebenso weit ab
(−2,1 Standardfehler beim sichersten 1 %), und +0,6 Ticks lägen weit unter 4 Ticks Gebühr und dem Spread.

### Bewegung

**Bei gleichem ATR weiß das Netz weniger als bei 1 s:** 0,583 gegen 0,619, die Kontrolle 0,501.
Seine Vorhersage p_seitwärts steigt schwächer mit dem ATR (Spearman +0,29 bis +0,36, bei 1 s +0,48 bis +0,73).
Die letzten 9 Kerzen des kurzen Fensters sind wieder genau die Kerzen des ATR, bei allen Beispielen:
Hoch − Tief der skalierten Kerzen mal Spanne ergibt den ungerundeten ATR des Charts
(größte Abweichung 0,00004 Ticks).

**Vergleich mit einfachen Zahlen** wie in N045, alle bei gleichem ATR und gleicher Phase:

| AUC Bewegung                                                               | 1 s (N045) | 12 s      | 12 s je Fold    |
|----------------------------------------------------------------------------|------------|-----------|-----------------|
| ATR und Phase (Prüfung)                                                    | 0,500      | 0,500     | 0,500           |
| ATR, Phase, genauer ATR (ungerundet)                                       | 0,535      | 0,506     | 0,501 bis 0,510 |
| ATR, Phase, Volumenanteil der 9 ATR-Kerzen und der letzten 2 langen Kerzen | 0,586      | 0,573     | 0,562 bis 0,580 |
| Spannen: ATR, Phase, Spanne des kurzen und des langen Fensters             | 0,592      | 0,554     | 0,548 bis 0,562 |
| Spannen, genauer ATR und die zwei Volumenanteile (7 Zahlen)                | 0,615      | 0,579     | 0,568 bis 0,586 |
| **Netz allein**                                                            | 0,619      | **0,583** | 0,580 bis 0,584 |
| 7 Zahlen + Netz                                                            | 0,638      | 0,587     | 0,580 bis 0,591 |
| 7 Zahlen + Kontrolle                                                       | 0,618      | 0,579     | 0,568 bis 0,586 |

| Was das Netz dazubringt, je Fold | + Netz, 12 s                      | + Netz, 1 s (N045)         | + Kontrolle, 12 s          |
|----------------------------------|-----------------------------------|----------------------------|----------------------------|
| zu den Spannen                   | +0,027 bis +0,034 (Mittel +0,031) | +0,030 bis +0,049 (+0,040) | −0,002 bis +0,002 (+0,000) |
| zu den 7 Zahlen                  | **+0,004 bis +0,012 (+0,008)**    | +0,021 bis +0,028 (+0,024) | ±0,000                     |

Die 7 Zahlen erklären fast alles, was das Netz über den ATR hinaus weiß.
Ungeklärt bleibt ein Drittel des Rests von 1 s.
Bei 12 s tragen die Volumenanteile mehr als die Spannen (0,573 gegen 0,554),
bei 1 s war es umgekehrt (0,586 gegen 0,592).
Der genaue ATR bringt fast nichts:
Bei einem ATR um 18 Ticks fällt die Rundung auf ganze Ticks kaum ins Gewicht.

**Worauf sich das Netz stützt** (Vertauschungsprüfung wie in N045):

| vertauscht                                                  | AUC 1 s (N045) | Verlust 1 s | AUC 12 s | Verlust 12 s |
|-------------------------------------------------------------|----------------|-------------|----------|--------------|
| nichts                                                      | 0,619          | –           | 0,583    | –            |
| **Volumenanteile, beide Fenster**                           | 0,538          | −0,081      | 0,540    | **−0,043**   |
| langes Fenster                                              | 0,552          | −0,067      | 0,540    | −0,043       |
| **Preise (Open, High, Low, Close, Average), beide Fenster** | 0,565          | −0,054      | 0,544    | **−0,039**   |
| kurzes Fenster                                              | 0,579          | −0,040      | 0,543    | −0,040       |
| Delta-Anteile, beide Fenster                                | 0,599          | −0,020      | 0,577    | −0,006       |
| alle drei Profile                                           | 0,608          | −0,011      | 0,580    | −0,003       |
| alles (Prüfung)                                             | 0,502          | −0,117      | 0,500    | −0,083       |

Bei 12 s wiegen Volumen und Preise etwa gleich: 
Je Fold −0,036 bis −0,047 gegen −0,031 bis −0,045, das Volumen in 4 von 5 Folds vorn.
Bei 1 s lag das Volumen in jedem Fold deutlich vorn.
Delta-Anteile und Profile tragen fast nichts mehr.
Alle Verluste sind kleiner, weil das Netz über den ATR hinaus weniger weiß.
Wie in N045 addieren sich die Verluste nicht.
Vorher geprüft: Die geladenen Netze wiederholen ihre gespeicherten Vorhersagen (größte Abweichung 3·10⁻⁸).

**Was im Volumen steckt** (Bild 1): dasselbe wie bei 1 s, etwas schwächer.
Vor einer Bewegung tragen die 9 Kerzen des ATR 30,02 % vom Volumen des kurzen Fensters statt 31,91 % vor seitwärts
(−1,88 Prozentpunkte, je Fold −1,72 bis −2,05; 1 s: −2,43).
Die älteren Kerzen tragen mehr, bis +0,13 Prozentpunkte je Kerze.
Die Stufe liegt wieder genau an der Grenze des ATR-Fensters: Kerze −9 −0,01, Kerze −8 −0,21 Prozentpunkte.
Im langen Fenster liegt sie in den letzten 2 Kerzen, der Zeit des ATR (−0,34 und −0,31 Prozentpunkte;
die letzten 3 zusammen −0,73, je Fold −0,64 bis −0,84; 1 s: −1,16).

Bei gleichem ATR war der Markt vor einer Bewegung also auch hier vorher lebhafter als in den 9 Kerzen des ATR.
Die Schwelle k · ATR ist dann niedrig, gemessen an dem, was der Markt kurz vorher gemacht hat.

![Volumenanteil je Kerze vor Bewegung und vor seitwärts, 12-s-Kerzen](resources/N047-figure-1.png)

Bild 1: Volumenanteil je Kerze, Bewegung minus seitwärts, bei gleichem ATR und gleicher Phase, in Prozentpunkten;
wie Bild 1 in N045, aber auf 12-s-Kerzen.
Dick: alle Folds, dünn: die 5 Folds einzeln. Grau: die Zeit der 9 Kerzen des ATR.


Nebenbefunde
------------

Die drei Nebenbefunde von N045 wiederholen sich bei 12 s nicht:

 * **Die einfachen Zahlen verlieren übers Jahr nicht.**
   Die Spannen kommen in Fold 0 auf 0,548, in Fold 4 auf 0,553 (1 s: 0,613 und 0,575).
   Das Netz liegt in Fold 0, 1 und 4 über den 7 Zahlen,
   in Fold 2 und 3 knapp darunter (1 s: in Fold 0 und 1 darunter, ab Fold 2 darüber).
 * **Die Kontrolle kennt das Niveau des Tages nicht.**
   Gegen die echten Labels liegt sie bei gleichem ATR bei 0,493 bis 0,513 (1 s: 0,433 bis 0,476).
 * **Die Entscheidungskerze fällt nicht auf.**
   Sie trägt 3,53 % (vor seitwärts) und 3,48 % (vor einer Bewegung) vom Volumen des kurzen Fensters,
   im Mittel sind es 3,45 % je Kerze (1 s: 4,6 bis 4,7 %).


Schlussfolgerung
----------------

 * **Wie erwartet ändert der Takt nichts Wesentliches. Keine Richtung:**
   0,50 wie die Kontrolle, in jeder Tagesphase und bei gleichem ATR.
   Gehandelt ist das Ergebnis nicht von Zufall zu unterscheiden 
   und läge ohnehin weit unter 4 Ticks Gebühr und dem Spread.
 * **Über die Bewegung weiß das Netz mehr als der ATR, aber weniger als bei 1 s**
   (bei gleichem ATR 0,583 gegen 0,619).
 * **Das ist fast nur Schwankungsbreite:**
   Ein einfaches Modell aus 7 Zahlen kommt auf 0,579.
   Ungeklärt bleiben +0,008, ein Drittel des Rests von 1 s.
   Das Netz stützt sich auf die Volumenanteile und die Preise der beiden Fenster,
   kaum auf Delta oder Footprint.
 * Der Mechanismus ist derselbe wie bei 1 s:
   Sind die 9 Kerzen des ATR ruhiger als die Zeit davor, ist die Schwelle des Labels niedrig.
 * Die drei Nebenbefunde von N045 waren Eigenheiten der 1-s-Kerzen.
