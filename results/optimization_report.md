# ParkSync - raport de optimizare

69 simulări, 40 locuri x 3 zone (centru, rezidențial, comercial) x 24 h fiecare, aceeași 'lume' (seed comun) pentru toate configurațiile. Durată: 27 s.

Constrângeri: baterie >= 5 ani (plafonată la 10), latență p95 <= 60 s, senzor mort detectat în <= 60 min. Etapele 1-2 folosesc scor robust (minimul dintre pierderi 2% și 20%). Scor = acuratețe - 0.001 x ocupări fantomă/zi; la diferențe de scor < 0.05 pp (zgomot) câștigă configurația cu bateria mai lungă.

**Câștigătoare: event/hb1200s/db20s R3 B500 loss2% normal**

## Etapa 1+2: cele mai bune configurații (rețea normală, pierderi 2%)

| Configurație | Acuratețe hartă | Fantome/zi | Lat. p50 (s) | Lat. p95 (s) | Schimbări ratate | Mesaje/zi | Livrare | Baterie (ani) | Respectă constrângerile |
|---|---|---|---|---|---|---|---|---|---|
| event/hb1200s/db20s R3 B500 loss2% normal | 99.63% | 0.01 | 20 | 24 | 1.1% | 80 | 100.0% | 10.0 | da |
| event/hb900s/db20s R3 B500 loss2% normal | 99.63% | 0.01 | 20 | 24 | 1.1% | 104 | 100.0% | 8.3 | da |
| event/hb600s/db20s R3 B500 loss2% normal | 99.64% | 0.01 | 20 | 24 | 1.1% | 151 | 100.0% | 5.9 | da |
| event/hb1200s/db25s R3 B500 loss2% normal | 99.55% | 0.00 | 25 | 30 | 1.3% | 80 | 100.0% | 10.0 | da |
| event/hb900s/db25s R3 B500 loss2% normal | 99.55% | 0.00 | 25 | 29 | 1.3% | 104 | 100.0% | 8.3 | da |
| event/hb600s/db25s R3 B500 loss2% normal | 99.55% | 0.00 | 25 | 30 | 1.3% | 151 | 100.0% | 5.9 | da |
| event/hb1200s/db30s R3 B500 loss2% normal | 99.45% | 0.00 | 30 | 35 | 1.6% | 80 | 100.0% | 10.0 | da |
| event/hb900s/db30s R3 B500 loss2% normal | 99.45% | 0.00 | 30 | 34 | 1.6% | 104 | 100.0% | 8.3 | da |

## Referință: raportare periodică (rețea normală)

| Configurație | Acuratețe hartă | Fantome/zi | Lat. p50 (s) | Lat. p95 (s) | Schimbări ratate | Mesaje/zi | Livrare | Baterie (ani) | Respectă constrângerile |
|---|---|---|---|---|---|---|---|---|---|
| periodic/30s R3 B500 loss2% normal | 99.29% | 4.85 | 31 | 45 | 1.5% | 2880 | 100.0% | 0.3 | nu |
| periodic/60s R3 B500 loss2% normal | 99.03% | 2.51 | 47 | 74 | 3.3% | 1440 | 100.0% | 0.7 | nu |
| periodic/120s R3 B500 loss2% normal | 98.54% | 1.18 | 76 | 130 | 6.1% | 720 | 100.0% | 1.3 | nu |
| periodic/300s R3 B500 loss2% normal | 97.15% | 0.57 | 169 | 303 | 15.5% | 288 | 100.0% | 3.2 | nu |

## Etapa 3: robustețea configurației câștigătoare (event/hb1200s/db20s)

| Configurație | Acuratețe hartă | Fantome/zi | Lat. p50 (s) | Lat. p95 (s) | Schimbări ratate | Mesaje/zi | Livrare | Baterie (ani) | Respectă constrângerile |
|---|---|---|---|---|---|---|---|---|---|
| event/hb1200s/db20s R3 B500 loss2% normal | 99.63% | 0.01 | 20 | 24 | 1.1% | 80 | 100.0% | 10.0 | da |
| event/hb1200s/db20s R3 B500 loss20% normal | 99.62% | 0.01 | 20 | 24 | 1.2% | 80 | 99.9% | 7.4 | da |
| event/hb1200s/db20s R3 B500 loss2% outage | 98.87% | 0.37 | 20 | 46 | 3.9% | 80 | 100.0% | 10.0 | da |
| event/hb1200s/db20s R3 coalesce loss2% outage | 98.87% | 0.01 | 20 | 23 | 5.8% | 80 | 96.8% | 10.0 | da |
| event/hb1200s/db20s R3 B500 loss2% cubesat | 84.90% | 4.86 | 1163 | 4600 | 44.0% | 80 | 100.0% | 10.0 | nu |
| event/hb1200s/db20s R3 coalesce loss2% cubesat | 84.90% | 0.03 | 768 | 4729 | 63.6% | 80 | 29.1% | 10.0 | nu |
| event/hb1200s/db20s R0 B500 loss20% normal | 95.99% | 0.02 | 20 | 1220 | 16.9% | 80 | 79.3% | 10.0 | nu |
| periodic/60s R3 B500 loss2% normal | 99.03% | 2.51 | 47 | 74 | 3.3% | 1440 | 100.0% | 0.7 | nu |
| periodic/60s R3 B500 loss2% outage | 98.27% | 2.83 | 48 | 104 | 6.0% | 1440 | 100.0% | 0.7 | nu |
| periodic/60s R3 B500 loss2% cubesat | 84.54% | 7.12 | 1226 | 4637 | 44.7% | 1440 | 100.0% | 0.7 | nu |

Ipoteze energetice: 100 mJ / încercare TX (+ fereastra ACK), 1.5 J/zi somn+magnetometru, baterie 3.6 V x 3.6 Ah (80% utilizabilă). Profilurile de ocupare sunt ipoteze până la date reale.
