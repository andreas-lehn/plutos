Kerzen ohne Maßstab: keine Richtung, Bewegung vor allem über Schwankungsbreite und Schwelle
===========================================================================================

Frage: Erkennt ein Netz in den Kerzen ein Muster, wenn es ihren Maßstab nicht sieht?

Anlass: Mit allen bisherigen Modellen haben wir mehr oder weniger eine ATR-Erkennung gebaut.
Der Footprint ohne Maßstab ([N044](N044-footprint-without-scale.md)) zeigte keine Richtung, und was er über die Bewegung wusste, folgte dem ATR.
Jetzt dasselbe mit den Kerzen: nur ihre Form, ohne Ticks.


Untersuchung
------------

 * **Daten:** Beispiele und Label von Lauf 4 ([N041](N041-run-4-direction-on-1s-candles.md)), wie in N044:
   189 Tage (02.01.–18.12.2026), 428.945 Beispiele, jeweils die erste 1-s-Kerze eines 30-s-Abschnitts.
   Label am Mittelkurs: Welche Schwelle ± max(k · ATR, 4 Ticks) berührt er in den nächsten 15 Kerzen zuerst?
   Seitwärts 40,0 %, auf 29,9 %, ab 30,1 %. Der ATR ist das Mittel von Hoch − Tief der letzten 9 Kerzen, auf ganze Ticks gerundet.
 * **Eingang:** die Kerzen der kurzen Stufe (29 Kerzen zu 1 Takt) und der langen Stufe (29 rollende Kerzen zu 5 Takten) ohne Maßstab;
   ein Takt ist hier eine 1-s-Kerze:
    - Open, High, Low, Close und Average (der genaue VWAP der Kerze) auf das Fenster skaliert: 0 = tiefstes Tief, 1 = höchstes Hoch.
      Open und Close sind die VWAPs des ersten und letzten Samples, auf 1-s-Kerzen gilt open = close = average.
    - Volumen und Delta als Anteile am Volumen des Fensters.
    - Dazu die drei Footprint-Profile aus N044, unverändert.
    - Keine Spannen, kein Order-Flow, keine Uhrzeit. ATR und Schwelle nur für die Auswertung.
 * **Netz:** `PyramidTCN` aus Lauf 4 ohne Skalare, 82.579 Parameter (Lauf 4: 129.299).
   Die Preise bleiben, wie sie sind, die Anteile werden nur z-standardisiert, jeder Eingang mit eigener Statistik.
 * **Training** wie in Lauf 4: 5 Folds aus zusammenhängenden Tagen, 8 Epochen, gewichtete Cross-Entropy.
   Kontrolle: dieselben Labels innerhalb jedes Tages gemischt. Ihre Vorhersagen enthalten die gemischten Labels.
   Epochen-Diagnose auf Fold 0 (20 Epochen): am besten nach 7 bis 11 Epochen (Bewegung 0,728),
   nach 20 Epochen 0,720 bei weiter fallendem Trainingsverlust. Der volle Lauf wiederholt Epoche 8 der Diagnose exakt.
 * **Bewertung** wie in N041: Richtung ist die AUC von p_auf − p_ab auf den Beispielen mit Bewegung,
   Bewegung die AUC von p_seitwärts für seitwärts gegen Bewegung.
 * **Gleicher ATR:** Gruppen aus gleichem Fold, gleicher Tagesphase und gleichem (gerundetem) ATR, damit auch gleicher Schwelle.
   266 Gruppen mit 414.050 Beispielen, AUC nach Größe gewichtet.
 * **Vergleichsmodelle:** Gradient Boosting auf wenigen einfachen Zahlen, out of fold mit denselben 5 Folds,
   mit und ohne p_seitwärts des Netzes oder der Kontrolle, bewertet wie das Netz bei gleichem ATR.
   Was das Netz zu einem Vergleichsmodell dazubringt, weiß es über dessen Zahlen hinaus.
   Mit bis zu 1.000 statt 200 Runden hört das Gradient Boosting nach 181 bis 272 Runden auf, mit demselben Ergebnis.
 * **Vertauschungsprüfung:** die fertigen Netze auf ihren zurückgehaltenen Tagen, je ein Eingang zwischen Beispielen
   derselben Phase und desselben ATR vertauscht. Gemessen wird der Verlust an AUC bei gleichem ATR.
 * **Code:** `window_scale` und `scaled_sequence` (hephaistos/pyramid.py), `AtrFreeNormalizer` (hephaistos/normalize.py),
   `analysis/atr_free_dataset.py`, `analysis/train_atr_free.py`.
   Vorarbeit: `VolumeProfile.average` (sample.py) und `RollingCandle.average` (chart.py) liefern den genauen VWAP;
   Kairos rundet Einstiege seitdem vorsichtig (`PositionManager.entry_price`, kairos/core.py).
   Auswertung: `eval_run4.py` aus Lauf 4, dazu `atr_free_numbers.py` (Kopie von `n044_numbers.py`), `atr_free_checks.py`,
   `atr_ratio_check.py`, `atr_free_benchmark.py`, `atr_free_benchmark_check.py`, `atr_free_benchmark_exact.py`,
   `atr_free_benchmark_volume.py`, `atr_free_permutation.py` und `volume_by_position.py` in `../data/analysis/scratchpad_backup/`.
   Ausgaben in `../data/analysis/atr_free/` (außerhalb des Repos).


