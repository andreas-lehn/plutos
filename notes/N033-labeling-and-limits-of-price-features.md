Labeling und Kairos an den Grenzen der Kursdaten
====================================================

Unser bisheriger Ansatz war geprägt davon,
dass wir auf Basis des bisherigen Kursverlaufes aussichtsreiche Trends vorhersagen wollten.
Für diese Vorhersage trainierten wir ein Gradient-Boosting-Modell auf Features,
die aus den Kursdaten abgeleitet waren, z.B. EMA, Swing_Low, Impulse, ATR, ...

Parallel entwickelten wir mit Kairos einen Position Manager ([N032](N032-position-manager-kairos.md)),
der Trends optimal reitet.
Er begrenzt das Risiko sehr strikt und lässt Gewinne möglichst lange laufen.
Dadurch erzielt er sehr gute Ergebnisse,
wenn man ihn auf einen brauchbaren Trend setzt.

Um ihn bestmöglich auf gute Trends aufzusetzen,
arbeiteten wir sehr stark am Labeling:
Wir haben jetzt ein Label, das genau das beschreibt, was Kairos braucht:
Es nutzt das Chance-Risiko-Verhältnis, um aussichtsreiche Trends zu kennzeichnen.

Die bittere Erkenntnis:
In den Kursbewegungen alleine fanden wir keine verwertbaren Informationen,
auf deren Basis ein Gradient-Boosting-Modell aussichtsreiche Trends oder Trendfortsetzungen
mit der erforderlichen Präzision vorhersagen könnte.

Daraus folgt eine neue Richtung:
Statt weiterer Merkmale pro Kerze suchen wir eine übergeordnete Marktstruktur auf Basis der Volumenprofile.
Das entspricht dann sehr viel besser Ferdinands erfolgreicher Handelsstrategie,
siehe [N013](N013-ferdinands-strategie.md).


Das optimale Label
-------------------

Frühere Labels (Bullseye, Triple Barrier, siehe [N026](N026-tripple-barrier-method.md)
und [N027](N027-fixed-windows-bullseye.md)) haben eine Kursbewegung beschrieben.
Ob Kairos mit dieser Bewegung Geld verdient hätte, stand auf einem anderen Blatt.

Deshalb spielt der Labeler jetzt jeden möglichen Einstieg mit dem echten Position Manager durch
(siehe [N032](N032-position-manager-kairos.md)).
Für jede Kerze und jede Seite entstehen folgende Spalten:

| Spalte     | Bedeutung                                                              |
|------------|------------------------------------------------------------------------|
| `pre_*`    | Kairos dürfte an dieser Kerze einsteigen                               |
| `risk_*`   | Abstand vom Schlusskurs zum initialen Stop-Loss in Ticks               |
| `result_*` | Ergebnis des Trades (brutto) in Ticks, wenn Kairos ihn zu Ende handelt |
| `target_*` | Das Ergebnis ist größer als das Risiko                                 |

Gelabelt wird eine Kerze,
wenn das Ergebnis eines Einstiegs (`result_*`) mindestens so groß wie das Risiko (`risk_*`) ist.
Damit drückt das Label aus, dass an dieser Stelle ein gutes Chance-Risiko-Verhältnis besteht.

Trainiert wird nur auf Kerzen, an denen Kairos einsteigen dürfte.
Etwa 17 % davon erfüllen das Label.

Zwei andere Definitionen haben wir verworfen,
weil das Modell eine Abkürzung lernen kann, statt gute Trades zu erkennen:

 * **Feste Kursbewegung:** Sie wird bei hoher Volatilität fast von selbst erreicht.
   Das Modell lernt dann nur die ATR.
 * **Der Trade übersteht die ersten 5 Kerzen:** Das gelingt umso leichter, je weiter der Stop-Loss entfernt ist.
   Das Modell lernt dann nur den Abstand zum Stop-Loss.

Das Verhältnis von Gewinn zu Risiko hat beide Schwächen nicht.


Zwei Fehler, die frühere Ergebnisse ungültig machen
-----------------------------------------------------

Leider hatte sich in früheren Untersuchungen mal wieder der Fehlerteufel eingeschlichen:

 1. Das Long- und das Short-Modell waren in der Simulation seit dem 23.11. vertauscht.
 2. 7 von 13 Features waren im Training falsch.
    Sie bezogen sich auf das Ende der Session statt auf die Vorgängerkerze und enthielten damit Wissen aus der Zukunft.

Beide Fehler sind behoben.
Die Modellergebnisse von davor sind nicht mehr gültig.
Das betrifft auch [N032](N032-position-manager-kairos.md) mit 69 % Win Rate (6 Testtage)
und 115,7 Ticks netto pro Tag (14 Eval- und Testtage):
Richtig zugeordnet kam dasselbe Modell auf diesen 14 Tagen auf -53,0 Ticks pro Tag.

