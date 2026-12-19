Position Manager Kairos
=========================

Kairos ist der Gott des günstigen Augenblicks.
Hephaistos erkennt den günstigen Augenblick und meldet ihn mit einem Signal.
Kairos nutzt ihn: Er entscheidet über Einstieg, Nachziehen des Stop-Loss und Ausstieg.

Kairos ist bewusst algorithmisch und nicht per KI implementiert.
Er ist ein eigenständiges Modul (`plutos.kairos`) ohne Abhängigkeiten zu Hephaistos.
Die Abhängigkeit läuft umgekehrt:
Weil der Position Manager so gebaut ist, wie er ist,
wissen wir, was das KI-Modell liefern muss.

Die nachfolgende Beschreibung ist für einen Long Trade.
Für Short gilt alles spiegelbildlich.


Grundidee
-----------

Der Position Manager begrenzt die Verluste strikt und lässt die Gewinne möglichst weit laufen.
Deshalb reichen wenige gute Trades aus, 
um eine Reihe von Fehleinstiegen - die es sicher geben wird - zu kompensieren.


Der Einstieg
-------------

Die bisherige Erfahrung hat gezeigt,
dass die Vorhersage eines Trendstarts mit den vorhandenen Features praktisch unmöglich ist.
Deshalb erfolgt ein Einstieg nur, wenn eine entsprechende Kursbewegung bereits stattgefunden hat.
Konkret bedeutet das: 

 * Es muss sich ein Swing low/high gebildet haben.
 * Der Kurs muss sich innerhalb einer kurzen Zeitspanne (z.B. 5 Kerzen)
 * um einen gewissen Wert (z.B. 0.5 * ATR) vom Swing low/high entfernt haben.
 
Diese Konstellation ist die Voraussetzung dafür, dass Kairos überhaupt einsteigt.
Sie deutet an, dass möglicherweise ein Trend begonnen hat.

Aber das alleine reicht nicht aus.
Das haben die Experimente mit YesterdaysWeather gezeigt:
Auch mit YesterdaysWeather haben wir versucht, 
einen Trend zu reiten, was uns auch oft gelungen ist,
aber am Ende nicht profitabel war.
Ein gestarteter Trend setzt sich eben oft auch nicht fort.
Deshalb war die Win Rate nur etwa um die 23%.

Deshalb braucht Kairos die Hilfe von Hephaistos:
Hephaistos muss erkennen, ob die Gelegenheit günstig ist
und dies mit einem Signal (`candle.signal`) anzeigen.
Hephaistos muss das gut genug können,
um die Win Rate von den 23% auf deutlich über 40%, 
idealerweise über 50% anzuheben.


Begrenzung des initialen Risikos
----------------------------------

Wir werden falsch einsteigen und Trades mit Verlust abschließen.
Der größte Verlust entsteht, wenn wir sehr schnell ausgestoppt werden.
Ist der Trend einmal in die richtige Richtung gelaufen,
sind wir in der Lage, den Stop-Loss nachzuziehen und den Verlust zu verkleinern,
falls wir es nicht in die Gewinnzone schaffen.

Das Setzen des initialen Stop-Loss ist deshalb kritisch:
 
 * Auf der einen Seite wirkt es direkt auf den maximalen Verlust,
 * auf der anderen Seite muss ein frühes Ausstoppen - womöglich noch innerhalb der ersten Kerze - vermieden werden.

Gute Stop-Loss sind typischerweise etwas unterhalb/oberhalb von Swings.
Kairos nutzt Swings sehr stark für das Setzen von Stop-Losses.
So auch für den initialen Stop-Loss:
Kairos setzt ihn auf das Swing low/high, das sich kurz vor der Signalkerze gebildet hat.
Sind Kerzen nach dem Swing schon darüber hinaus gelaufen (z.B. mit einem Docht der Signalkerze),
dann auf das tiefste Low/höchste High seit dem Swing.
Ein Puffer (z.B. 0.25 * ATR) wird erst beim Nachziehen an neue Swings verwendet.