Ergebnisse
----------

| AUC, 5 Folds                                  | Bewegung (seitwärts gegen Bewegung) | Richtung (auf gegen ab) |
|-----------------------------------------------|-------------------------------------|-------------------------|
| Lauf 4: Kerzen, Spannen, Order-Flow, Profile in Ticks | 0,696 bis 0,734             | 0,496 bis 0,507         |
| Schwelle des Labels allein                    | 0,658 bis 0,703                     | –                       |
| ATR allein                                    | 0,637 bis 0,689                     | –                       |
| Footprint ohne Maßstab (N044)                 | 0,602 bis 0,630                     | 0,497 bis 0,507         |
| **Kerzen ohne Maßstab**                       | **0,690 bis 0,728**                 | **0,495 bis 0,505**     |
| Kontrolle                                     | 0,503 bis 0,517                     | 0,498 bis 0,503         |
| Lauf 4 bei gleichem ATR und gleicher Phase    | 0,611 bis 0,627                     | 0,495 bis 0,508         |
| Footprint bei gleichem ATR und gleicher Phase | 0,516 bis 0,534                     | 0,496 bis 0,508         |
| **Kerzen bei gleichem ATR und gleicher Phase** | **0,613 bis 0,627**                | **0,494 bis 0,510**     |
| Kontrolle bei gleichem ATR und gleicher Phase | 0,501 bis 0,509                     | 0,497 bis 0,504         |

### Richtung

Über der Kontrolle liegt das Netz nur in Fold 1 und 4 (+0,004 / +0,005), in Fold 0, 2 und 3 darunter.
Nach dem Maßstab aus [N038](N038-pattern-recognition-on-a-pyramid.md) (in allen Folds über der Kontrolle) zählt das nicht.
Je Tagesphase, alle Folds zusammen: 0,498 (18–22 Uhr), 0,498 (22–02), 0,494 (02–06), 0,502 (06–08:20), 0,503 (10–14:45).
Die Kontrolle liegt je Phase bei 0,496 bis 0,502.

Handeln nach p_auf − p_ab wie in N041, jeweils die sichersten Beispiele je Fold, Ausstieg nach 15 Kerzen am Mittelkurs, brutto je Trade:

| Anteil                 | 100 %   | 50 %    | 10 %    | 1 %     |
|------------------------|---------|---------|---------|---------|
| Trades pro Tag         | 2.270   | 1.135   | 227     | 23      |
| Ticks brutto           | −0,002  | −0,024  | +0,105  | +0,539  |
| Ticks brutto Kontrolle | +0,008  | +0,054  | +0,159  | −0,412  |

Ein Trade streut um rund 20 Ticks (Standardabweichung 19,5). Beim sichersten 1 % ist der Standardfehler ±0,54,
und die +0,54 kommen allein aus Fold 1 (+3,89, die übrigen Folds −0,68 bis +0,01).

