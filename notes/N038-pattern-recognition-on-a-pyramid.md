Mustererkennung auf einer Pyramide
==================================

Neuanfang auf einem leeren Blatt: keine handentwickelten Features mehr.
Ein Modell soll die Situation im Chart selbst erkennen,
so wie man ein Bild als Katze oder Hund erkennt, ohne vorher Kanten zu beschreiben.

Bezug zu [N036](N036-tcn-versus-gradient-boosting.md):
Dort enthielt die Kursfolge allein keine Richtung, auch nicht für Gradient Boosting.
Die Richtung muss aus anderen Daten kommen.
Neu sind jetzt der Order-Flow und das Volumenprofil mit Delta je Preis aus den TBBO-Daten
und 189 statt 38 Tage.


Was vorher geprüft wurde
------------------------

Mit einfachen Formmaßen auf langsameren Kerzen ließ sich Kairos nicht verbessern
(189 neue Tage, Kairos ohne Modell, beide Seiten, ohne Sperre −5,60 Ticks je Trade):

| Stufe                      | seitwärts als Sperre | mit / gegen die Richtung |
|----------------------------|----------------------|--------------------------|
| 3 min, 20 Kerzen (1 h)     | kein Effekt          | −4,59 / −6,58            |
| 15 min, 20 Kerzen (5 h)    | falsch herum         | −5,40 / −7,09            |
| 3 min, 9 Kerzen (27 min)   | falsch herum         | −6,34 / −4,93            |

Der Vorteil von „mit der Richtung“ wechselt mit der Fensterlänge das Vorzeichen: Rauschen.


Grundsätze
----------

 * **Nur Messwerte als Eingang:** Preise, Volumen, Delta, Anzahl Orders, Ordergröße, Spread, Volumenprofil.
   Keine daraus abgeleiteten Größen: keine Indikatoren, Verhältnisse oder Differenzen.
   Skalieren ist erlaubt, es ist nur eine Normierung.
 * **Zwei Stufen:** Stufe 1 erkennt (Wahrscheinlichkeiten), Stufe 2 entscheidet daraus die Signale für Kairos.
   Diese Note behandelt nur Stufe 1.
 * **Kausal:** Zum Zeitpunkt t sieht das Modell nur fertige Kerzen bis t.


Takt
----

Grundtakt ist die 36-s-Kerze, auf der auch Kairos handelt.
Kürzere Kerzen (12 s oder 6 s) bleiben im Blick, weil der Order-Flow in kurzen Kerzen mehr aussagt.
In langen Kerzen steckt er schon im Footprint.


Eingang: die Pyramide
---------------------

Die langsameren Kerzen rollen mit jeder neuen 36-s-Kerze mit (`RollingChart`):
Die jüngste endet immer an der aktuellen Kerze und ist immer vollständig.

| Teil          | Kerzen       | Zeitraum | Inhalt je Kerze                                                |
|---------------|--------------|----------|----------------------------------------------------------------|
| kurzfristig   | 9 × 36 s     | 5,4 min  | Open, High, Low, Close, Volumen, Delta, Order-Flow             |
| übergeordnet  | 9 × 3 min    | 27 min   | Open, High, Low, Close, Volumen, Delta                         |
| Umfeld        | –            | 1 h      | Volumenprofil: Volumen und Delta je Preis                      |

Order-Flow: Anzahl Orders je Seite, größte Order je Seite, mittlerer und größter Spread.
Er wird nur bei der kürzesten Kerze gebraucht: Wie er vor einer Stunde war, steckt schon im Volumenprofil.

Normierung:

 * Preise je Stufe auf 0–1 skaliert, damit ein Muster auf jeder Stufe gleich aussieht.
   Die Spanne in Ticks kommt als eigene Zahl dazu, damit die Größe nicht verloren geht.
 * Mengen (Volumen, Orders) mit Mittelwert und Streuung **nur aus den Trainingstagen** normiert.

Volumenprofil: 45 Werte zu je 9 Ticks, je Wert Volumen und Delta, also 90 Eingänge.
Der mittlere Wert (23) enthält den Schlusskurs der aktuellen Kerze und die 4 Ticks darüber und darunter.
Das Profil reicht damit von Schlusskurs − 202 bis Schlusskurs + 202 Ticks (rund ±50 Punkte).
Es kommt einmal je Entscheidung vor, nicht für jede Kerze der Folgen.

Begründung (189 Tage, Stundenprofil, jede 5. Kerze):

 * Das ganze Stundenprofil passt in kein vernünftiges Fenster:
   Es reicht im Median 150 Ticks vom Schlusskurs weg, in 5 % der Kerzen über 660 Ticks.
 * Entscheidend ist das nächste Plateau in jeder Richtung, das übernächste kommt ins Fenster,
   wenn sich der Kurs dorthin bewegt. Bei ±202 Ticks liegt das nächste Plateau
   in 97 % der Kerzen oben und unten ganz im Fenster, in 95 % auf beiden Seiten.
 * In 38 % der Kerzen liegt der Kurs in einem Plateau.
   In rund 30 % gibt es auf einer Seite gar keins: Der Kurs steht am Rand der Stunde.
 * Stufen von 9 statt 5 Ticks verändern breite Plateaus kaum, glätten spitze Ausreißer
   und halbieren die Zahl der Werte.

