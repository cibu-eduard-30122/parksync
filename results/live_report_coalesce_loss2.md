# ParkSync live - experiment cu defecte (pierderi radio 2%)

Rețea reală pe localhost: 4000 senzori (UDP) -> gateway -> broker MQTT -> backend; timp simulat x60
(1 s real = 60 s simulate; heartbeat 20 min sim = 20 s reale). Politică buffer gateway: coalesce.
Acuratețe = fracțiunea senzorilor pentru care backend-ul arată aceeași stare ca senzorul, măsurată instantaneu
(include mesajele încă în zbor, deci 100% nu e atins nici în regim normal).

| Fază | Acuratețe hartă | Latență p50 (ms) | p95 (ms) | max (ms) | Mesaje/s | Senzori tăcuți | Gateway | Buffer max | Procese oprite |
|---|---|---|---|---|---|---|---|---|---|
| 1 normal | 99.97% | 1 | 2 | 846 | 217 | 0 | online | 24 | – |
| 2 atac radio | 100.00% | 1 | 180 | 567 | 202 | 0 | online | 24 | – |
| 3a broker căzut (15 s) | 91.95% | – | – | – | 0 | 0 | online | 24 | broker |
| 3 după pana de broker (20 s) | 99.95% | 1 | 2 | 869 | 214 | 0 | online | 3989 | – |
| 3b revenire completă | 100.00% | 1 | 2 | 828 | 214 | 0 | online | 3989 | – |
| 4 gateway căzut (10 s) | 94.12% | 1 | 2 | 828 | 0 | 0 | offline | 3989 | gateway |
| 4b după repornire gateway (10 s) | 96.90% | 1 | 1827 | 1934 | 250 | 0 | online | 11 | – |
| 4c după un heartbeat (25 s) | 99.95% | 1 | 2 | 823 | 213 | 0 | online | 11 | – |

## Atac pe canalul radio
Trimise: {'forged': 50, 'unknown': 50, 'corrupt': 50, 'replay': 50}.
Respinse de gateway: MAC invalid 50, ID neînrolat 50, CRC 50; replay detectat 50.

## Flota de senzori (total)
Mesaje 38734, încercări TX 47812, confirmate 94.26%, eșuate după 3 retransmisii 2224,
pierdute pe radio uplink/ACK 993/737, încercări/senzor/zi 107.0
-> baterie estimată 2.8 ani.

## Gateway (total)
Recepționate 5748, acceptate 5639, duplicate 105, coalescate 1,
publicate 5639, reconectări MQTT 0.
