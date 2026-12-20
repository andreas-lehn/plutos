Handelssperre bei Seitwärtsmarkt und Kairos ohne Modell
=========================================================

In [N033](N033-labeling-and-limits-of-price-features.md) haben wir festgestellt,
dass unser Modell in den Kursdaten keine Richtung findet.
Die Erfahrung mit den algorithmischen Tradern
(siehe [N021](N021-yesterdays-weather-simplified.md) und [N022](N022-turning-point-overlap.md))
hat gezeigt,
dass sich durch das Handeln in Seitwärtsphasen große Verluste kumulieren
und kaum Gewinn-Trades dabei sind.
Wenn sich der Markt seitwärts bewegt,
ist es deshalb oft besser, gar nicht zu handeln.

Auch Kairos verliert in Seitwärtsphasen Geld.
Er gewinnt dort zwar genauso oft, aber die Gewinne sind zu klein:

| Kairos ohne Modell, 44 Tage | Markt seitwärts | Markt in Bewegung |
|-----------------------------|-----------------|-------------------|
| Trades                      | 3877 (70 %)     | 1681 (30 %)       |
| Win Rate                    | 30 %            | 31 %              |
| Gewinn / Verlust brutto     | 66 / -28 Ticks  | 108 / -42 Ticks   |
| **netto pro Trade**         | **-4,6 Ticks**  | **+0,9 Ticks**    |
| netto insgesamt             | -17697 Ticks    | +1442 Ticks       |

Seitwärts bedeutet hier: Die Value Area der letzten Stunde ist beim Einstieg schmaler als 200 Ticks (siehe unten).
Die Werte gelten pro Kontrakt und nach Gebühren.

Ein Ansatz für algorithmisches Trading, der im Internet häufig genannt wird
(z.B. beim [Average Directional Index](https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/average-directional-index-adx)),
ist ein zweistufiges Vorgehen:

 1. **Passiert etwas im Markt?**
    Gibt es eine Bewegung im Markt oder läuft er seitwärts?
    Konkret: Kann Kairos in der aktuellen Situation Geld verdienen, wenn er auf der richtigen Seite einsteigt?
 2. **In welche Richtung geht es?**
    Auf welcher Seite muss Kairos einsteigen? Long oder Short?

So etwas Ähnliches werden wir jetzt auch machen,
indem wir Kairos den Handel in Seitwärtsphasen mit einer Sperre verbieten.


Erkennen einer Seitwärtsphase
-------------------------------

Grundlage ist das Volumenprofil der letzten Stunde (100 Kerzen zu 36 s, `MarketModel.poc_chart`).
Seine Value Area ist der Preisbereich, in dem 70 % des Volumens gehandelt wurden.
Ist sie schmal, tritt der Markt auf der Stelle.
Ist sie breit, ist er in Bewegung.

Kairos steigt nicht ein, wenn

 * die Value Area der letzten Stunde schmaler als **200 Ticks** (50 Punkte) ist (`MIN_VALUE_AREA_WIDTH`),
 * die Session noch keine Stunde alt ist: erst dann ist das Profil vollständig (bisher 15 Minuten),
 * eine der bisherigen Sperrzeiten gilt (08:20 - 10:00 und 14:45 - 16:00 Uhr Chicago).

Realisiert wird das über eine Sperre analog zu den bereits bestehenden Handelssperren.
Eine offene Position läuft normal weiter, auch wenn sie in eine Sperre hineinläuft.

### Warum 200 Ticks?

Das Maß ist die nötige Trefferquote:
Wie oft müsste die Richtung stimmen, damit Kairos nach Gebühren bei null landet?

|                          | schmaler als 200 Ticks | ab 200 Ticks |
|--------------------------|------------------------|--------------|
| 38 Trainings-/Eval-Tage  | 60 %                   | 50 %         |
| 6 Testtage               | 66 %                   | 55 %         |

Einen scharfen Knick gibt es nicht: Je breiter die Value Area, desto besser.
200 Ticks sind ein Kompromiss, denn es bleibt nur noch knapp ein Drittel der möglichen Einstiege übrig.
Gewählt haben wir die Grenze auf den 38 Tagen. Auf den Testtagen hat sie sich bestätigt.


Kairos ohne Modell
--------------------

