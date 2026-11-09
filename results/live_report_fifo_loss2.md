# ParkSync live - experiment cu defecte (pierderi radio 2%)

Rețea reală pe localhost: 4000 senzori (UDP) -> gateway -> broker MQTT -> backend; timp simulat x60
(1 s real = 60 s simulate; heartbeat 20 min sim = 20 s reale). Politică buffer gateway: fifo.
Acuratețe = fracțiunea senzorilor pentru care backend-ul arată aceeași stare ca senzorul, măsurată instantaneu
(include mesajele încă în zbor, deci 100% nu e atins nici în regim normal).

| Fază | Acuratețe hartă | Latență p50 (ms) | p95 (ms) | max (ms) | Mesaje/s | Senzori tăcuți | Gateway | Buffer max | Procese oprite |
|---|---|---|---|---|---|---|---|---|---|
| 1 normal | 99.92% | 2 | 10 | 805 | 232 | 0 | online | 11 | – |
| 2 atac radio | 99.80% | 2 | 7 | 313 | 202 | 0 | online | 11 | – |
| 3a broker căzut (15 s) | 91.82% | – | – | – | 0 | 0 | online | 11 | broker |
| 3 după pana de broker (20 s) | 99.90% | 3 | 8256 | 9693 | 224 | 0 | online | 4745 | – |
| 3b revenire completă | 99.82% | 2 | 8 | 847 | 212 | 0 | online | 4745 | – |
| 4 gateway căzut (10 s) | 94.27% | 2 | 8 | 847 | 0 | 0 | offline | 4745 | gateway |
| 4b după repornire gateway (10 s) | 96.87% | 3 | 1876 | 1921 | 241 | 0 | online | 11 | – |
| 4c după un heartbeat (25 s) | 99.97% | 2 | 8 | 837 | 216 | 0 | online | 11 | – |

## Atac pe canalul radio
Trimise: {'forged': 50, 'unknown': 50, 'corrupt': 50, 'replay': 50}.
Respinse de gateway: MAC invalid 50, ID neînrolat 50, CRC 50; replay detectat 50.

## Flota de senzori (total)
Mesaje 38656, încercări TX 47792, confirmate 94.24%, eșuate după 3 retransmisii 2226,
pierdute pe radio uplink/ACK 960/724, încercări/senzor/zi 107.3
-> baterie estimată 2.8 ani.

## Gateway (total)
Recepționate 5808, acceptate 5703, duplicate 99, coalescate 0,
publicate 5703, reconectări MQTT 0.