Aber auch dieser Stop-Loss darf nicht zu weit vom Schlusskurs der Signalkerze liegen,
weil der Verlust sonst zu groß werden kann.
Deshalb gibt es eine weitere Bedingung für den Einstieg:

 * Der Schlusskurs der Signalkerze darf nicht zu weit (z.B. 2.0 ATR) vom initialen Stop-Loss entfernt sein.

Nur wenn alle Bedingungen erfüllt sind, 
steigt Kairos ein.
Wenn das erfolgt ist, dann muss der Trend geritten werden...


Reiten des Trends
--------------------------

Kairos schließt einen Trade nie explizit ab.
Das geschieht indirekt über das Nachziehen und Auslösen des Stop-Loss.
Dadurch hat der Trend immer die Chance, weiterzulaufen.
Mehr noch: Durch einen gut gewählten Abstand des Stop-Loss 
darf der Trend auch einen kurzen Rücksetzer machen,
was häufig vorkommt.

Für das Nachziehen des Stop-Loss gibt es 2 Auslöser:

 1. Swing: Bildet sich ein neuer Swing,
    wird der Stop-Loss mit etwas Abstand (z.B. 0.25 ATR) unter/über das Swing gesetzt.
    Der Puffer verhindert, dass uns ein erneuter Test des Tiefs ausstoppt.
 2. Trailing-Stop: Der Stop-Loss folgt dem Low/High der Kerze im Abstand von 1,5 ATR.
    Der Abstand fängt typische Gegenbewegungen innerhalb eines Trends ab.

Von beiden gewinnt der engere Stop-Loss.
Der Stop-Loss wird nur in Gewinnrichtung bewegt, nie ausgeweitet.

Das folgende Chart zeigt ein Paradebeispiel für das Reiten eines Trends.
An ihm können alle Aktionen von Kairos beobachtet werden:

![Short-Trade mit Trailing-Stop und Swing-Stop](resources/N032-figure-1.png)

Nach einem steilen Anstieg bildet sich ein Swing High. 
Kurz danach folgt der Einstieg (gelbes ▼).
In der ersten Hälfte zieht der Trailing-Stop den Stop (graue -) in vielen kleinen Stufen hinter den fallenden Highs her.
In der Seitwärtsphase ab etwa 11:03 bleibt der Stop stehen,
bis neue Swing Highs ihn weiter nach unten setzen.
Das sind die längeren waagrechten Stücke.
Der Ausstieg kommt erst, als der Trend ausläuft (blaues ▲).
Das Panel unten zeigt die offene Short-Position über 58 Kerzen.

Das Ergebnis:

 * Der Einstieg (Sell) erfolgte bei einem Kurs von 29.407,25 Punkten (117.629 Ticks)
 * Der initiale Stop-Loss liegt auf dem High der vorangegangenen Kerzen bei 29.424,00 (117.696 Ticks)
   Der Abstand beträgt also 17 Punkte (68 Ticks)
 * Der Ausstieg (Buy) erfolgte über den Stop-Loss bei 29.346,50 Punkten (117.386 Ticks)

Das ergibt einen Gewinn (brutto) von 60,75 Punkten (243 Ticks).
Bei einer Gebühr von etwa 4 Ticks pro Kontrakt bleiben 239 Ticks netto übrig.
Das entspricht einem Gewinn von 119,50$ pro Kontrakt.


Contract Size
---------------

Heute wird immer 1 Contract gehandelt.
Geplant: Aus dem Risiko und dem maximal zulässigen Verlust pro Trade
wird die Contract Size errechnet (MAX_LOSS / Risiko).
Dadurch wird der Verlust in Geld wieder unabhängig von der Volatilität.


Handelssperren
----------------

