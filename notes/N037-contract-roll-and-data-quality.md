Kontraktwechsel und Datenqualität
=================================

Seit dem Databento-Abo (21.12.2026) laden wir das Jahr 2026 als TBBO.
Dabei sind zwei Fragen aufgekommen:

 1. Wechselt Plutos am richtigen Tag den Kontrakt?
 2. Was machen wir mit Tagen, die Databento als fehlerhaft meldet?


Kontraktwechsel
---------------

`cme.active_symbol` wechselt fest am Montag vor dem Verfall (3. Freitag im März, Juni, September, Dezember).
Databento könnte stattdessen automatisch den Kontrakt mit dem größten Volumen nehmen.
Wir haben für jeden Wechsel 2026 die Trades beider Kontrakte je Session abgefragt:

| Wechsel-Montag | alter Kontrakt | neuer Kontrakt | Anteil neu |
|----------------|---------------:|---------------:|-----------:|
| 16.03.         |        576.816 |        540.431 |       48 % |
| 15.06.         |        391.495 |        954.254 |       71 % |
| 14.09.         |        702.345 |        554.893 |       44 % |
| 14.12.         |        931.611 |      1.118.394 |       55 % |

- Bis zum Freitag davor hat der neue Kontrakt nur 1–2 % der Trades (Ausnahme 12.06.: 19 %).
- Ab Dienstag hat er immer mehr als drei Viertel.
- Am Montag teilt sich das Volumen etwa zur Hälfte. Keiner der beiden Kontrakte ist an diesem Tag vollständig.

### Ergebnis

Die Montagsregel bleibt.
Der offizielle Rolltermin der CME (Donnerstag eine Woche vorher) spielt bei MNQ keine Rolle.
Ein automatischer Wechsel durch Databento wäre zudem nach Kalendertagen in UTC geschnitten,
unsere Sessions laufen aber von 17:00 bis 17:00 Uhr Chicago-Zeit.


Datenqualität
-------------

Databento meldet beim Download eine Warnung, wenn ein Tag eingeschränkte Qualität (`degraded`) hat.
Bisher betroffene CME Sessions:

- 2026-03-16
- 2026-03-17
- 2026-04-10
- 2026-05-25
- 2026-11-02
- 2026-11-09
- 2026-11-16
- 2026-11-23

Eine solche Warnung bricht den Download nicht ab: Der Tag wird trotzdem geladen und gespeichert.
Anders bei echten Fehlern, etwa wenn der Server einen Abruf ablehnt oder die Verbindung abreißt.
Dann löst Databento eine Ausnahme aus (`BentoServerError`, `BentoClientError`).
Das Skript fängt sie nicht ab und bricht mit einer Fehlermeldung ab.
Beim Neustart überspringt es die vorhandenen Tage.
Bisher ist kein solcher Fehler aufgetreten.

Unbemerkt bleiben würden:
- ein Hängen ohne Ende (keine Zeitbegrenzung; am 03.03. kam die Antwort erst nach gut 5 Minuten),
- eine halb geschriebene Datei, wenn man genau beim Schreiben abbricht,
- eine Datei mit weniger Trades, als Databento vorher gemeldet hat.


Folgen für die Auswertung
-------------------------

Im Rahmen der Weiterentwicklung von Plutos müssen wir uns überlegen,
wie wir mit den Tagen mit reduziertem Volumen und eingeschränkter Qualität umgehen wollen.
Vermutlich wird das eine Abwägung von Fall zu Fall, abhängig vom Verwendungszweck.
Wichtig ist, dass wir diese _besonderen_ Tage kennen bzw. erkennen.

Anhang: Download Log
------------------------