Nicht betroffen sind die Auswertungen aller möglichen Einstiege, denn sie kommen ohne Modell aus.


Was das Modell leisten müsste
-------------------------------

Steigt Kairos ohne Modell bei jeder Gelegenheit ein, sieht es so aus (44 Tage, 12-Sekunden-Kerzen):

| Kennzahl                     | Wert             |
|------------------------------|------------------|
| Win Rate                     | 29 %             |
| durchschnittlicher Gewinn    | 43,9 Ticks       |
| durchschnittlicher Verlust   | -16,7 Ticks      |
| Win Rate zur Deckung der Gebühren (4 Ticks) | 34,1 % |

Es fehlen also nur etwa 5 Prozentpunkte bis zur Gewinnschwelle.
Nötig ist kein perfektes Modell, sondern ein kleiner, aber verlässlicher Vorteil.


Was wir versucht haben
------------------------

Die AUC (Area Under the Curve) misst, wie gut ein Modell gute von schlechten Einstiegen trennt:
0,5 ist Zufall, 1,0 ist perfekt.
Gemessen wurde immer auf Tagen, die das Modell nicht kannte.

| Versuch                                                          | AUC             |
|------------------------------------------------------------------|-----------------|
| 13 Features von Hephaistos, 12 s                                 | 0,517 / 0,516 (Long / Short) |
| 68 Features aus Kurs und Volumen über 1 Minute bis 2 Stunden, 12 s | 0,505         |
| dieselben auf 36-s-Kerzen                                        | 0,510           |
| dieselben auf 60-s-Kerzen                                        | 0,501           |
| dieselben auf 180-s-Kerzen                                       | 0,530 (Kontrolle mit sinnlosen Labels: bis 0,541) |
| Einstieg auf 12 s, Stop-Loss aus 24 s bis 120 s                  | 0,480 bis 0,509 |

 * Das Modell mit den 13 Features liefert kein einziges Signal über der Schwelle von 0,40.
 * Ein Regressor, der das Verhältnis von Gewinn zu Risiko schätzt, ist nicht besser als der Classifier.
 * Auch Orderflow und Volumenprofil haben als Merkmale pro Kerze keinen Vorteil gebracht.
   Sie ändern die Win Rate, aber nicht das mittlere Ergebnis pro Trade.
 * Mehr Trainingstage haben auf 12 s nicht geholfen: 9, 18 und 35 Tage ergeben 0,501, 0,502 und 0,505.

Die Methode selbst funktioniert:
Wir haben den Daten zur Kontrolle eine künstliche, schwache Information beigemischt.
Sie wurde klar erkannt (AUC 0,62).


Schlussfolgerung
------------------

**Nicht das Label und nicht Kairos sind der Engpass, sondern die Eingangsdaten.**
Im Kursverlauf der letzten Minuten bis Stunden haben wir keine Information darüber gefunden,
ob ein Einstieg ein guter Trade wird.

Wie weit diese Aussage reicht:

 * Sie beruht auf 44 Tagen (31.08. bis 30.10.2026) und auf Kerzen bis 60 Sekunden.
   Auf 180 Sekunden reichen die Daten für ein Urteil nicht aus.
 * Sie ist ein starkes Indiz, aber kein Beweis.
   Ein sehr kleiner Vorteil könnte unentdeckt geblieben sein.


Wie es weitergeht
-------------------

Volumenprofile zeigen, wo tatsächlich gehandelt wurde und wo starkes Interesse am Markt besteht.
Daraus wollen wir eine übergeordnete Marktstruktur ableiten:

 * **seitwärts:** Der Kurs bleibt in der Value Area. Wir handeln nicht.
 * **steigend:** Der Kurs wird oberhalb akzeptiert, das Volumen wandert nach oben. Kairos darf long gehen.
 * **fallend:** umgekehrt. Kairos darf short gehen.

Die Marktstruktur gibt vor, ob und in welche Richtung gehandelt werden darf.
Kairos entscheidet wie bisher, wann er einsteigt, und reitet den Trend.
Er bleibt unverändert.

Neu ist nicht das Volumenprofil als Datenquelle, sondern seine Rolle:
Es ist kein weiteres Merkmal pro Kerze, sondern der Rahmen, in dem gehandelt wird.

Einen ersten Hinweis gibt es bereits:
Trades an der Value Area und am Hoch und Tief des Vortags brachten im Mittel 6,9 Ticks netto.
Belastbar ist das nicht.
Die Schwankungsbreite reicht von -5,7 bis +20,3,
und in der zweiten Hälfte der Tage war das Ergebnis negativ.
Volumenkanten hatten keinen messbaren Effekt.
