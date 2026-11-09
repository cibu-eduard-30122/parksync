# ParkSync live - experiment cu defecte (pierderi radio 2%)

Rețea reală pe localhost: 4000 senzori (UDP) -> gateway -> broker MQTT -> backend; timp simulat x60
(1 s real = 60 s simulate; heartbeat 20 min sim = 20 s reale). Politică buffer gateway: coalesce.
Acuratețe = fracțiunea senzorilor pentru care backend-ul arată aceeași stare ca senzorul, măsurată instantaneu
(include mesajele încă în zbor, deci 100% nu e atins nici în regim normal).

| Fază | Acuratețe hartă | Latență p50 (ms) | p95 (ms) | max (ms) | Mesaje/s | Senzori tăcuți | Gateway | Buffer max | Procese oprite |
|---|---|---|---|---|---|---|---|---|---|
| 1 normal | 99.90% | 2 | 5 | 852 | 216 | 0 | online | 22 | – |
| 2 atac radio | 99.88% | 2 | 4 | 802 | 228 | 0 | online | 22 | – |
| 3a broker căzut (15 s) | 91.60% | – | – | – | 0 | 0 | online | 22 | broker |
| 3 după pana de broker (20 s) | 99.90% | 3 | 8113 | 9291 | 223 | 0 | online | 3998 | – |
| 3b revenire completă | 99.95% | 2 | 7 | 801 | 231 | 0 | online | 3998 | – |
| 4 gateway căzut (10 s) | 94.47% | 2 | 7 | 801 | 0 | 0 | offline | 3998 | gateway |
| 4b după repornire gateway (10 s) | 96.90% | 3 | 1846 | 1902 | 262 | 0 | online | 10 | – |
| 4c după un heartbeat (25 s) | 100.00% | 2 | 6 | 820 | 227 | 0 | online | 10 | – |

## Atac pe canalul radio
Trimise: {'forged': 50, 'unknown': 50, 'corrupt': 50, 'replay': 50}.
Respinse de gateway: MAC invalid 50, ID neînrolat 50, CRC 50; replay detectat 52.

## Flota de senzori (total)
Mesaje 37492, încercări TX 45867, confirmate 94.73%, eșuate după 3 retransmisii 1975,
pierdute pe radio uplink/ACK 938/679, încercări/senzor/zi 106.3
-> baterie estimată 8.4 ani.

## Gateway (total)
Recepționate 5933, acceptate 5832, duplicate 89, coalescate 0,
publicate 5832, reconectări MQTT 0.