### Bewegung

**Bei gleichem ATR weiß das Netz so viel wie Lauf 4:** 0,619 gegen 0,621, der Footprint 0,527, die Kontrolle 0,504.
Seine Vorhersage p_seitwärts steigt mit dem ATR (Spearman +0,48 bis +0,73), bei der Kontrolle +0,33 bis +0,55,
beim Footprint waren es +0,39 bis +0,59.

**Die Spanne sieht das Netz ohne Maßstab.** Die letzten 9 Kerzen des kurzen Fensters sind genau die Kerzen des ATR
(bei 428.940 von 428.945 Beispielen). Skaliert ist ihr mittleres Hoch − Tief = ATR / Spanne des Fensters.
Bei gleichem ATR kennt das Netz damit die Spanne, und die Spanne allein weiß dort schon 0,554 (kurz) und 0,586 (lang, N044).
Das Tick-Raster der skalierten Preise ist eher nicht die Quelle: Schmale kurze Fenster (höchstens 14 Ticks, 12,0 % der Beispiele)
kommen auf 0,575, die übrigen auf 0,622 (diese Zahlen mit Gruppen ab 30 Beispielen, wie in N044).

**Vergleich mit einfachen Zahlen**, alle bei gleichem ATR und gleicher Phase:

| AUC Bewegung                                                       | alle Folds | je Fold         |
|--------------------------------------------------------------------|------------|-----------------|
| ATR und Phase (Prüfung)                                            | 0,500      | 0,500           |
| ATR, Phase, genauer ATR (ungerundet)                               | 0,535      | 0,528 bis 0,545 |
| ATR, Phase, Volumenanteil der 9 ATR-Kerzen und der letzten 2 langen Kerzen | 0,586 | 0,579 bis 0,591 |
| Spannen: ATR, Phase, Spanne des kurzen und des langen Fensters     | 0,592      | 0,575 bis 0,613 |
| Spannen und genauer ATR                                            | 0,593      | 0,576 bis 0,614 |
| Spannen, genauer ATR und die zwei Volumenanteile (7 Zahlen)        | 0,615      | 0,596 bis 0,629 |
| **Netz allein**                                                    | **0,619**  | 0,613 bis 0,627 |
| 7 Zahlen + Netz                                                    | 0,638      | 0,624 bis 0,650 |
| 7 Zahlen + Kontrolle                                               | 0,618      | 0,597 bis 0,632 |

| Was das Netz dazubringt, je Fold | + Netz                                 | + Kontrolle                     |
|----------------------------------|----------------------------------------|---------------------------------|
| zu den Spannen                   | +0,030 bis +0,049 (Mittel +0,040)      | +0,000 bis +0,012 (+0,006)      |
| zu Spannen und genauem ATR       | +0,036 bis +0,054 (+0,045)             | +0,000 bis +0,012 (+0,006)      |
| zu den 7 Zahlen                  | **+0,021 bis +0,028 (+0,024)**         | +0,000 bis +0,006 (+0,003)      |

Der ungerundete ATR erklärt das Zusatzwissen des Netzes nicht. Die zwei Volumenanteile erklären etwa die Hälfte, ein Rest bleibt.

**Worauf sich das Netz stützt** (Vertauschungsprüfung):

| vertauscht                                               | AUC bei gleichem ATR | Verlust    |
|----------------------------------------------------------|----------------------|------------|
| nichts                                                   | 0,619                | –          |
| **Volumenanteile, beide Fenster**                        | 0,538                | **−0,081** |
| langes Fenster                                           | 0,552                | −0,067     |
| Preise (Open, High, Low, Close, Average), beide Fenster  | 0,565                | −0,054     |
| kurzes Fenster                                           | 0,579                | −0,040     |
| Delta-Anteile, beide Fenster                             | 0,599                | −0,020     |
| alle drei Profile                                        | 0,608                | −0,011     |
| alles (Prüfung)                                          | 0,502                | −0,117     |

