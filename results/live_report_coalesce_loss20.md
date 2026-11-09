# ParkSync live - experiment cu defecte (pierderi radio 20%)

Rețea reală pe localhost: 4000 senzori (UDP) -> gateway -> broker MQTT -> backend; timp simulat x60
(1 s real = 60 s simulate; heartbeat 20 min sim = 20 s reale). Politică buffer gateway: coalesce.
Acuratețe = fracțiunea senzorilor pentru care backend-ul arată aceeași stare ca senzorul, măsurată instantaneu
(include mesajele încă în zbor, deci 100% nu e atins nici în regim normal).

| Fază | Acuratețe hartă | Latență p50 (ms) | p95 (ms) | max (ms) | Mesaje/s | Senzori tăcuți | Gateway | Buffer max | Procese oprite |
|---|---|---|---|---|---|---|---|---|---|
| 1 normal | 99.77% | 3 | 314 | 1933 | 229 | 0 | online | 13 | – |
| 2 atac radio | 99.82% | 3 | 316 | 1921 | 203 | 0 | online | 13 | – |
| 3a broker căzut (15 s) | 91.67% | – | – | – | 0 | 1 | online | 13 | broker |
| 3 după pana de broker (20 s) | 99.92% | 255 | 8449 | 10207 | 221 | 0 | online | 3994 | – |
| 3b revenire completă | 99.95% | 3 | 313 | 1950 | 210 | 0 | online | 3994 | – |
| 4 gateway căzut (10 s) | 94.29% | 3 | 313 | 1950 | 0 | 0 | offline | 3994 | gateway |
| 4b după repornire gateway (10 s) | 96.57% | 3 | 1858 | 1936 | 242 | 1 | online | 9 | – |
| 4c după un heartbeat (25 s) | 99.87% | 3 | 314 | 1930 | 219 | 1 | online | 10 | – |

## Atac pe canalul radio
Trimise: {'forged': 50, 'unknown': 50, 'corrupt': 50, 'replay': 50}.
Respinse de gateway: MAC invalid 50, ID neînrolat 50, CRC 50; replay detectat 71.

## Flota de senzori (total)
Mesaje 38723, încercări TX 65665, confirmate 92.40%, eșuate după 3 retransmisii 2940,
pierdute pe radio uplink/ACK 13002/8996, încercări/senzor/zi 147.5
-> baterie estimată 2.5 ani.

## Gateway (total)
Recepționate 6960, acceptate 5678, duplicate 1271, coalescate 0,
publicate 5678, reconectări MQTT 0.
