TCN oder Gradient Boosting?
=============================

In [N035](N035-feature-rework.md) haben wir festgestellt,
dass unsere Kursmerkmale nichts über die Richtung des Kurses aussagen.
Liegt das am Modell? Ein TCN (Temporal Convolutional Network) wertet die Kursfolge selbst aus,
statt fertige Merkmale zu bekommen.
Und könnten die bekannten Indikatoren der technischen Analyse helfen,
damit wir nicht alles neu erfinden müssen?


Modell oder Information?
--------------------------

Ein Modell findet nur, was in den Daten steckt.
In N035 (Versuch B) zeigte weder ein einzelnes Merkmal noch eine Kombination eine Spur von Richtung.

|                 | Gradient Boosting                      | TCN                                           |
|-----------------|----------------------------------------|-----------------------------------------------|
| Eingabe         | fertige Merkmale                       | rohe Folge der letzten Kerzen                 |
| Stärke          | robust bei wenigen, verrauschten Daten | findet Formen im Verlauf, die niemand vorgibt |
| Datenbedarf     | gering                                 | hoch                                          |
| nachvollziehbar | ja: welche Merkmale, welche Schwellen  | kaum                                          |

Mit 38 Tagen und stark zusammenhängenden Kerzen würde ein TCN vor allem das Rauschen auswendig lernen.

Bevor wir ein TCN bauen, lässt sich billig prüfen, ob es überhaupt etwas zu finden gäbe:
Wir geben dem Gradient Boosting dieselbe Kursfolge, die ein TCN sehen würde.


Versuche
----------

Gemessen wird wie in N035:
AUC in 5-facher Kreuzvalidierung über die 38 Trainings- und Eval-Tage,
für die Richtung (steigt der Kurs zuerst um 1 bzw. 2 ATR oder fällt er zuerst?) und für das Label von Kairos.

**Versuch 1, Kursfolge:** die Bewegung des Kerzendurchschnitts in jeder der letzten 30 Kerzen (18 Minuten), in ATR.

**Versuch 2, klassische Indikatoren** über 14 und 50 Kerzen:
RSI, Stochastik, Bollinger, ADX, DI+ - DI-, CCI, ROC, MFI, relatives Volumen und MACD.

| AUC                   | 7 Kursmerkmale (N035) | Versuch 1: Kursfolge | Versuch 2: Indikatoren |
|-----------------------|-----------------------|----------------------|------------------------|
| Richtung 1 ATR        | 0,503                 | 0,503                | 0,500                  |
| Richtung 2 ATR        | 0,502                 | 0,498                | 0,507                  |
| Kairos-Label Short    | 0,513                 | 0,493                | 0,505                  |
| Kairos-Label Long     | 0,500                 | 0,500                | 0,504                  |

300 statt 100 Bäume ändern daran nichts.
Auch jeder Indikator für sich liegt zwischen 0,498 und 0,506.

Als Kontrolle wurden die Werte innerhalb jedes Tages zufällig auf die Kerzen verteilt.
Bei den Indikatoren erreicht diese Kontrolle sogar 0,512 bis 0,515:
Langsame Indikatoren spiegeln den Charakter des ganzen Tages, und der bleibt beim Mischen erhalten.
Die echten Werte liegen also nicht über dem Rauschen.


Was sagt die Literatur?
-------------------------

 * Park und Irwin haben die Studien zur technischen Analyse ausgewertet:
   [What Do We Know About the Profitability of Technical Analysis?](https://ideas.repec.org/a/bla/jecsur/v21y2007i4p786-826.html)
   (Journal of Economic Surveys, 2007).
   Technische Regeln brachten an Devisen- und Futuresmärkten Gewinne, zumindest bis Anfang der 1990er Jahre.
   Viele Studien sind aber anfällig dafür, dass die Regeln nachträglich ausgesucht wurden.
 * Lo, Mamaysky und Wang fanden in Chartmustern wie Kopf-Schulter zusätzliche Information:
   [Foundations of Technical Analysis](https://web.mit.edu/Alo/www/Papers/techanal.html)
   (Journal of Finance, 2000). Untersucht wurden Tageskurse von US-Aktien aus den Jahren 1962 bis 1996.
 * Cont, Kukanov und Stoikov zeigen, dass das Ungleichgewicht zwischen Kauf- und Verkaufsseite
   am besten Bid und Ask (Order Flow Imbalance) die Kursänderung im selben Zeitraum linear erklärt:
   [The Price Impact of Order Book Events](https://arxiv.org/abs/1011.6402)
   (Journal of Financial Econometrics, 2014).
   Das ist eine Erklärung, keine Vorhersage. Es zeigt aber, wo die Information über die Kursbewegung entsteht.

Die klassischen Indikatoren sind Umformungen derselben Kursgeschichte, die wir schon getestet haben.
Unsere Ergebnisse passen dazu, dass ihr Vorteil an schnellen, elektronischen Märkten verschwunden ist.


Schlussfolgerung
------------------

 * **Kein TCN.** Die Kursfolge enthält auch in beliebiger Kombination keine Richtung,
   die Gradient Boosting finden könnte. Ein TCN hätte auf denselben Daten kaum bessere Aussichten.
 * **Keine klassischen Indikatoren.** Sie bringen gegenüber unseren Merkmalen nichts Neues.
 * **Gradient Boosting bleibt als Messwerkzeug:** schnell, robust und nachvollziehbar.
 * Die Richtung muss aus anderen Daten kommen. Als Nächstes prüfen wir den Orderfluss aus den TBBO-Daten ab Januar.
   Ob er auch die *folgende* Kursbewegung vorhersagt und nicht nur die gleichzeitige erklärt, ist dabei die eigentliche Frage.
