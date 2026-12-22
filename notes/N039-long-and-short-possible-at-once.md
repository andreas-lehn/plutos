Long und Short zugleich möglich
=================================

Kairos prüft an jeder Kerze für beide Richtungen eine Vorbedingung (`pre_long`, `pre_short`):
Dürfte er hier einsteigen?
Sind beide zugleich erfüllt, steigt er nicht ein, weil die Richtung unklar ist
(Kairos ohne Modell, siehe [N034](N034-sideways-lock-and-kairos-without-model.md)).

Untersucht haben wir, wie oft das vorkommt, ob dann eine Seite erfolgreich gewesen wäre
und wie viel Potenzial Kairos durch diese Regel liegen lässt.


Was genau untersucht wurde
----------------------------

 * **Daten:** 36-s-Kerzen, die 44 alten Tage (31.8. bis 30.10.2026, die Tage der Versuche mit dem Kairos-Label)
   und die 189 neuen Tage aus N034.
 * **Vorbedingung** wie im aktuellen Code (`labeler.trade_results`):
   keine Handelssperre und die Einstiegsbedingungen von `PositionManager.entry_stop_loss` erfüllt.
   Die Seitwärts-Sperre ist enthalten, obwohl sie auf den neuen Tagen nicht hält (N034).
 * **Ergebnis** eines Einstiegs: brutto in Ticks für einen Kontrakt.
   Einstieg zum Open der nächsten Kerze, danach führt Kairos den Trade bis zum Ausstieg.
   Netto heißt: minus 4 Ticks Gebühr.
 * **Erfolgreich** wie beim Kairos-Label: Ergebnis > Risiko (Abstand vom Close zum ersten Stop-Loss).
 * **Situation:** aufeinanderfolgende Kerzen mit demselben Zustand (nur Long, nur Short oder beide).
   Die Trades benachbarter Kerzen überlappen sich. Je Situation zählt deshalb nur der Trade an ihrer ersten Kerze.
 * **Gewinnschwelle:** Wie oft muss man die bessere Seite wählen, damit netto null herauskommt?


Ergebnisse
------------

### Wie oft?

|                                                   | 44 alte Tage | 189 neue Tage |
|---------------------------------------------------|--------------|---------------|
| Kerzen mit mindestens einer Vorbedingung          | 12,6 %       | 16,3 %        |
| Kerzen mit beiden Vorbedingungen                  | 2,3 %        | 3,1 %         |
| Situationen pro Tag: beide / nur Long / nur Short | 36 / 61 / 63 | 48 / 80 / 80  |

### Wäre eine Seite erfolgreich gewesen?

Je Kerze mit beiden Vorbedingungen:

|                                  | 44 alte Tage       | 189 neue Tage      |
|----------------------------------|--------------------|--------------------|
| Long erfolgreich                 | 17 %               | 16 %               |
| Short erfolgreich                | 19 %               | 17 %               |
| beide erfolgreich                | 0 %                | 0 %                |
| **genau eine Seite erfolgreich** | **36 %**           | **33 %**           |
| erfolgreiche Seite, brutto       | +148 Ticks (3,6 R) | +174 Ticks (3,4 R) |
| die andere Seite, brutto         | -44 Ticks          | -53 Ticks          |
| immer Long, netto                | -2,1 Ticks         | -5,7 Ticks         |
| immer Short, netto               | +0,9 Ticks         | -4,0 Ticks         |

Die beiden Seiten schließen sich aus. Ist eine erfolgreich, bringt sie viel.

### Wie oft muss die Richtung stimmen?

Ein Trade je Situation, netto in Ticks:

|                        | 44 alte Tage | 189 neue Tage |
|------------------------|--------------|---------------|
| bessere Seite          | +43,7        | +47,4         |
| schlechtere Seite      | -46,4        | -57,0         |
| zufällige Seite (50 %) | -1,4         | -4,8          |
| richtige Seite in 55 % | +3,1         | +0,4          |
| richtige Seite in 60 % | +7,6         | +5,6          |
| **Gewinnschwelle**     | **51,5 %**   | **54,6 %**    |

Je Monat liegt die Gewinnschwelle auf den neuen Tagen zwischen 51 % (Dezember) und 64 % (Februar), meist bei 52 bis 57 %.
Mit zufälliger Seite verliert man in jedem Monat (-1,2 bis -11,8 Ticks je Situation).

### Wie viel Potenzial lässt die Regel liegen?

Die naheliegende Schätzung, 2,3 % aller Kerzen mal 36 % Erfolg, also rund 1 %, täuscht.
Kairos kann nur an Kerzen mit Vorbedingung einsteigen, und dort sind beide Seiten zugleich möglich gar nicht selten:

| Anteil der Kerzen mit beiden Vorbedingungen     | 44 alte Tage | 189 neue Tage |
|-------------------------------------------------|--------------|---------------|
| an allen Long-Einstiegen                        | 31,7 %       | 32,2 %        |
| an den erfolgreichen Long-Einstiegen            | 32,9 %       | 32,6 %        |
| an allen Short-Einstiegen                       | 30,9 %       | 31,9 %        |
| an den erfolgreichen Short-Einstiegen           | 31,9 %       | 32,0 %        |
| an allen erfolgreichen Situationen              | 37,5 %       | 37,9 %        |
| am Brutto-Gewinn der erfolgreichen Situationen  | 36,6 %       | 35,9 %        |

In den beiden unteren Zeilen zählt bei beiden Vorbedingungen die bessere Seite, also das Potenzial bei bekannter Richtung.

Jede dritte Kerze, an der Long möglich ist, erlaubt auch Short.
Je Seite sind diese Kerzen kaum besser als die übrigen.
**Ein Drittel des Potenzials liegt dort, weil ein Drittel der Einstiegsgelegenheiten dort liegt.**


Schlussfolgerung
------------------

 * **Die Regel bleibt.** Ohne Wissen über die Richtung kostet ein Einstieg dort Geld, in jedem Monat.
 * **Sie lässt aber viel liegen:** etwa ein Drittel der erfolgreichen Einstiege, nicht 1 %.
 * **Die Hürde ist niedrig:** 52 bis 55 % richtige Richtung würden reichen.
   Bisher hat aber keines unserer Modelle etwas über die Richtung gewusst
   (Richtungs-AUC um 0,50, siehe [N036](N036-tcn-versus-gradient-boosting.md)).
 * **Der Code ist vorbereitet:** Signalisiert ein Modell nur eine Seite, steigt Kairos auch hier ein.
   Ein künftiges Richtungsmerkmal prüfen wir zuerst an diesen Situationen,
   denn dort lässt sich sein Wert direkt an der Gewinnschwelle messen.
