# ParkSync - optimizarea senzorului ultrasonic

63 configurații x 90 locuri x 24 h. Energie per ping 15 mJ, somn 2.9 J/zi,
erori de ecou 1% (fals ocupat) / 2% (mașină ratată), trecători/mașini în tranzit peste senzor ca în modelul anterior.

## Câștigătorii pe profil
| Profil | Configurație | Acuratețe | Fantome/zi | Lat. p50 (s) | p95 (s) | Mesaje/zi | Ping-uri/zi | Energie (J/zi) | Din care măsurare | Baterie (ani) |
|---|---|---|---|---|---|---|---|---|---|---|
| **baterie** | US/ping60s/k3/gap10s/hb1200s | 99.08% | 0.03 | 52 | 87 | 80 | 1526 | 34.1 | 67% | 3.0 |
| **alimentat** | US/ping10s/k3/gap10s/hb1200s | 99.53% | 0.23 | 25 | 33 | 80 | 8640 | 140.9 | 92% | 0.7 |
| baterie @ 20% pierderi | US/ping60s/k3/gap10s/hb1200s | 99.07% | 0.04 | 52 | 88 | 80 | 1526 | 38.0 | 60% | 2.7 |
| alimentat @ 20% pierderi | US/ping10s/k3/gap10s/hb1200s | 99.52% | 0.23 | 26 | 36 | 80 | 8640 | 144.8 | 90% | 0.7 |
| referință: magnetometru | event/hb1200s/db20s | 99.64% | 0.00 | 20 | 20 | 80 | 0 | 9.9 | – | 10.0 |

## Efectul confirmării rapide (ping 60 s, K = 3)
| Profil | Configurație | Acuratețe | Fantome/zi | Lat. p50 (s) | p95 (s) | Mesaje/zi | Ping-uri/zi | Energie (J/zi) | Din care măsurare | Baterie (ani) |
|---|---|---|---|---|---|---|---|---|---|---|
| fără confirmare rapidă | US/ping60s/k3/gap60s/hb1200s | 97.51% | 0.03 | 152 | 211 | 78 | 1440 | 32.7 | 66% | 3.1 |
| gap 5 s (fereastră 10 s) | US/ping60s/k3/gap5s/hb1200s | 99.15% | 1.31 | 42 | 77 | 81 | 1528 | 34.3 | 67% | 3.0 |
| gap 10 s (fereastră 20 s) | US/ping60s/k3/gap10s/hb1200s | 99.08% | 0.03 | 52 | 87 | 80 | 1526 | 34.1 | 67% | 3.0 |

## Concluzii
- La ultrasonic, măsurarea consumă 67% din energie în profilul pe baterie: radioul nu mai e problema.
  Pe baterie, câștigătoarea ține 3.0 ani, față de >=10 ani la magnetometru, cu latență mai mare.
- Montajul pe stâlp sau tavan cu alimentare rezolvă problema. Un panou de 0.5 W dă ~1.3 kJ/zi chiar și în decembrie,
  față de 141 J/zi necesari în profilul „alimentat”.
- Confirmarea rapidă reduce latența de 2-3 ori aproape fără cost energetic, dar fereastra de confirmare
  (K-1) x gap trebuie să fie mai lungă decât trecerea unui pieton sau a unei mașini peste senzor (până la ~20 s).
  Altfel aceste treceri sunt confirmate ca mașini parcate, iar fantomele cresc (vezi gap 5 s). Optimul găsit: K = 3, gap 10 s.
