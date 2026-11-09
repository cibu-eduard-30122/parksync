# ParkSync live - experiment cu defecte (pierderi radio 20%)

Rețea reală pe localhost: 4000 senzori (UDP) -> gateway -> broker MQTT -> backend; timp simulat x60
(1 s real = 60 s simulate; heartbeat 20 min sim = 20 s reale). Politică buffer gateway: coalesce.
Acuratețe = fracțiunea senzorilor pentru care backend-ul arată aceeași stare ca senzorul, măsurată instantaneu
(include mesajele încă în zbor, deci 100% nu e atins nici în regim normal).

| Fază | Acuratețe hartă | Latență p50 (ms) | p95 (ms) | max (ms) | Mesaje/s | Senzori tăcuți | Gateway | Buffer max | Procese oprite |
|---|---|---|---|---|---|---|---|---|---|
| 1 normal | 99.90% | 3 | 313 | 1974 | 227 | 0 | online | 18 | – |
| 2 atac radio | 99.85% | 3 | 314 | 1899 | 223 | 0 | online | 18 | – |
| 3a broker căzut (15 s) | 91.70% | – | – | – | 0 | 1 | online | 18 | broker |
| 3 după pana de broker (20 s) | 99.98% | 254 | 8250 | 10334 | 232 | 0 | online | 3992 | – |
| 3b revenire completă | 99.92% | 3 | 314 | 1912 | 219 | 0 | online | 3992 | – |
| 4 gateway căzut (10 s) | 94.38% | 3 | 315 | 1912 | 0 | 0 | offline | 3992 | gateway |
| 4b după repornire gateway (10 s) | 96.75% | 3 | 1853 | 1939 | 239 | 4 | online | 20 | – |
| 4c după un heartbeat (25 s) | 99.90% | 3 | 313 | 1917 | 224 | 3 | online | 20 | – |

## Atac pe canalul radio
Trimise: {'forged': 50, 'unknown': 50, 'corrupt': 50, 'replay': 50}.
Respinse de gateway: MAC invalid 50, ID neînrolat 50, CRC 50; replay detectat 71.

## Flota de senzori (total)
Mesaje 37515, încercări TX 64000, confirmate 92.44%, eșuate după 3 retransmisii 2832,
pierdute pe radio uplink/ACK 12795/8725, încercări/senzor/zi 148.4
-> baterie estimată 6.3 ani.

## Gateway (total)
Recepționate 6932, acceptate 5663, duplicate 1249, coalescate 0,
publicate 5663, reconectări MQTT 0.
