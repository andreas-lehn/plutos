Überarbeitung der Features
============================

**Stand: in Arbeit.** Diese Notiz entsteht parallel zur Entwicklung.

In [N033](N033-labeling-and-limits-of-price-features.md) haben wir festgestellt,
dass unser Modell in den Kursdaten kaum etwas findet, das bei der Wahl der Richtung hilft.
Bevor wir neue Datenquellen erschließen, überarbeiten wir die bestehenden 13 Features.
Vielleicht steckt in ihnen mehr, als das Modell in der jetzigen Form erkennen kann.

Es geht hier nur um das Modell. Gewinn, Gebühren und Positionsgröße bleiben außen vor.


Was messen wir?
-----------------

Das Modell soll gute Einstiege von schlechten unterscheiden.
Wie gut es das kann, messen wir mit der **AUC** (Area Under the Curve).

Das Modell gibt jedem möglichen Einstieg einen Wert zwischen 0 und 1:
Für wie wahrscheinlich hält es, dass der Einstieg das Ziel erreicht?
Für die AUC bildet man **alle** Paare aus einem Einstieg, der das Ziel erreicht hat (gut),
und einem, der es verfehlt hat (schlecht).
Die AUC ist der Anteil der Paare, in denen der gute Einstieg den höheren Wert bekommen hat:

 * 0,5 bedeutet Raten
 * 1,0 bedeutet eine perfekte Unterscheidung

Ein Beispiel mit fünf Einstiegen, sortiert nach dem Wert des Modells:

| Rang | Wert des Modells | Ziel erreicht? |
|------|------------------|----------------|
| 1    | 0,31             | ja             |
| 2    | 0,27             | nein           |
| 3    | 0,22             | ja             |
| 4    | 0,18             | nein           |
| 5    | 0,12             | nein           |

Aus 2 guten und 3 schlechten Einstiegen ergeben sich 6 Paare.
Der gute auf Rang 1 liegt vor allen drei schlechten, der gute auf Rang 3 nur vor zweien.
Das sind 5 von 6 Paaren, die AUC ist also 5/6 = 0,83.

Der Zufall spielt bei der Berechnung keine Rolle. Er hilft nur beim Deuten:
Die AUC ist auch die Wahrscheinlichkeit,
dass in einem zufällig herausgegriffenen Paar der gute Einstieg vorne liegt.

### Warum nicht eine andere Messgröße?

| Messgröße                   | Problem                                                                      |
|-----------------------------|------------------------------------------------------------------------------|
| Trefferquote aller Aussagen | Wer bei Short immer "kein Ziel" sagt, liegt schon zu 82 % richtig            |
| Precision / Recall          | hängt von einer Schwelle ab, die wir erst festlegen müssten                  |
| Log-Loss                    | schwer zu deuten, hängt auch von der Höhe der Wahrscheinlichkeiten ab        |

Die AUC hat eine Schwäche: Sie bewertet die Reihenfolge aller Einstiege.
Gemeint ist die Rangfolge nach dem Wert des Modells wie im Beispiel oben, nicht die zeitliche Reihenfolge.
Ob das Modell die Ränge ganz unten richtig sortiert, zählt für die AUC genauso viel wie oben.
Handeln würden wir aber nur die am höchsten bewerteten Einstiege.
Als **Kontrollwert** dient deshalb die Zielquote der besten 10 %:
Welcher Anteil der Einstiege, die das Modell am höchsten bewertet, erreicht das Ziel?
Beide Größen beruhen auf derselben Rangfolge:
Die AUC betrachtet die ganze Liste, die Zielquote der besten 10 % nur ihren Anfang.

