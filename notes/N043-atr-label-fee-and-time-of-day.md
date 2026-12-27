Was der ATR misst: Label, Gebühr und Uhrzeit
==============================================

In allen bisherigen Modellen standen `atr` und `index` (Uhrzeit) oben,
im Gradient Boosting ([N035](N035-feature-rework.md)) wie im Einstiegsnetz ([N042](N042-entry-model-on-3s-candles.md)).
Die Uhrzeit sah nach Auswendiglernen aus. Daraus ergaben sich vier Fragen:

 1. Ist der ATR das Einzige, was die Modelle gefunden haben?
 2. Hängt die Wirkung des ATR am Label?
 3. Lässt sich mit dem ATR belegen, dass Kairos Bewegung braucht, ein sehr dynamischer Markt aber unberechenbar ist?
    Deshalb sperren wir den Nasdaq-Start. Wo lägen die Schwellen?
 4. Hängen Uhrzeit und ATR zusammen?


Untersuchung
------------

 * **Daten:** die Kandidaten des Einstiegsmodells auf 3 s aus [N042](N042-entry-model-on-3s-candles.md):
   583.355 Kerzen mit genau einer Vorbedingung (40 % je Tag) auf den 192 Trainings- und Eval-Tagen,
   dazu die Vorhersagen des Netzes auf den zurückgehaltenen Tagen der 5 Folds.
   Kandidaten gibt es nur außerhalb der Zeitsperren: 17–18, 08:20–10:00 und 14:45–16:00 Uhr Chicago fehlen.
 * **ATR:** mittlere Spanne der letzten 9 Kerzen (`average_range(9)`), auf 3 s also 27 s, in Ticks.
 * **Ergebnis:** brutto in Ticks je Kontrakt. Einstieg zum Open der nächsten Kerze, Ausstieg am aktiven Stop,
   auf Tradepreisen ohne Spread.
 * **Risiko:** Abstand vom Einstieg zum Stop in Ticks. **R** = Ergebnis / Risiko, **Gebühr in R** = 4 / Risiko.
 * **Positionsgröße** wie in Kairos: min(160 // (Risiko + 4), 10) Kontrakte, netto je Trade = Kontrakte × (Ergebnis − 4).
 * **Einfache Modelle:** Gradient Boosting auf einzelnen Größen, auf denselben Folds wie das Netz.
 * Fünftel des ATR und die Ränder (je 1, 2 und 5 % unten und oben) werden innerhalb jedes Folds gebildet.
 * Der ATR ist auf ganze Ticks gerundet. An einer Grenze entscheidet bei gleichem Wert das Datum (frühere Tage zuerst).
   Das trifft vor allem die untersten Prozente: In Fold 0 haben 1,9 % der Kandidaten ATR 1, in Fold 4 nur 0,4 % höchstens ATR 2.
   Nach ganzen ATR-Werten gerechnet bleibt das Bild gleich (R netto −2,05 bei ATR 1, −1,38 bei ATR 2, −0,84 bei ATR 3).
 * Kandidaten sind keine nachgespielten Trades: Benachbarte Kandidaten gehören oft zum selben Trade.
 * Auswertung: `n043.py` (Ausgabe `n043.log`), Ränder des ATR `n043_edges.py` (Ausgabe `n043_edges.log`),
   Stundenwerte `atr_bands.py`, alle in `../data/analysis/scratchpad_backup/` (außerhalb des Repos).


Ergebnisse
----------

### Das Netz hat nur den ATR gelernt

| AUC, Label Ergebnis > Risiko | Fold 0 | Fold 1 | Fold 2 | Fold 3 | Fold 4 | Mittel    |
|------------------------------|--------|--------|--------|--------|--------|-----------|
| Netz                         | 0,532  | 0,521  | 0,514  | 0,513  | 0,511  | **0,518** |
| nur ATR                      | 0,528  | 0,521  | 0,511  | 0,516  | 0,511  | **0,517** |
| nur Uhrzeit                  | 0,512  | 0,510  | 0,502  | 0,507  | 0,511  | 0,508     |
| ATR + Uhrzeit                | 0,528  | 0,520  | 0,506  | 0,511  | 0,510  | 0,515     |
| ATR + Risiko in ATR          | 0,536  | 0,531  | 0,519  | 0,525  | 0,516  | 0,525     |

Die Kontrolle mit gemischten Labels liegt bei 0,502 (N042).
Die Vorhersage des Netzes folgt dem ATR: Rangkorrelation je Fold −0,84, −0,85, −0,81, −0,78, −0,66, je ruhiger, desto höher.
Seine besten 10 % haben im Mittel 3,6 Ticks ATR und 4,7 Ticks Risiko, alle Kandidaten 9,9 und 12,9.

### Das Label bestimmt, wohin der ATR zeigt

| ATR-Fünftel | ATR  | Risiko | Ergebnis > Risiko | Ergebnis > 4 Ticks | brutto je Kontrakt |
|-------------|------|--------|-------------------|--------------------|--------------------|
| 1 ruhig     | 3,9  | 5,2    | **18,9 %**        | 19,8 %             | +1,06              |
| 2           | 6,3  | 8,3    | 17,6 %            | 22,7 %             | +0,96              |
| 3           | 8,5  | 11,1   | 16,9 %            | 24,0 %             | +0,88              |
| 4           | 11,4 | 14,9   | 16,7 %            | 25,2 %             | +0,72              |
| 5 lebhaft   | 19,4 | 25,3   | 16,4 %            | **27,0 %**         | +0,65              |

Das Label in R bevorzugt ruhige Märkte, das absolute Label lebhafte.
In Ticks je Kontrakt ist kein Fünftel besser als das ruhigste, und alle liegen weit unter der Gebühr von 4 Ticks.

### Bewegung und Dynamik

| ATR-Bereich   | ATR  | Win Rate brutto | brutto je Kontrakt | R brutto | Gebühr in R | R netto   | netto je Trade mit Positionsgröße |
|---------------|------|-----------------|--------------------|----------|-------------|-----------|-----------------------------------|
| unterstes 1 % | 1,7  | 37,7 %          | +0,98              | +0,56    | 2,18        | **−1,63** | −30,2                             |
| unterste 2 %  | 2,0  | 35,9 %          | +0,89              | +0,47    | 1,95        | −1,48     | −31,1                             |
| unterste 5 %  | 2,6  | 34,5 %          | +0,89              | +0,38    | 1,58        | −1,20     | −31,1                             |
|  0 -  20 %    | 3,9  | 33,0 %          | +1,06              | +0,29    | 1,08        | −0,79     | −29,3                             |
| 20 -  40 %    | 6,3  | 30,8 %          | +0,96              | +0,15    | 0,60        | −0,45     | −29,6                             |
| 40 -  60 %    | 8,5  | 30,4 %          | +0,88              | +0,10    | 0,44        | −0,34     | −28,6                             |
| 60 -  80 %    | 11,4 | 30,2 %          | +0,72              | +0,06    | 0,32        | −0,26     | −26,2                             |
| 80 - 100 %    | 19,4 | 30,4 %          | +0,65              | +0,04    | 0,20        | −0,17     | −19,4                             |
| oberste 5 %   | 28,5 | 30,7 %          | +0,73              | +0,02    | 0,14        | −0,11     | −14,1                             |
| oberste 2 %   | 35,7 | 31,0 %          | +0,37              | +0,01    | 0,11        | −0,10     | −13,1                             |
| oberstes 1 %  | 42,0 | 31,6 %          | +1,02              | +0,01    | 0,09        | **−0,08** | −10,0                             |

 * Im ruhigsten Fünftel kostet die Gebühr mehr als das ganze Risiko, im untersten 1 % mehr als das Doppelte.
   13 % aller Kandidaten haben höchstens 4 Ticks Risiko, 60 % bekommen die Obergrenze von 10 Kontrakten.
 * Vor der Gebühr sinkt der Vorteil mit dem ATR auf null, das Ergebnis wird Zufall. Schlechter als Zufall wird es nicht.
 * R netto steigt ohne Ausnahme mit dem ATR.
   Mit Positionsgröße bleibt der Verlust in den unteren drei Fünfteln bei −28,6 bis −29,6 Ticks je Trade, erst darüber sinkt er.

### Nach Tageszeit (Chicago):

| Zeit              | Kandidaten | ATR  | brutto je Kontrakt | R netto | netto je Trade mit Positionsgröße |
|-------------------|------------|------|--------------------|---------|-----------------------------------|
| Nacht 18–02       | 233.050    | 8,0  | +0,93              | −0,50   | −27,5                             |
| darin 22–24       | 55.346     | 6,4  | +0,84              | −0,62   | −29,4                             |
| Europa 02–08:20   | 188.888    | 8,8  | +0,89              | −0,39   | −27,3                             |
| darin 08:00–08:20 | 10.900     | 10,5 | −0,01              | −0,35   | −31,4                             |
| USA 10–14:45      | 161.417    | 13,8 | +0,69              | −0,27   | −24,5                             |
| darin 10–11       | 35.194     | 17,3 | +0,64              | −0,20   | −21,0                             |

Die Stunde 10–11 direkt nach der Sperre zum Nasdaq-Start hat den höchsten ATR und das beste R netto aller Stunden.
Die 20 Minuten vor der Sperre sind brutto die schlechteste Zeit, bei mittlerem ATR und wenigen Kandidaten.

### Uhrzeit und ATR

| Maß                                              | Wert  |
|--------------------------------------------------|-------|
| Rangkorrelation Uhrzeit–ATR, alle Kandidaten     | +0,29 |
| Rangkorrelation innerhalb eines Tages (Median)   | +0,40 |
| Schwankung von log ATR, erklärt durch die Stunde | 22 %  |
| erklärt durch den Tag                            | 34 %  |
| erklärt durch Tag und Stunde zusammen            | 73 %  |
| innerhalb eines Tages erklärt durch die Stunde   | 35 %  |

Der Logarithmus sorgt dafür, dass eine Verdopplung im ruhigen Markt so viel zählt wie im lebhaften.

Zusammen mit dem ATR bringt die Uhrzeit nichts (0,515 gegen 0,517, Tabelle oben), in Fold 1 bis 4 wird es sogar schlechter.
Was das Modell aus der Uhrzeit zusätzlich lernt, gilt in anderen Monaten nicht.
Das passt zu N035: Die Trefferquoten der einzelnen Stunden korrelierten zwischen den beiden Hälften der Tage nicht (−0,03).


Schlussfolgerung
----------------

 * **Der ATR ist das Einzige, was die Modelle bisher gefunden haben.**
   Das Einstiegsnetz ist im Kern ein umgekehrter ATR.
   Die Uhrzeit ist vor allem sein Stellvertreter: Die US-Zeit ist lebhafter als die Nacht.
 * **Das Label bestimmt, in welche Richtung der ATR wirkt.**
   „Ergebnis > Risiko“ bevorzugt ruhige Märkte, „Ergebnis > 4 Ticks“ lebhafte. Keines misst, was in Ticks verdient wird.
 * **Ohne Bewegung frisst die Gebühr alles: belegt.**
   Kairos rechnet alle Grenzen in ATR, die Gebühr ist fest.
   Die Lebhaftigkeit des Markts ist bei den Einstiegen deshalb nicht berücksichtigt.
 * **Ein zu dynamischer Markt schadet: mit diesen Daten nicht belegt.** Es gibt keine obere Schwelle.
   Der Nasdaq-Start selbst fehlt wegen der Zeitsperre.
   Die Simulation füllt Stops genau am Stoppreis und ist in schnellen Märkten deshalb zu optimistisch.
 * **Kein ATR-Bereich deckt die Gebühr.** Lebhaftigkeit zu berücksichtigen halbiert den Verlust je Trade
   (mit Positionsgröße −26,6 über alle, −13,1 in den obersten 2 %), Gewinn entsteht nicht.
 * **Messlatte für künftige Modelle ist der ATR allein,** nicht nur die gemischte Kontrolle.