Um die Wirksamkeit der Sperre zu demonstrieren,
kann Kairos jetzt auch ohne Modell handeln,
indem `P_THRESHOLD_LONG = P_THRESHOLD_SHORT = 0` gesetzt wird.
Kairos steigt dann immer ein, wenn seine Vorbedingung für genau eine Seite erfüllt ist.
Sind Long und Short zugleich möglich, steigt er nicht ein.


Wirkung der Sperre
-------------------

Die folgende Tabelle zeigt die Wirkung der Sperre.
Ausgewertet wurden alle 44 Tage, pro Kontrakt und nach Gebühren (4 Ticks):

|                         | ohne Seitwärts-Sperre | mit Seitwärts-Sperre |
|-------------------------|-----------------------|----------------------|
| Trades pro Tag          | 126                   | 43                   |
| Win Rate                | 30 %                  | 31 %                 |
| Gewinn / Verlust brutto | 79 / -33 Ticks        | 104 / -41 Ticks      |
| **netto pro Trade**     | **-2,9 Ticks**        | **0,0 Ticks**        |
| netto pro Tag           | -369 Ticks            | +1 Tick              |

Die 0,0 Ticks sind mit einer Schwankungsbreite von -3,0 bis +3,0 behaftet (90 %).

38 dieser Tage haben wir auch benutzt, um die Grenze von 200 Ticks zu wählen.
Die 6 Testtage waren daran nicht beteiligt. Auch dort wirkt die Sperre:

| nur die 6 Testtage      | ohne Seitwärts-Sperre | mit Seitwärts-Sperre |
|-------------------------|-----------------------|----------------------|
| Trades pro Tag          | 127                   | 44                   |
| **netto pro Trade**     | **-3,4 Ticks**        | **-0,9 Ticks**       |
| netto pro Tag           | -430 Ticks            | -39 Ticks            |

Die 6 Testtage im Einzelnen, mit Sperre und Positionsgröße (`plutos estimate`).
**Achtung:** Die Tabelle ist brutto. Nach Abzug der Gebühren (`fee`) werden aus +754 Ticks **-2422 Ticks**.

    chart         trades    wins  losses  win_rate  ticks  total    fee  p_factor  max_win  max_loss
    2026-09-15        24       6      18     25.00    -25   -270    368    0.8492      744      -150
    2026-09-23        20       6      14     30.00   -149    383    244    1.2502      665      -140
    2026-10-01        83      24      59     28.92   1100    363    916    1.0633      756      -174
    2026-10-09        20       5      15     25.00   -166   -858    352    0.4461      332      -204
    2026-10-19        46      13      33     28.26   -618   -926    480    0.7045      830      -144
    2026-10-27        69      25      44     36.23    672   2062    816    1.4723     1080      -165
    total            262      79     183     30.15    814    754   3176    1.0417     1080      -204

`ticks` gilt für einen Kontrakt, `total` für die tatsächliche Zahl der Kontrakte.
Mit nur einem Kontrakt pro Trade wären es netto -234 Ticks gewesen (-0,9 pro Trade).


Und mit Modell?
-----------------

Wir haben das Modell mit der neuen Sperre neu trainiert.
Long hatte keine Vorhersagekraft und wurde abgeschaltet, Short sah auf den Eval-Tagen gut aus.
Auf den Testtagen fiel das Modell durch:

| Testtage, netto          | Trades | pro Trade und Kontrakt |
|--------------------------|--------|------------------------|
| Kairos ohne Modell       | 262    | -0,9 Ticks             |
| nur Short, ohne Modell   | 238    | -6,3 Ticks             |
| nur Short, mit Modell    | 70     | -12,1 Ticks            |

Auch zufällig ausgewählte Short-Einstiege waren im Mittel besser (-6,9 Ticks).
Das Modell bleibt deshalb vorerst abgeschaltet.


Schlussfolgerung
------------------

 * **Die Sperre hilft.** Sie ist der erste Baustein, der sich auch auf den Testtagen bestätigt hat.
 * **Kairos trägt sich mit einem Kontrakt gerade selbst**, ganz ohne Vorhersage.
   Schon ein kleiner echter Vorteil bei der Richtung brächte uns ins Plus.
 * **Neue Messlatte:** Jedes Modell und jede Regel muss Kairos ohne Modell schlagen.
 * **Die Positionsgröße verschlechtert das Ergebnis.** Warum, ist noch zu klären.
 * Die Testtage sind verbraucht. Die nächste unabhängige Prüfung ist erst mit neuen Tagen möglich.