### Wie messen wir?

 * Grundlage sind die 38 Trainings- und Eval-Tage.
   Die 6 Testtage bleiben außen vor (siehe unten).
 * 5-fache Kreuzvalidierung:
   Die 38 Tage werden zufällig in 5 Gruppen zu 7 oder 8 Tagen eingeteilt. Ein Tag bleibt dabei immer ganz.
   Jede Gruppe wird von einem Modell bewertet, das nur mit den anderen vier Gruppen trainiert wurde.
   So wird jeder Tag genau einmal bewertet, und zwar von einem Modell, das ihn nicht kennt.
   Die AUC wird für jede Gruppe einzeln berechnet und dann gemittelt.
 * 100 Bäume der Tiefe 3, Lernrate 0,01, gemittelt über 5 Startwerte des Zufallsgenerators.
 * Short und Long werden getrennt betrachtet.

### Warum nicht auf den Testtagen messen?

Mit den Testtagen wurde zwar nie trainiert, aber wir haben ihre Ergebnisse schon mehrfach gesehen
und danach entschieden, wie es weitergeht.
Wählen wir auf ihnen jetzt auch noch die Features aus,
suchen wir uns die Variante, die zufällig zu diesen 6 Tagen passt.
Dann sind sie keine unabhängige Prüfung mehr.
Unbekannte Tage brauchen wir trotzdem, und die liefert die Kreuzvalidierung:
38 Tage statt 6, das Ergebnis hängt also auch weniger am Zufall.