````
2026-01-01 Thu MNQH6  no trading day
2026-01-02 Fri MNQH6    875,919 trades  21,380,614 bytes downloaded
2026-01-05 Mon MNQH6    677,108 trades  16,637,474 bytes downloaded
2026-01-06 Tue MNQH6    685,782 trades  16,480,878 bytes downloaded
2026-01-07 Wed MNQH6    706,588 trades  16,881,964 bytes downloaded
2026-01-08 Thu MNQH6    799,255 trades  19,553,425 bytes downloaded
2026-01-09 Fri MNQH6    822,122 trades  19,869,947 bytes downloaded
2026-01-12 Mon MNQH6    701,070 trades  16,736,063 bytes downloaded
2026-01-13 Tue MNQH6    927,445 trades  22,213,627 bytes downloaded
2026-01-14 Wed MNQH6  1,114,235 trades  27,022,031 bytes downloaded
2026-01-15 Thu MNQH6    939,326 trades  22,564,826 bytes downloaded
2026-01-16 Fri MNQH6    778,931 trades  18,530,767 bytes downloaded
2026-01-19 Mon MNQH6    456,224 trades  10,910,891 bytes downloaded
2026-01-20 Tue MNQH6  1,229,332 trades  29,765,552 bytes downloaded
2026-01-21 Wed MNQH6  1,393,245 trades  34,005,198 bytes downloaded
2026-01-22 Thu MNQH6    900,605 trades  21,741,689 bytes downloaded
2026-01-23 Fri MNQH6    877,046 trades  21,114,036 bytes downloaded
2026-01-26 Mon MNQH6    776,975 trades  18,468,214 bytes downloaded
2026-01-27 Tue MNQH6    648,173 trades  15,267,357 bytes downloaded
2026-01-28 Wed MNQH6    891,301 trades  21,285,185 bytes downloaded
2026-01-29 Thu MNQH6  1,308,943 trades  31,882,715 bytes downloaded
2026-01-30 Fri MNQH6  1,439,579 trades  35,171,128 bytes downloaded
2026-02-02 Mon MNQH6  1,132,592 trades  27,232,056 bytes downloaded
2026-02-03 Tue MNQH6  1,446,412 trades  35,160,608 bytes downloaded
2026-02-04 Wed MNQH6  1,519,934 trades  36,966,370 bytes downloaded
2026-02-05 Thu MNQH6  1,518,373 trades  37,134,311 bytes downloaded
2026-02-06 Fri MNQH6  1,175,459 trades  28,390,608 bytes downloaded
2026-02-09 Mon MNQH6    879,316 trades  21,490,269 bytes downloaded
2026-02-10 Tue MNQH6    948,968 trades  23,170,639 bytes downloaded
2026-02-11 Wed MNQH6  1,088,831 trades  26,649,258 bytes downloaded
2026-02-12 Thu MNQH6  1,240,320 trades  30,640,914 bytes downloaded
2026-02-13 Fri MNQH6  1,384,582 trades  33,759,207 bytes downloaded
2026-02-16 Mon MNQH6    332,102 trades  7,910,910 bytes downloaded
2026-02-17 Tue MNQH6  1,269,956 trades  31,138,287 bytes downloaded
2026-02-18 Wed MNQH6    931,564 trades  22,494,793 bytes downloaded
2026-02-19 Thu MNQH6  1,071,248 trades  26,077,435 bytes downloaded
2026-02-20 Fri MNQH6  1,203,735 trades  28,816,106 bytes downloaded
2026-02-23 Mon MNQH6  1,037,611 trades  25,196,918 bytes downloaded
2026-02-24 Tue MNQH6    908,656 trades  22,299,171 bytes downloaded
2026-02-25 Wed MNQH6    727,744 trades  17,467,932 bytes downloaded
2026-02-26 Thu MNQH6  1,115,974 trades  27,100,489 bytes downloaded
2026-02-27 Fri MNQH6  1,076,526 trades  26,232,981 bytes downloaded
2026-03-02 Mon MNQH6  1,249,728 trades  30,342,314 bytes downloaded
2026-03-03 Tue MNQH6  1,536,832 trades  37,621,813 bytes downloaded
2026-03-04 Wed MNQH6  1,215,206 trades  29,323,263 bytes downloaded
2026-03-05 Thu MNQH6  1,403,401 trades  34,121,604 bytes downloaded
2026-03-06 Fri MNQH6  1,415,925 trades  35,070,206 bytes downloaded
2026-03-09 Mon MNQH6  1,508,603 trades  36,619,084 bytes downloaded
2026-03-10 Tue MNQH6  1,281,773 trades  31,381,060 bytes downloaded
2026-03-11 Wed MNQH6  1,078,864 trades  26,245,471 bytes downloaded
2026-03-12 Thu MNQH6  1,174,899 trades  28,630,809 bytes downloaded
2026-03-13 Fri MNQH6  1,213,963 trades  29,592,324 bytes downloaded
2026-03-16 Mon MNQM6    540,431 trades/Users/andreas/Workspace/plutos/src/plutos/marketdata.py:45: BentoWarning: The streaming request contained one or more days which have reduced quality: 2026-03-15 (degraded), 2026-03-16 (degraded). See: https://databento.com/docs/api-reference-historical/metadata/metadata-get-dataset-condition
  return client.timeseries.get_range(
  13,654,465 bytes downloaded
2026-03-17 Tue MNQM6    698,178 trades/Users/andreas/Workspace/plutos/src/plutos/marketdata.py:45: BentoWarning: The streaming request contained one or more days which have reduced quality: 2026-03-16 (degraded). See: https://databento.com/docs/api-reference-historical/metadata/metadata-get-dataset-condition
  return client.timeseries.get_range(
  17,155,451 bytes downloaded
2026-03-18 Wed MNQM6    862,354 trades  21,083,144 bytes downloaded
2026-03-19 Thu MNQM6  1,229,352 trades  30,205,169 bytes downloaded
2026-03-20 Fri MNQM6  1,071,821 trades  26,010,581 bytes downloaded
2026-03-23 Mon MNQM6  1,339,480 trades  32,463,251 bytes downloaded
2026-03-24 Tue MNQM6  1,248,256 trades  29,988,005 bytes downloaded
2026-03-25 Wed MNQM6  1,075,988 trades  25,769,940 bytes downloaded
2026-03-26 Thu MNQM6  1,134,645 trades  27,337,640 bytes downloaded
2026-03-27 Fri MNQM6  1,030,487 trades  24,583,377 bytes downloaded
2026-03-30 Mon MNQM6  1,091,680 trades  26,097,160 bytes downloaded
2026-03-31 Tue MNQM6  1,376,363 trades  33,124,415 bytes downloaded
2026-04-01 Wed MNQM6  1,022,448 trades  24,451,809 bytes downloaded
2026-04-02 Thu MNQM6  1,216,097 trades  29,163,321 bytes downloaded
2026-04-03 Fri MNQM6    114,666 trades  2,721,748 bytes downloaded
2026-04-06 Mon MNQM6    927,785 trades  21,859,715 bytes downloaded
2026-04-07 Tue MNQM6  1,238,639 trades  29,853,778 bytes downloaded
2026-04-08 Wed MNQM6  1,139,931 trades  27,281,742 bytes downloaded
2026-04-09 Thu MNQM6    869,136 trades  20,786,703 bytes downloaded
2026-04-10 Fri MNQM6    758,928 trades/Users/andreas/Workspace/plutos/src/plutos/marketdata.py:45: BentoWarning: The streaming request contained one or more days which have reduced quality: 2026-04-10 (degraded). See: https://databento.com/docs/api-reference-historical/metadata/metadata-get-dataset-condition
  return client.timeseries.get_range(
  18,100,581 bytes downloaded
2026-04-13 Mon MNQM6    867,313 trades  20,651,027 bytes downloaded
2026-04-14 Tue MNQM6    715,255 trades  16,923,204 bytes downloaded
2026-04-15 Wed MNQM6    799,147 trades  18,785,037 bytes downloaded
2026-04-16 Thu MNQM6    916,332 trades  21,595,728 bytes downloaded
2026-04-17 Fri MNQM6    904,363 trades  21,666,490 bytes downloaded
2026-04-20 Mon MNQM6    840,371 trades  19,951,286 bytes downloaded
2026-04-21 Tue MNQM6  1,032,797 trades  24,681,569 bytes downloaded
2026-04-22 Wed MNQM6    773,867 trades  18,463,664 bytes downloaded
2026-04-23 Thu MNQM6  1,176,360 trades  27,809,280 bytes downloaded
2026-04-24 Fri MNQM6    939,293 trades  22,526,758 bytes downloaded
2026-04-27 Mon MNQM6    808,273 trades  19,404,161 bytes downloaded
2026-04-28 Tue MNQM6  1,011,650 trades  24,369,412 bytes downloaded
2026-04-29 Wed MNQM6    907,280 trades  21,734,168 bytes downloaded
2026-04-30 Thu MNQM6  1,198,542 trades  28,680,575 bytes downloaded
2026-05-01 Fri MNQM6    837,730 trades  20,045,231 bytes downloaded
2026-05-04 Mon MNQM6  1,012,136 trades  24,092,777 bytes downloaded
2026-05-05 Tue MNQM6    723,284 trades  17,097,683 bytes downloaded
2026-05-06 Wed MNQM6    990,292 trades  23,612,744 bytes downloaded
2026-05-07 Thu MNQM6  1,148,264 trades  27,764,286 bytes downloaded
2026-05-08 Fri MNQM6    859,491 trades  20,604,320 bytes downloaded
2026-05-11 Mon MNQM6    966,928 trades  23,163,053 bytes downloaded
2026-05-12 Tue MNQM6  1,236,365 trades  29,521,616 bytes downloaded
2026-05-13 Wed MNQM6  1,050,531 trades  25,301,148 bytes downloaded
2026-05-14 Thu MNQM6  1,111,823 trades  26,624,186 bytes downloaded
2026-05-15 Fri MNQM6  1,559,165 trades  37,664,340 bytes downloaded
2026-05-18 Mon MNQM6  1,566,602 trades  37,242,212 bytes downloaded
2026-05-19 Tue MNQM6  1,472,609 trades  35,325,486 bytes downloaded
2026-05-20 Wed MNQM6  1,336,438 trades  31,904,000 bytes downloaded
2026-05-21 Thu MNQM6  1,400,383 trades  33,306,655 bytes downloaded
2026-05-22 Fri MNQM6  1,041,350 trades  24,887,983 bytes downloaded
2026-05-25 Mon MNQM6    284,485 trades/Users/andreas/Workspace/plutos/src/plutos/marketdata.py:45: BentoWarning: The streaming request contained one or more days which have reduced quality: 2026-05-24 (degraded). See: https://databento.com/docs/api-reference-historical/metadata/metadata-get-dataset-condition
  return client.timeseries.get_range(
  6,672,851 bytes downloaded
2026-05-26 Tue MNQM6  1,058,494 trades  25,547,738 bytes downloaded
2026-05-27 Wed MNQM6  1,228,597 trades  29,458,507 bytes downloaded
2026-05-28 Thu MNQM6  1,099,740 trades  26,169,780 bytes downloaded
2026-05-29 Fri MNQM6  1,148,498 trades  27,536,783 bytes downloaded
2026-06-01 Mon MNQM6  1,101,644 trades  26,151,356 bytes downloaded
2026-06-02 Tue MNQM6  1,030,863 trades  24,294,843 bytes downloaded
2026-06-03 Wed MNQM6  1,317,852 trades  31,444,054 bytes downloaded
2026-06-04 Thu MNQM6  1,416,025 trades  34,111,170 bytes downloaded
2026-06-05 Fri MNQM6  1,984,620 trades  47,625,532 bytes downloaded
2026-06-08 Mon MNQM6  1,705,548 trades  40,359,816 bytes downloaded
2026-06-09 Tue MNQM6  2,376,586 trades  57,142,612 bytes downloaded
2026-06-10 Wed MNQM6  2,135,024 trades  50,247,667 bytes downloaded
2026-06-11 Thu MNQM6  2,143,907 trades  50,485,478 bytes downloaded
2026-06-12 Fri MNQM6  1,444,269 trades  32,835,786 bytes downloaded
2026-06-15 Mon MNQU6    954,254 trades  22,848,260 bytes downloaded
2026-06-16 Tue MNQU6  1,457,417 trades  35,690,061 bytes downloaded
2026-06-17 Wed MNQU6  1,710,908 trades  41,906,713 bytes downloaded
2026-06-18 Thu MNQU6  1,422,635 trades  34,173,654 bytes downloaded
2026-06-19 Fri MNQU6    445,489 trades  10,618,622 bytes downloaded
2026-06-22 Mon MNQU6  1,549,228 trades  37,492,844 bytes downloaded
2026-06-23 Tue MNQU6  1,955,040 trades  47,209,255 bytes downloaded
2026-06-24 Wed MNQU6  2,064,517 trades  49,772,913 bytes downloaded
2026-06-25 Thu MNQU6  2,088,041 trades  50,339,953 bytes downloaded
2026-06-26 Fri MNQU6  1,967,277 trades  46,869,775 bytes downloaded
2026-06-29 Mon MNQU6  1,804,543 trades  43,378,207 bytes downloaded
2026-06-30 Tue MNQU6  1,305,848 trades  31,153,084 bytes downloaded
2026-07-01 Wed MNQU6  1,470,403 trades  35,472,105 bytes downloaded
2026-07-02 Thu MNQU6  2,079,768 trades  50,841,625 bytes downloaded
2026-07-03 Fri MNQU6    379,388 trades  9,029,240 bytes downloaded
2026-07-06 Mon MNQU6  1,348,376 trades  32,497,149 bytes downloaded
2026-07-07 Tue MNQU6  1,703,748 trades  41,435,446 bytes downloaded
2026-07-08 Wed MNQU6  1,881,859 trades  45,281,197 bytes downloaded
2026-07-09 Thu MNQU6  1,380,584 trades  33,283,646 bytes downloaded
2026-07-10 Fri MNQU6  1,275,313 trades  30,389,321 bytes downloaded
2026-07-13 Mon MNQU6  1,539,517 trades  37,202,787 bytes downloaded
2026-07-14 Tue MNQU6  1,509,497 trades  36,533,013 bytes downloaded
2026-07-15 Wed MNQU6  1,518,065 trades  36,653,810 bytes downloaded
2026-07-16 Thu MNQU6  1,527,529 trades  36,577,179 bytes downloaded
2026-07-17 Fri MNQU6  1,814,656 trades  43,940,497 bytes downloaded
2026-07-20 Mon MNQU6  1,559,770 trades  37,398,255 bytes downloaded
2026-07-21 Tue MNQU6  1,213,995 trades  28,896,444 bytes downloaded
2026-07-22 Wed MNQU6  1,218,047 trades  28,925,750 bytes downloaded
2026-07-23 Thu MNQU6  1,677,794 trades  40,420,571 bytes downloaded
2026-07-24 Fri MNQU6  1,633,074 trades  39,638,673 bytes downloaded
2026-07-27 Mon MNQU6  1,654,047 trades  40,152,839 bytes downloaded
2026-07-28 Tue MNQU6  1,552,343 trades  36,981,451 bytes downloaded
2026-07-29 Wed MNQU6  1,956,693 trades  46,540,284 bytes downloaded
2026-07-30 Thu MNQU6  1,696,891 trades  40,632,085 bytes downloaded
2026-07-31 Fri MNQU6  1,595,704 trades  38,040,967 bytes downloaded
2026-08-03 Mon MNQU6  1,262,703 trades  30,198,443 bytes downloaded
2026-08-04 Tue MNQU6  1,340,938 trades  31,852,138 bytes downloaded
2026-08-05 Wed MNQU6  1,429,080 trades  34,036,770 bytes downloaded
2026-08-06 Thu MNQU6  1,484,964 trades  36,030,521 bytes downloaded
2026-08-07 Fri MNQU6  1,314,978 trades  31,455,039 bytes downloaded
2026-08-10 Mon MNQU6  1,150,181 trades  27,461,189 bytes downloaded
2026-08-11 Tue MNQU6  1,126,514 trades  26,921,324 bytes downloaded
2026-08-12 Wed MNQU6  1,021,984 trades  24,476,123 bytes downloaded
2026-08-13 Thu MNQU6    979,592 trades  23,363,301 bytes downloaded
2026-08-14 Fri MNQU6    945,955 trades  22,442,354 bytes downloaded
2026-08-17 Mon MNQU6    960,031 trades  22,722,337 bytes downloaded
2026-08-18 Tue MNQU6  1,257,828 trades  30,267,988 bytes downloaded
2026-08-19 Wed MNQU6  1,382,492 trades  33,636,024 bytes downloaded
2026-08-20 Thu MNQU6  1,372,328 trades  33,676,888 bytes downloaded
2026-08-21 Fri MNQU6  1,044,166 trades  25,122,048 bytes downloaded
2026-08-24 Mon MNQU6  1,237,687 trades  30,117,665 bytes downloaded
2026-08-25 Tue MNQU6  1,082,185 trades  26,136,715 bytes downloaded
2026-08-26 Wed MNQU6  1,184,292 trades  28,631,861 bytes downloaded
2026-08-27 Thu MNQU6  1,337,349 trades  32,481,115 bytes downloaded
2026-08-28 Fri MNQU6  1,260,131 trades  30,884,865 bytes downloaded
2026-08-31 Mon MNQU6  1,125,603 trades  27,420,244 bytes downloaded
2026-09-01 Tue MNQU6  1,226,647 trades  29,581,877 bytes downloaded
2026-09-02 Wed MNQU6  1,042,113 trades  25,266,419 bytes downloaded
2026-09-03 Thu MNQU6  1,176,587 trades  28,272,234 bytes downloaded
2026-09-04 Fri MNQU6    974,956 trades  23,236,233 bytes downloaded
2026-09-07 Mon MNQU6    281,800 trades  6,684,112 bytes downloaded
2026-09-08 Tue MNQU6  1,090,747 trades  26,446,918 bytes downloaded
2026-09-09 Wed MNQU6  1,092,522 trades  26,489,023 bytes downloaded
2026-09-10 Thu MNQU6  1,217,606 trades  29,494,152 bytes downloaded
2026-09-11 Fri MNQU6  1,104,954 trades  26,924,490 bytes downloaded
2026-09-14 Mon MNQZ6    554,893 trades  14,065,030 bytes downloaded
2026-09-15 Tue MNQZ6    814,301 trades  19,877,789 bytes downloaded
2026-09-16 Wed MNQZ6  1,094,564 trades  26,544,115 bytes downloaded
2026-09-17 Thu MNQZ6    897,144 trades  21,697,007 bytes downloaded
2026-09-18 Fri MNQZ6    905,068 trades  21,759,909 bytes downloaded
2026-09-21 Mon MNQZ6    984,226 trades  23,390,777 bytes downloaded
2026-09-22 Tue MNQZ6    999,888 trades  23,879,808 bytes downloaded
2026-09-23 Wed MNQZ6  1,069,604 trades  25,767,068 bytes downloaded
2026-09-24 Thu MNQZ6  1,357,497 trades  32,972,944 bytes downloaded
2026-09-25 Fri MNQZ6  1,208,463 trades  29,334,342 bytes downloaded
2026-09-28 Mon MNQZ6  1,425,939 trades  34,716,059 bytes downloaded
2026-09-29 Tue MNQZ6  1,299,542 trades  31,635,455 bytes downloaded
2026-09-30 Wed MNQZ6  1,306,907 trades  31,648,134 bytes downloaded
2026-10-01 Thu MNQZ6  1,759,720 trades  already there
2026-10-02 Fri MNQZ6  1,474,026 trades  already there
2026-10-05 Mon MNQZ6  1,076,337 trades  25,925,328 bytes downloaded
2026-10-06 Tue MNQZ6    988,604 trades  23,712,215 bytes downloaded
2026-10-07 Wed MNQZ6  1,072,598 trades  26,148,259 bytes downloaded
2026-10-08 Thu MNQZ6  1,468,176 trades  35,963,567 bytes downloaded
2026-10-09 Fri MNQZ6  1,018,053 trades  24,740,595 bytes downloaded
2026-10-12 Mon MNQZ6    949,525 trades  23,445,418 bytes downloaded
2026-10-13 Tue MNQZ6  1,172,518 trades  28,665,616 bytes downloaded
2026-10-14 Wed MNQZ6  1,464,913 trades  35,912,997 bytes downloaded
2026-10-15 Thu MNQZ6  1,642,674 trades  40,030,871 bytes downloaded
2026-10-16 Fri MNQZ6  1,631,625 trades  39,563,407 bytes downloaded
2026-10-19 Mon MNQZ6  1,445,060 trades  35,275,192 bytes downloaded
2026-10-20 Tue MNQZ6  1,556,593 trades  37,830,456 bytes downloaded
2026-10-21 Wed MNQZ6  1,495,366 trades  36,403,423 bytes downloaded
2026-10-22 Thu MNQZ6  1,841,345 trades  45,028,766 bytes downloaded
2026-10-23 Fri MNQZ6  1,723,138 trades  42,363,951 bytes downloaded
2026-10-26 Mon MNQZ6  1,661,905 trades  40,398,179 bytes downloaded
2026-10-27 Tue MNQZ6  1,298,845 trades  31,276,528 bytes downloaded
2026-10-28 Wed MNQZ6  1,577,169 trades  38,381,376 bytes downloaded
2026-10-29 Thu MNQZ6  2,000,867 trades  48,483,625 bytes downloaded
2026-10-30 Fri MNQZ6  1,985,210 trades  48,448,497 bytes downloaded
2026-11-02 Mon MNQZ6  1,856,848 trades/Users/andreas/Workspace/plutos/src/plutos/marketdata.py:45: BentoWarning: The streaming request contained one or more days which have reduced quality: 2026-11-01 (degraded). See: https://databento.com/docs/api-reference-historical/metadata/metadata-get-dataset-condition
  return client.timeseries.get_range(
  44,949,511 bytes downloaded
2026-11-03 Tue MNQZ6  1,565,054 trades  38,015,369 bytes downloaded
2026-11-04 Wed MNQZ6  2,557,656 trades  60,690,492 bytes downloaded
2026-11-05 Thu MNQZ6  3,406,652 trades  81,924,154 bytes downloaded
2026-11-06 Fri MNQZ6  2,703,257 trades  65,056,260 bytes downloaded
2026-11-09 Mon MNQZ6  2,099,949 trades/Users/andreas/Workspace/plutos/src/plutos/marketdata.py:45: BentoWarning: The streaming request contained one or more days which have reduced quality: 2026-11-08 (degraded). See: https://databento.com/docs/api-reference-historical/metadata/metadata-get-dataset-condition
  return client.timeseries.get_range(
  50,229,487 bytes downloaded
2026-11-10 Tue MNQZ6  2,134,553 trades  51,089,617 bytes downloaded
2026-11-11 Wed MNQZ6  1,589,351 trades  38,038,984 bytes downloaded
2026-11-12 Thu MNQZ6  2,051,805 trades  49,384,405 bytes downloaded
2026-11-13 Fri MNQZ6  2,047,056 trades  49,277,897 bytes downloaded
2026-11-16 Mon MNQZ6  2,101,599 trades/Users/andreas/Workspace/plutos/src/plutos/marketdata.py:45: BentoWarning: The streaming request contained one or more days which have reduced quality: 2026-11-15 (degraded). See: https://databento.com/docs/api-reference-historical/metadata/metadata-get-dataset-condition
  return client.timeseries.get_range(
  50,186,085 bytes downloaded
2026-11-17 Tue MNQZ6  2,597,812 trades  62,587,169 bytes downloaded
2026-11-18 Wed MNQZ6  2,356,937 trades  56,649,174 bytes downloaded
2026-11-19 Thu MNQZ6  3,217,580 trades  77,258,282 bytes downloaded
2026-11-20 Fri MNQZ6  3,439,863 trades  83,056,198 bytes downloaded
2026-11-23 Mon MNQZ6  2,667,345 trades/Users/andreas/Workspace/plutos/src/plutos/marketdata.py:45: BentoWarning: The streaming request contained one or more days which have reduced quality: 2026-11-22 (degraded). See: https://databento.com/docs/api-reference-historical/metadata/metadata-get-dataset-condition
  return client.timeseries.get_range(
  63,572,277 bytes downloaded
2026-11-24 Tue MNQZ6  2,559,373 trades  61,040,523 bytes downloaded
2026-11-25 Wed MNQZ6  2,803,568 trades  67,461,522 bytes downloaded
2026-11-26 Thu MNQZ6    571,864 trades  13,834,245 bytes downloaded
2026-11-27 Fri MNQZ6  1,457,825 trades  35,399,653 bytes downloaded
2026-11-30 Mon MNQZ6  1,917,908 trades  45,534,524 bytes downloaded
2026-12-01 Tue MNQZ6  1,776,384 trades  42,566,855 bytes downloaded
2026-12-02 Wed MNQZ6  1,715,745 trades  41,301,034 bytes downloaded
2026-12-03 Thu MNQZ6  2,119,998 trades  51,304,169 bytes downloaded
2026-12-04 Fri MNQZ6  2,381,380 trades  57,020,306 bytes downloaded
2026-12-07 Mon MNQZ6  2,158,063 trades  52,289,679 bytes downloaded
2026-12-08 Tue MNQZ6  1,765,052 trades  42,796,840 bytes downloaded
2026-12-09 Wed MNQZ6  2,131,504 trades  51,433,042 bytes downloaded
2026-12-10 Thu MNQZ6  2,474,814 trades  59,394,908 bytes downloaded
2026-12-11 Fri MNQZ6  2,164,266 trades  52,159,146 bytes downloaded
2026-12-14 Mon MNQH7  1,118,394 trades  27,931,791 bytes downloaded
2026-12-15 Tue MNQH7  1,853,126 trades  45,327,114 bytes downloaded
2026-12-16 Wed MNQH7  1,871,456 trades  45,620,390 bytes downloaded
2026-12-17 Thu MNQH7  1,526,036 trades  36,631,288 bytes downloaded
2026-12-18 Fri MNQH7  1,694,480 trades  40,857,127 bytes downloaded
`````