In sehr volatilen oder illiquiden Phasen werden keine neuen Positionen eröffnet.
Es hat sich gezeigt, dass diese Phasen viel zu unberechenbar sind
und sehr häufig zu Verlusten führen.
Im Einzelnen geht es um folgende Phasen:

 * 17:00 - 17:15  Sessionbeginn
 * 08:20 - 10:00  Eröffnung Nasdaq
 * 14:45 - 16:00  Schluss New York (Schlussauktion ab 14:50), danach dünner Markt

Beginnt eine dieser Phasen während bereits eine Position offen ist,
dann läuft die offene Position ganz normal weiter in die Sperre hinein.
Der Stop-Loss wird weiter seine Arbeit verrichten und uns aus der Position holen.


Gesamtergebnis von Kairos
--------------------------

Mit Kairos haben wir nun einen sehr leistungsfähigen Position Manager.
Wendet man Kairos mit dem bereits trainierten Modell von Hephaistos auf die Testdaten an,
dann können folgende Ergebnisse abgeschätzt werden:

    chart         trades    wins  losses  win_rate  ticks  total    fee  p_factor  max_win  max_loss
    2026-09-15         0
    2026-09-23         0
    2026-10-01        10       7       3     70.00    312    312     40    3.5366      150       -75
    2026-10-09         0
    2026-10-19         2       1       1     50.00    -34    -34      8    0.4138       24       -58
    2026-10-27         1       1       0    100.00    204    204      4    0.0000      204         0
    total             13       9       4     69.23    482    482     52    3.6630      204       -75

Eine Win Rate von 69,23 % und ein Profitfaktor von 3,7 sind sehr vielversprechend.
Es ergibt sich ein Nettogewinn von 430 Ticks oder 71,7 Ticks pro Tag (6 Tage, Gebühr 4 Ticks pro Kontrakt).

Allerdings sind es sehr wenige Trades und immer noch wenig Testdaten.
Dennoch sind wir auf einem vielversprechenden Weg...


Erkenntnisse aus den Analysen (Dezember 2026)
-----------------------------------------------

Ausgewertet wurden alle möglichen Einstiege (ohne Modell) auf 44 Tagen
und die Trades mit dem bisherigen Modell auf 14 Eval- und Testtagen.

 * Ohne Modell bringt jeder mögliche Einstieg im Mittel etwa -3 Ticks netto.
   Der Position Manager allein macht aus zufälligen Einstiegen keinen Gewinn.
 * 97 % der guten Einstiege (Ergebnis >= 50 Ticks) überstehen die ersten 5 Kerzen.
   Einstiege, die die ersten 5 Kerzen überstehen, bringen im Mittel etwa +10 Ticks netto.
   Das Modell muss also nur erkennen, ob ein Einstieg die ersten Kerzen übersteht.
 * Long und Short verhalten sich, in ATR gemessen, gleich.
   Getrennte Schwellen sind nicht nötig.
 * Je größer das Risiko, desto weniger ist ein Einstieg wert, der die ersten Kerzen übersteht.
   Ab 2 ATR verdient selbst ein perfekter Einstieg nach Gebühren nichts mehr.
 * Mit dem Mindestabstand von 0,5 ATR zum Swing bleiben 89 % der guten Trends handelbar.
 * Der Trailing-Stop ersetzt die frühere Anpassung an das Low
   (Faktor 0,5, Mindestabstand, Verzögerung von 3 Kerzen).
   Die alte Regel zog den Stop-Loss in großen Sprüngen und spät nach:
   kurz vor jeder Anpassung lag er bis zu 3 ATR entfernt.
 * Auf den 14 Eval- und Testtagen mit dem bisherigen Modell:
   39 Trades, 115,7 Ticks netto pro Tag (vor dem Trailing-Stop 108,4).
   Die Stichprobe ist klein.


Nächste Schritte
------------------

 * Verbesserung des Labels, um mehr Signale/Trades zu erhalten
 * Vergrößerung der Datenbasis, um eine größere statistische Aussagekraft zu erhalten
 * Features verbessern, um die Vorhersagegenauigkeit zu verbessern