Das Label bleibt während der ganzen Überarbeitung unverändert:
Ein Einstieg erreicht das Ziel, wenn Kairos damit mehr als das eingegangene Risiko verdient hätte
(siehe [N033, "Das optimale Label"](N033-labeling-and-limits-of-price-features.md#das-optimale-label)).
Würden wir es ändern, wären die Ergebnisse nicht mehr vergleichbar.

### Wann ist es eine Verbesserung?

Wir ändern immer nur eine Sache und vergleichen mit denselben 5 Gruppen.
Eine Änderung gilt als Verbesserung, wenn

 1. die AUC in mindestens 4 der 5 Gruppen steigt und
 2. der Anstieg größer ist als seine zufällige Schwankung
    (90-%-Bereich, ermittelt durch wiederholtes zufälliges Ziehen der Tage).

Die Zielquote der besten 10 % darf dabei nicht schlechter werden.

### Wann fällt ein Feature weg?

**Weniger ist mehr.** Ein Feature fällt auch dann weg, wenn das Modell ohne es geringfügig schlechter wird.
Als geringfügig gilt ein Rückgang der AUC um höchstens 0,005.

Dahinter steht die umgekehrte Frage:
Wäre das Feature noch nicht drin, würde uns die erzielte Verbesserung dazu bewegen, es hinzuzufügen?

Je mehr Varianten wir ausprobieren, desto eher sieht eine davon zufällig gut aus.
Das Endergebnis muss sich deshalb auf neuen Tagen bestätigen.


Referenz: die Original-Features
---------------------------------

|                          | Short              | Long               |
|--------------------------|--------------------|--------------------|
| mögliche Einstiege       | 22149              | 22162              |
| **AUC**                  | **0,535**          | **0,502**          |
| AUC, 90-%-Bereich        | 0,520 - 0,550      | 0,484 - 0,519      |
| AUC der 5 Gruppen        | 0,51 - 0,56        | 0,48 - 0,52        |
| Zielquote aller Einstiege| 18,0 %             | 15,4 %             |
| Zielquote der besten 10 %| 19,3 %             | 16,0 %             |

Die **Zielquote** ist der Anteil der Einstiege, die das Ziel erreichen:

 * *Zielquote aller Einstiege:* Bei Short erreichen 3979 von 22149 Einstiegen das Ziel, das sind 18,0 %.
   Diese Quote bekäme man auch, wenn man Einstiege auswürfelt.
 * *Zielquote der besten 10 %:* Wir nehmen nur die 10 % der Einstiege, die das Modell am höchsten bewertet.
   Bei Short sind das 2215, und 428 davon erreichen das Ziel (19,3 %).
   Ausgewürfelt wären es rund 398 gewesen.

Das Modell hilft nur, wenn die zweite Quote deutlich über der ersten liegt.
Bei Short bringt es gerade einmal 30 Treffer mehr. So ein Unterschied kann auch Zufall sein.

Long ist nicht von Raten zu unterscheiden.
Short liegt etwas über 0,5, aber der Nutzen für die besten 10 % ist nicht belegt.

Die wichtigsten Features sind bei Short `index` (20 %) und `atr` (12 %), bei Long ebenfalls (14 % und 12 %).
Beide sagen nichts über die Richtung.


Maßnahmen
-----------

### `index` entfernen? Nein, er bleibt vorerst

**Begründung für den Versuch:** `index` ist die Nummer der Kerze, also die Uhrzeit.

 * Für das Feature spricht: Der Markt verhält sich je nach Tageszeit anders.
 * Gegen das Feature spricht: Das Modell könnte sich Uhrzeiten merken, zu denen an den wenigen Trainingstagen zufällig etwas passiert ist.

**Messung:** Ohne `index` wird das Modell bei Short deutlich schlechter:
Die AUC fällt um 0,023 (90-%-Bereich: 0,008 bis 0,037).
Bei Long gibt es keinen nachweisbaren Unterschied.

**Deutung:** Reines Auswendiglernen ist es also nicht, sonst würde der `index` auf unbekannten Tagen nicht helfen.
Der Vorteil bleibt auch, wenn wir auf der einen Hälfte der Tage trainieren und auf der anderen messen.
Er ist dann aber kleiner (AUC 0,529 mit und 0,513 ohne `index`).

Zwei Dinge mahnen zur Vorsicht:

 * Die Zielquoten der einzelnen Stunden ähneln sich zwischen der ersten und der zweiten Hälfte der Tage nicht (Korrelation -0,03).
   Ein festes Tagesmuster ist nicht zu erkennen.
 * Bei den besten 10 % bringt der `index` nichts: Die Zielquote bei Short ist mit und ohne ihn gleich (19,3 %).

Der `index` leistet bei Short fast die ganze Arbeit: Für sich allein ist er etwa so gut wie alle 13 Features zusammen.
Die anderen zwölf liegen nahe am Raten.

**Ergebnis:** Der `index` bleibt vorerst.
Damit er nicht verdeckt, ob die anderen Features besser werden, messen wir ab jetzt **jede Änderung mit und ohne `index`**.

### `ema_slow_1` und `a_ema_slow` entfernen

**Begründung:** Beide sagen dem Modell nichts Neues.

`ema_slow_1` ist die Änderung des langsamen EMA zur Vorkerze, also seine Ableitung.
Der EMA verhält sich wie ein PT1-Glied: Seine Änderung ist proportional zum Abstand zwischen Eingang (`average`) und Ausgang (`ema_slow`).
Diesen Abstand kennt das Modell schon aus dem Feature `ema_slow`.

`a_ema_slow` ist die Änderung dieser Änderung. Darin steckt vor allem die Ableitung des Eingangs, also `average_1`.
In ATR gerechnet stimmen beide fast überein (Rangkorrelation 0,96).

**Messung:** Das Modell wird ohne die beiden nicht schlechter, weder mit noch ohne `index`:

|                    | mit beiden | ohne beide | Unterschied (90-%-Bereich)   |
|--------------------|------------|------------|------------------------------|
| Short, mit `index` | 0,535      | 0,534      | -0,000 (-0,002 bis +0,001)   |
| Long, mit `index`  | 0,502      | 0,501      | -0,001 (-0,004 bis +0,003)   |
| Short, ohne `index`| 0,512      | 0,513      | +0,001 (-0,001 bis +0,002)   |
| Long, ohne `index` | 0,508      | 0,509      | +0,000 (-0,003 bis +0,004)   |

Auch die Zielquote der besten 10 % sinkt nicht (mit `index` Short 19,3 % -> 20,0 %, Long 16,0 % -> 16,4 %).

**Ergebnis:** Beide Features sind entfernt. Die verbleibenden 11 Features sind die Referenz für den nächsten Schritt.

### Abstände in ATR ausdrücken

**Begründung:** Die Features sind relativ zum Preis definiert, damit sie stationär sind.
Sie hängen aber immer noch vom ATR ab:
Im lebhaftesten Fünftel des Marktes streuen sechs der 11 Features rund viermal so stark wie im ruhigsten.

| Feature                             | Streuung lebhaft / ruhig | nach Teilen durch ATR |
|-------------------------------------|--------------------------|-----------------------|
| `close`, `average_1`, `a_average`   | 3,7 - 4,1                | 0,9 - 1,2             |
| `ema_slow`, `swing_low`, `swing_high` | 4,5 - 4,7              | 0,9 - 1,2             |
| `impulse`                           | 1,0                      | ist schon geteilt     |
| `volume_1`, `a_volume`              | 0,6                      | nicht sinnvoll        |

Ein Entscheidungsbaum vergleicht ein Feature immer mit einem festen Wert.
Derselbe Wert bedeutet aber je nach Markt etwas anderes:
Ein Abstand von 40 Ticks entsprach in unseren Daten mal 0,7 ATR, mal 2,4 ATR.

Deshalb teilen wir die sechs Abstände und Bewegungen nicht mehr durch den Preis, sondern durch den ATR.
Dabei gilt **immer der ATR der aktuellen Kerze**, auch für die Bewegung der Vorkerze in `a_average`.
Sonst würde sich das Feature ändern, nur weil sich der ATR ändert.
`atr` selbst bleibt relativ zum Preis. Es sagt dem Modell, wie lebhaft der Markt ist.

**Messung:**

|                     | relativ zum Preis | in ATR | Unterschied (90-%-Bereich)     | besser in    |
|---------------------|-------------------|--------|--------------------------------|--------------|
| Short, mit `index`  | 0,534             | 0,542  | **+0,008** (+0,004 bis +0,012) | **5 von 5**  |
| Long, mit `index`   | 0,501             | 0,496  | -0,005 (-0,010 bis +0,001)     | 1 von 5      |
| Short, ohne `index` | 0,513             | 0,514  | +0,002 (-0,006 bis +0,009)     | 3 von 5      |
| Long, ohne `index`  | 0,509             | 0,507  | -0,002 (-0,009 bis +0,005)     | 3 von 5      |

Die Zielquote der besten 10 % steigt bei Short von 20,0 % auf 21,7 % und bleibt bei Long gleich (16,4 % -> 16,3 %).

**Deutung:** Bei Short ist das eine Verbesserung nach unserer Regel, wenn auch eine kleine.
Sie zeigt sich nur zusammen mit dem `index`. Warum, wissen wir noch nicht.
Bei Long ist kein Unterschied nachweisbar. Das Modell rät dort vorher wie nachher.

**Ergebnis:** Die sechs Features sind umgestellt.

### `impulse` entfernen

**Begründung:** `impulse` ist die Bewegung des Durchschnitts zur Vorkerze in ATR, ohne Vorzeichen.
Seit `average_1` ebenfalls in ATR angegeben wird, ist `impulse` genau der Betrag davon.

**Messung:**

|                     | mit `impulse` | ohne `impulse` | Unterschied (90-%-Bereich)   |
|---------------------|---------------|----------------|------------------------------|
| Short, mit `index`  | 0,542         | 0,542          | -0,000 (-0,002 bis +0,002)   |
| Long, mit `index`   | 0,496         | 0,496          | -0,000 (-0,002 bis +0,002)   |
| Short, ohne `index` | 0,514         | 0,514          | -0,000 (-0,001 bis +0,001)   |
| Long, ohne `index`  | 0,507         | 0,508          | +0,001 (+0,001 bis +0,002)   |

Die Zielquote der besten 10 % ändert sich mit `index` nur im Rahmen des Zufalls
(Short 21,7 % -> 21,1 %, Long 16,3 % -> 16,8 %).

**Ergebnis:** `impulse` ist entfernt. Es bleiben 10 Features:
`index`, `close`, `atr`, `ema_slow`, `swing_low`, `swing_high`, `average_1`, `volume_1`, `a_average` und `a_volume`.

### `swing_low` und `swing_high` heißen jetzt `pivot_low` und `pivot_high`

**Begründung:** Die Namen haben nicht zum Inhalt gepasst. Wir unterscheiden zwei Arten von Wendepunkten:

|           | Grundlage                               | verwendet von                              |
|-----------|-----------------------------------------|--------------------------------------------|
| **Pivot** | Durchschnitt der Kerze (`average`)      | Modell: In welche Richtung läuft der Kurs? |
| **Swing** | Tief und Hoch der Kerze (`low`, `high`) | Kairos: Wo liegt der Stop?                 |

Die beiden Features enthalten die Pivots, hießen aber wie die Swings.
Der alte Name war nur geblieben, weil die trainierten Modelle ihn erwarteten.
Da wir die Modelle ohnehin neu trainieren müssen, fällt dieser Grund weg.

**Warum verwenden wir den Durchschnitt und nicht Hoch und Tief?**
Hoch und Tief hängen oft an einem einzelnen Ausreißer.
In den Durchschnitt geht dagegen jeder gehandelte Kontrakt der Kerze ein.
Er ist weniger verrauscht und kommt der "wahren" Kursbewegung näher.
Aus demselben Grund haben wir schon beim Labeln von Trends die Durchschnittskurse verwendet
(siehe [N031](N031-labeled-chart.md)).

Kairos braucht dagegen die Swings, denn ausgestoppt wird er auch von einem Ausreißer.
Da das heutige Label auf den Trades von Kairos beruht (siehe N033), stecken die Swings über den Stop auch im Label.

**Messung:** Nicht nötig, denn nur die Namen ändern sich. Die Werte sind gleich geblieben.

**Ergebnis:** Die beiden Features sind umbenannt. Es bleibt bei 10 Features.

### `a_volume` entfernen

**Begründung:** `a_volume` sollte dem Modell helfen, das Ende eines Trends nach einem Ausverkauf zu erkennen (siehe unten).
Dort ändert sich das Volumen sehr stark.
Dafür ist es aber nicht gut geeignet:

 * Es vergleicht nur drei aufeinander folgende Kerzen miteinander.
   Auch ohne Ausverkauf schlägt es stark aus, wenn eine davon zufällig ein kleines Volumen hat.
 * Es sagt zum großen Teil dasselbe wie `volume_1` (Rangkorrelation 0,81).
 * Es weiß nichts von der Länge der Kerze und dem Trend davor. Beides gehört zum Muster.

**Messung:**

|                     | mit `a_volume` | ohne `a_volume` | Unterschied (90-%-Bereich)   |
|---------------------|----------------|-----------------|------------------------------|
| Short, mit `index`  | 0,542          | 0,542           | -0,000 (-0,002 bis +0,002)   |
| Long, mit `index`   | 0,496          | 0,496           | +0,001 (-0,001 bis +0,002)   |
| Short, ohne `index` | 0,514          | 0,515           | +0,001 (-0,000 bis +0,003)   |
| Long, ohne `index`  | 0,508          | 0,508           | -0,000 (-0,003 bis +0,002)   |

Die Zielquote der besten 10 % bleibt gleich (mit `index` Short 21,1 % -> 21,4 %, Long 16,8 % -> 16,7 %).

**Ergebnis:** `a_volume` ist entfernt. Es bleiben 9 Features:
`index`, `close`, `atr`, `ema_slow`, `pivot_low`, `pivot_high`, `average_1`, `volume_1` und `a_average`.


Prüfstand: Was tragen die 9 Features bei?
--------------------------------------------

Jedes der 9 Features wurde einzeln weggelassen.
Die Tabelle zeigt, wie sich die AUC dadurch ändert.
Eine positive Zahl bedeutet: Ohne das Feature ist das Modell besser.

| weggelassen  | Short, mit `index` | Long, mit `index` | Short, ohne `index` | Long, ohne `index` | Einschätzung                         |
|--------------|--------------------|-------------------|---------------------|--------------------|--------------------------------------|
| `index`      | **-0,027**         | +0,012            |                     |                    | wichtig für Short                    |
| `atr`        | **-0,021**         | **-0,016**        | -0,002              | -0,007             | wichtig, aber nur mit `index`        |
| `pivot_low`  | +0,001             | 0,000             | **+0,004**          | +0,002             | besser ohne                          |
| `close`      | +0,001             | +0,001            | +0,001              | -0,001             | entbehrlich                          |
| `volume_1`   | +0,001             | 0,000             | +0,001              | 0,000              | entbehrlich                          |
| `a_average`  | 0,000              | +0,001            | 0,000               | -0,001             | entbehrlich                          |
| `pivot_high` | 0,000              | -0,001            | +0,004              | +0,002             | entbehrlich                          |
| `average_1`  | -0,001             | -0,002            | -0,001              | 0,000              | knapp                                |
| `ema_slow`   | 0,000              | +0,006            | 0,000               | +0,003             | uneinheitlich                        |

Nur zwei Features tragen etwas bei: `index` und `atr`.
Beide haben mit der eigentlichen Kursbewegung nichts zu tun.

### `atr` ersetzt die fehlende Sperre

Dieser Branch zweigt von `main` ab. Die Sperre bei Seitwärtsmarkt aus N034 (Branch `market-structure`) gibt es hier nicht.
Wiederholt man die Messung nur auf den Kerzen, die diese Sperre (200 Ticks) durchlassen würde, ändert sich das Bild:

| `atr` weggelassen   | ohne Sperre | mit Sperre                    |
|---------------------|-------------|-------------------------------|
| Short, mit `index`  | -0,021      | +0,002                        |
| Long, mit `index`   | -0,016      | -0,003                        |
| Short, ohne `index` | -0,002      | +0,005                        |
| Long, ohne `index`  | -0,007      | **+0,018** (+0,003 bis +0,031) |

Ohne Sperre lernt das Modell über `atr` vor allem, ob im Markt gerade etwas los ist.
Genau das erledigt die Sperre. Mit ihr ist `atr` überflüssig, bei Long schadet er sogar.
Der `index` hilft dagegen auch mit Sperre (Short: -0,033 ohne ihn).


Steckt überhaupt eine Richtung in den Kursmerkmalen?
------------------------------------------------------

Wenn nur `index` und `atr` etwas beitragen, wie soll das Modell dann eine Richtung erkennen?
Drei Erklärungen waren denkbar:

 1. Die Messung ist blind und würde auch ein vorhandenes Signal nicht finden.
 2. Die Fragestellung versteckt die Information:
    Wir fragen nur bei Kerzen, die die Vorbedingung von Kairos erfüllen, und das Label entscheidet sich oft erst viel später.
 3. In den Kursmerkmalen steckt keine Richtung.

### Versuch A: Findet die Messung ein bekanntes Signal?

Das Modell bekommt ein zusätzliches künstliches Feature: das Label plus Rauschen.
Das Rauschen ist so stark, dass dieses Feature für sich allein nur eine AUC von 0,55 oder 0,60 erreicht.

|       | 9 Features | mit Signal (0,55) | mit Signal (0,60) |
|-------|------------|-------------------|-------------------|
| Short | 0,542      | 0,562             | 0,602             |
| Long  | 0,496      | 0,547             | 0,589             |

Schon ein schwaches Signal wird zuverlässig gefunden. **Die Messung ist nicht blind.**

### Versuch B: Kennen die Features die Richtung?

Hier spielt Kairos keine Rolle. Für jede Kerze wird gefragt:
Steigt der Kurs vom Schlusskurs aus zuerst um 1 ATR, oder fällt er zuerst um 1 ATR?
Im Mittel ist das nach 2 Kerzen entschieden, bei 2 ATR nach 8 Kerzen.

Als Kontrolle werden die Features innerhalb jedes Tages zufällig auf die Kerzen verteilt.
Die AUC weicht dann rein zufällig um etwa ±0,005 von 0,5 ab.

|                                        | 1 ATR       | 2 ATR       |
|----------------------------------------|-------------|-------------|
| alle Kerzen, 9 Features                | 0,502       | 0,514       |
| alle Kerzen, nur `index` und `atr`     | 0,505       | 0,515       |
| alle Kerzen, 7 Kursmerkmale            | 0,503       | 0,502       |
| Kontrolle: 7 Kursmerkmale, gemischt    | 0,502       | 0,501       |
| nur Kandidaten von Kairos, 7 Kursmerkmale | 0,505 - 0,511 | 0,505 - 0,507 |

Auch jedes Kursmerkmal für sich liegt zwischen 0,495 und 0,502.
Mehr Bäume (300 statt 100) ändern daran nichts.

Zum Vergleich das Label von Kairos mit den 7 Kursmerkmalen allein:
Short 0,513 (gemischt 0,501), Long 0,500 (gemischt 0,495).

**Die Kursmerkmale kennen die Richtung nicht.**
Auch auf den Kandidaten von Kairos ist es nicht anders als auf allen Kerzen.
Die Fragestellung versteckt also nichts: Es ist einfach nichts da.

Nebenbei: Nach der Vorbedingung von Kairos für Long steigt der Kurs etwas seltener zuerst um 1 ATR (47,7 % statt 49,0 % auf allen Kerzen).
Nach dem Einstiegsmuster läuft der Kurs also eher etwas zurück. Das ist nicht weiter untersucht.


Schlussfolgerung
------------------

 * Die Überarbeitung hat das Modell einfacher gemacht: 9 statt 13 Features, bei Short etwas besser (0,542 statt 0,535).
 * Erst dadurch ist klar geworden, woher das Modell seine Vorhersage nimmt:
   **Es lernt, wann Einstiege öfter gelingen (Uhrzeit, Lebhaftigkeit des Marktes), aber nicht, welche.**
 * Die Kursgeschichte der letzten Minuten, aufbereitet als Durchschnitte, EMA, Pivots und Volumen,
   enthält bei MNQ keine verwertbare Information über die Richtung.
 * Unsere Messung ist dabei nicht blind: Ein schwaches künstliches Signal findet sie zuverlässig.
 * Weitere Arbeit an diesen Features lohnt sich kaum.
   Eine Richtung muss aus Informationen kommen, die heute nicht im Modell stecken, zum Beispiel
   aus dem Orderbuch (TBBO) oder aus dem Volumenprofil.


Ideen für neue Features
-------------------------

### Trendumkehr nach einem Ausverkauf

In den Charts sieht man häufig dieses Muster:
Ein Trend endet mit einer sehr langen Kerze und einem hohen Volumen.
Danach startet ein Trend in die entgegengesetzte Richtung.
Das Modell soll dieses Muster erkennen können.

Das Muster besteht aus mehreren Teilen. Die bisherigen Features erfassen es nur unvollständig:

| Teil des Musters                        | heute im Modell?                                       |
|-----------------------------------------|--------------------------------------------------------|
| Es gab vorher einen Trend               | teilweise: Abstand zu `ema_slow` und den Pivots        |
| Die Kerze ist sehr lang                 | nein, Kandidat: `range / atr`                          |
| Das Volumen ist sehr hoch               | nur im Vergleich zur Vorkerze (`volume_1`)             |
| Die Kerze läuft in Richtung des Trends  | ja: `average_1`                                        |
| Danach dreht der Kurs                   | teilweise: `a_average` und `close`                     |

Zu klären ist, wie oft das Muster vorkommt, und ob danach wirklich öfter eine Umkehr folgt als sonst.
Nach Versuch B ist allerdings fraglich, ob sich das lohnt:
Die bisherigen Kursmerkmale sagen über die Richtung nichts aus.


Ergebnisse im Überblick
-------------------------

| Änderung                                  | Features | AUC Short | AUC Long | besser in ... von 5 Gruppen (Short / Long) | Entscheidung     |
|-------------------------------------------|----------|-----------|----------|--------------------------------------------|------------------|
| Referenz: Original-Features               | 13       | 0,535     | 0,502    |                                            |                  |
| ohne `index`                              | 12       | 0,512     | 0,508    | 1 / 2                                      | `index` bleibt   |
| ohne `ema_slow_1` und `a_ema_slow`        | 11       | 0,534     | 0,501    | 2 / 2                                      | beide entfernt   |
| Abstände in ATR                           | 11       | 0,542     | 0,496    | 5 / 1                                      | umgestellt       |
| ohne `impulse`                            | 10       | 0,542     | 0,496    | 2 / 3                                      | entfernt         |
| ohne `a_volume`                           | 9        | 0,542     | 0,496    | 3 / 3                                      | entfernt         |

Jede Zeile baut auf den übernommenen Änderungen darüber auf und wird mit ihnen verglichen.


Überprüfung auf dem Jahr 2026
-------------------------------

Mit dem Jahr 2026 als TBBO (siehe [N037](N037-contract-roll-and-data-quality.md)) haben wir den Prüfstand
unverändert auf 189 neuen Tagen wiederholt (431.477 Kerzen):
die 9 Features, 5-fache Kreuzvalidierung über Tage, 100 Bäume, 5 Seeds.

| Kairos-Label | Kandidaten | AUC 9 Features | 5 Gruppen     | ohne `index` | gemischt | 38 Tage |
|--------------|------------|----------------|---------------|--------------|----------|---------|
| Short        | 42.286     | **0,515**      | 0,485 – 0,543 | 0,513        | 0,503    | 0,542   |
| Long         | 41.848     | **0,523**      | 0,516 – 0,530 | 0,519        | 0,502    | 0,496   |

| Versuch B: Richtung | AUC 9 Features | 7 Kursmerkmale | gemischt | jedes Feature allein |
|---------------------|----------------|----------------|----------|----------------------|
| zuerst ±1 ATR       | **0,503**      | 0,504          | 0,502    | 0,496 – 0,503        |
| zuerst ±2 ATR       | **0,507**      | 0,508          | 0,503    | 0,495 – 0,505        |

„Gemischt“ ist die Kontrolle: die Features innerhalb jedes Tages zufällig auf die Kerzen verteilt.

 * **Die Kursmerkmale kennen die Richtung nicht**, auch mit fast fünfmal so vielen Tagen.
 * Beim Kairos-Label bleibt ein schwaches, aber stetiges Signal: Bei Long liegen alle 5 Gruppen über 0,5.
   Die Unterschiede zwischen Short und Long auf den 38 Tagen waren teilweise Zufall.
   Weil die Features keine Richtung kennen, sagen sie vermutlich eher, *wann* Kairos gute Bedingungen hat, als *wohin* es geht.
 * `index` trägt auf den neuen Tagen kaum noch etwas bei.
 * Diese Werte sind die Ausgangslage für neue Features aus dem Order-Flow:
   Jedes wird einzeln zu den 9 Features hinzugefügt und gegen diese Tabellen gemessen.