Die Volumenanteile kosten in jedem Fold mehr als die Preise (−0,066 bis −0,095 gegen −0,049 bis −0,059).
Die Verluste addieren sich nicht: Die Eingänge wirken zusammen, wer das Volumen vertauscht, trennt es auch von den Preisen.
Eingänge, die sich überschneiden (das kurze Fenster liegt im langen, die Profile enthalten Ähnliches wie die Kerzen), werden unterschätzt.

**Was im Volumen steckt** (Bild 1): Vor einer Bewegung tragen die 9 Kerzen des ATR weniger vom Volumen des Fensters,
29,23 % statt 31,67 % vor seitwärts (−2,43 Prozentpunkte, je Fold −2,19 bis −2,57). Die älteren Kerzen tragen mehr, bis +0,2 Prozentpunkte je Kerze.
Die Stufe liegt genau an der Grenze des ATR-Fensters: Kerze −9 −0,04, Kerze −8 −0,29 Prozentpunkte.
Im langen Fenster dasselbe: Die letzten 3 Kerzen (Takt −14 bis 0) tragen 1,16 Prozentpunkte weniger (je Fold −1,01 bis −1,29).

Bei gleichem ATR war der Markt vor einer Bewegung also vorher lebhafter als in den 9 Kerzen des ATR.
Die Schwelle k · ATR ist dann niedrig, gemessen an dem, was der Markt kurz vorher gemacht hat, und der Kurs überschreitet sie leichter.

![Volumenanteil je Kerze vor Bewegung und vor seitwärts](resources/N045-figure-1.png)

Bild 1: Volumenanteil je Kerze, Bewegung minus seitwärts, bei gleichem ATR und gleicher Phase, in Prozentpunkten.
Dick: alle Folds, dünn: die 5 Folds einzeln. Grau: die Zeit der 9 Kerzen des ATR.


Nebenbefunde
------------

 * **Die einfachen Zahlen verlieren übers Jahr, das Netz nicht.** Die Spannen kommen bei gleichem ATR in Fold 0 auf 0,613, in Fold 4 auf 0,575,
   das Netz bleibt bei 0,613 bis 0,627. In Fold 0 und 1 sind die 7 Zahlen besser als das Netz, ab Fold 2 schlechter.
   Vermutung: Spannen in Ticks bedeuten etwas anderes, wenn der Markt übers Jahr lebhafter wird; die Sicht ohne Maßstab überträgt sich besser.
 * **Die Kontrolle kennt das Niveau des Tages.** Gegen die echten Labels liegt sie bei gleichem ATR unter 0,5 (0,433 bis 0,476).
   Vermutung: Ein ruhiger Moment an einem lebhaften Tag ist eher eine Pause, danach bewegt sich der Kurs mehr.
 * Die Entscheidungskerze trägt 4,6 bis 4,7 % vom Volumen des kurzen Fensters statt im Mittel 3,45 %. Warum, ist offen.


Schlussfolgerung
----------------

 * **Kerzen ohne Maßstab zeigen keine Richtung:** 0,50 wie die Kontrolle, in jeder Tagesphase und bei gleichem ATR.
   Gehandelt ist das Ergebnis Zufall und läge ohnehin weit unter 4 Ticks Gebühr und dem Spread.
 * **Über die Bewegung weiß das Netz mehr als der ATR**, bei gleichem ATR so viel wie Lauf 4 mit Spannen und Order-Flow (0,619 / 0,621)
   und viel mehr als der Footprint (0,527).
 * **Das meiste davon ist wieder Schwankungsbreite:** wie weit das Fenster im Verhältnis zum ATR gelaufen ist,
   und ob die 9 Kerzen des ATR ruhiger sind als die Zeit davor. Dann ist die Schwelle des Labels niedrig.
   Ein einfaches Modell aus 7 Zahlen kommt auf 0,615, das Netz auf 0,619.
 * Ein Rest von etwa +0,02 bleibt ungeklärt. Offen: die Volumenanteile aller 58 Kerzen im Vergleichsmodell.
 * Zusammen mit N044: Ein großer Teil dessen, was ein Netz über die Bewegung lernt, ist die Ungenauigkeit einer Schwelle aus 9 Kerzen.
   Ein Muster, das eine Richtung zeigt, findet es auch in den Kerzen ohne Maßstab nicht.