Plateaus wie im Herbst: Profil über 5 Ticks geglättet, Prominenz 20 %, mindestens 5 Punkte Abstand,
Plateau bis 70 % der Spitze. Sie dienen nur zur Wahl der Fensterbreite; das Modell bekommt das rohe Profil.


Label
-----

Vorausschauend auf 36 s: Was passiert in den nächsten 5 Kerzen (3 min) nach der Kerze?
Höchstens 9 Kerzen wie in der Rückschau; 20 Kerzen (12 min) sind für die Trades von Kairos zu lang.
Ausgleichsgerade durch die Schlusskurse, Bewegung und Abweichung relativ zur Spanne dieses Fensters.

| Klasse      | Bedingung                                                            |
|-------------|----------------------------------------------------------------------|
| auf         | Bewegung ≥ 0,6 und Abweichung ≤ 0,18                                 |
| ab          | Bewegung ≤ −0,6 und Abweichung ≤ 0,18                                |
| seitwärts   | \|Bewegung\| < 0,3 und Zukunft nicht breiter als gleich viele Kerzen davor |
| nichts      | alles andere                                                         |

Anteile am 2.10. und mittlere Dauer eines Abschnitts in Kerzen:

| Horizont      | auf          | ab           | seitwärts    | nichts       |
|---------------|--------------|--------------|--------------|--------------|
| 5 Kerzen      | 14 % / 2,5   | 14 % / 2,6   | 21 % / 1,7   | 51 % / 2,4   |
| 9 Kerzen      | 15 % / 3,9   | 14 % / 4,4   | 23 % / 3,0   | 49 % / 3,3   |
| 20 Kerzen     | 17 % / 10,5  | 14 % / 8,2   | 23 % / 5,7   | 46 % / 6,3   |

Die Anteile hängen kaum vom Horizont ab, die Abschnitte werden mit kürzerem Horizont kürzer.
Die Schwellen sind gesetzt, nicht abgestimmt.
Ein Fake-Ausbruch ist keine eigene Klasse: Er zeigt sich als Wechsel der Wahrscheinlichkeiten.


Vorgehen
--------

 1. **Datensatz:** Eingang und Label für jede 36-s-Kerze der 189 neuen Tage.
 2. **Modell:** ein kleines TCN je Stufe plus ein Zweig für das Volumenprofil, gemeinsamer Kopf mit 4 Klassen.

Keine Messlatte mit XGBoost: Es sieht die Werte als ungeordnete Spalten
und weiß nicht, welche Kerzen oder Preisstufen benachbart sind.
Findet es nichts, heißt das nicht, dass nichts in den Daten steckt.
Derselbe Fehlschluss steckt in N036: Aus „XGBoost findet in der Kursfolge nichts“
folgt nicht, dass ein TCN nichts finden kann.
Die Messlatte für jedes Modell ist die Kontrolle mit innerhalb jedes Tages gemischten Eingängen.

Bewertung wie in N035: Kreuzvalidierung über ganze Tage, je Fold ein neues Modell und eine neue Normierung.
Gewichtete Cross-Entropy wegen der ungleichen Klassen, Gewichte nur aus dem Trainingsfold.

Trainiert wird auf allen Kerzen mit vollständigem Eingang, nicht nur auf denen, in denen Kairos handeln darf.
Welche Kerzen handelbar sind, ergibt sich aus dem Risikomanagement von Kairos.
Das Modell soll auch dort Trendfortsetzungen sehen lernen.
Erkennt es gut, kann Kairos vielleicht mehr Risiko eingehen und öfter handeln.

Bewertungsmaß ist wie in N035 die AUC, hier eine je Klasse (die Klasse gegen alle anderen).
Sie hängt nicht vom Modell ab, bleibt mit N035 und N036 vergleichbar
und ist unempfindlich gegen die ungleichen Klassen. Für den Handel zählen „auf“ und „ab“.

 * **Ein Ergebnis zählt**, wenn es in allen Folds über der Kontrolle mit gemischten Eingängen liegt.
 * **Messlatte** für „auf“ und „ab“: 0,52, das Beste der Hand-Features in N035.
   Das war ein anderes Label (Kairos-Label), die Zahl dient nur zur Orientierung.
   Der genaue Vergleich ist die Kontrolle mit gemischten Eingängen auf demselben Label.
 * **Log-Loss** nur als Zusatz: Er prüft, ob die Wahrscheinlichkeiten stimmen. Das wird für Stufe 2 wichtig.
