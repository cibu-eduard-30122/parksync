# ParkSync live - experiment cu defecte (pierderi radio 2%)

Rețea reală pe localhost: 4000 senzori (UDP) -> gateway -> broker MQTT -> backend; timp simulat x60
(1 s real = 60 s simulate; heartbeat 20 min sim = 20 s reale). Politică buffer gateway: coalesce.
Acuratețe = fracțiunea senzorilor pentru care backend-ul arată aceeași stare ca senzorul, măsurată instantaneu
(include mesajele încă în zbor, deci 100% nu e atins nici în regim normal).

| Fază | Acuratețe hartă | Latență p50 (ms) | p95 (ms) | max (ms) | Mesaje/s | Senzori tăcuți | Gateway | Buffer max | Procese oprite |
|---|---|---|---|---|---|---|---|---|---|
| 1 normal | 99.97% | 2 | 6 | 831 | 235 | 0 | online | 13 | – |
| 2 atac radio | 99.87% | 2 | 4 | 318 | 212 | 0 | online | 13 | – |
| 3a broker căzut (15 s) | 91.87% | – | – | – | 0 | 0 | online | 13 | broker |
| 3 după pana de broker (20 s) | 99.82% | 3 | 8166 | 9454 | 230 | 0 | online | 4000 | – |
| 3b revenire completă | 99.97% | 2 | 12 | 1878 | 214 | 0 | online | 4000 | – |
| 4 gateway căzut (10 s) | 94.39% | 2 | 12 | 1878 | 0 | 0 | offline | 4000 | gateway |
| 4b după repornire gateway (10 s) | 97.32% | 3 | 1849 | 1926 | 243 | 0 | online | 10 | – |
| 4c după un heartbeat (25 s) | 99.97% | 2 | 5 | 838 | 220 | 0 | online | 10 | – |

## Atac pe canalul radio
Trimise: {'forged': 50, 'unknown': 50, 'corrupt': 50, 'replay': 50}.
Respinse de gateway: MAC invalid 50, ID neînrolat 50, CRC 50; replay detectat 53.

## Flota de senzori (total)
Mesaje 38696, încercări TX 47779, confirmate 94.31%, eșuate după 3 retransmisii 2201,
pierdute pe radio uplink/ACK 1004/706, încercări/senzor/zi 107.3
-> baterie estimată 2.8 ani.

## Gateway (total)
Recepționate 5860, acceptate 5752, duplicate 100, coalescate 1,
publicate 5752, reconectări MQTT 0.
