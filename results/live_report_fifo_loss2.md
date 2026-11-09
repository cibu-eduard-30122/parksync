# ParkSync live - experiment cu defecte (pierderi radio 2%)

Rețea reală pe localhost: 4000 senzori (UDP) -> gateway -> broker MQTT -> backend; timp simulat x60
(1 s real = 60 s simulate; heartbeat 20 min sim = 20 s reale). Politică buffer gateway: fifo.
Acuratețe = fracțiunea senzorilor pentru care backend-ul arată aceeași stare ca senzorul, măsurată instantaneu
(include mesajele încă în zbor, deci 100% nu e atins nici în regim normal).

| Fază | Acuratețe hartă | Latență p50 (ms) | p95 (ms) | max (ms) | Mesaje/s | Senzori tăcuți | Gateway | Buffer max | Procese oprite |
|---|---|---|---|---|---|---|---|---|---|
| 1 normal | 99.95% | 3 | 6 | 819 | 230 | 0 | online | 15 | – |
| 2 atac radio | 99.90% | 2 | 11 | 320 | 228 | 0 | online | 15 | – |
| 3a broker căzut (15 s) | 91.77% | – | – | – | 0 | 0 | online | 15 | broker |
| 3 după pana de broker (20 s) | 99.88% | 3 | 7816 | 8968 | 232 | 0 | online | 4696 | – |
| 3b revenire completă | 99.95% | 2 | 7 | 862 | 228 | 0 | online | 4696 | – |
| 4 gateway căzut (10 s) | 94.45% | 2 | 6 | 862 | 0 | 0 | offline | 4696 | gateway |
| 4b după repornire gateway (10 s) | 96.95% | 3 | 1860 | 1930 | 256 | 0 | online | 19 | – |
| 4c după un heartbeat (25 s) | 99.98% | 3 | 6 | 318 | 233 | 0 | online | 19 | – |

## Atac pe canalul radio
Trimise: {'forged': 50, 'unknown': 50, 'corrupt': 50, 'replay': 50}.
Respinse de gateway: MAC invalid 50, ID neînrolat 50, CRC 50; replay detectat 53.

## Flota de senzori (total)
Mesaje 37524, încercări TX 46244, confirmate 94.46%, eșuate după 3 retransmisii 2079,
pierdute pe radio uplink/ACK 912/708, încercări/senzor/zi 107.2
-> baterie estimată 8.4 ani.

## Gateway (total)
Recepționate 5961, acceptate 5836, duplicate 116, coalescate 0,
publicate 5836, reconectări MQTT 0.
