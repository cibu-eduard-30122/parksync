# ParkSync Cluj

Sistem IoT de parcare inteligentă pentru Cluj-Napoca: senzori pe locuri, gateway-uri, backend și o hartă
cu locurile libere. Proiect pentru Rețele de Calculatoare / IoT (UTCN), încadrat în tema „CubeSat & IoT”.

## Întrebarea experimentală

> Cât de mult putem reduce traficul radio și consumul unui senzor de parcare fără ca harta locurilor libere
> să devină mai puțin corectă și cum se comportă sistemul la pierderi de pachete, pene de uplink
> și legătură prin satelit?

## Ce există deja

| Componentă | Fișier | Stare |
|---|---|---|
| Inventarul parcărilor din Cluj (OSM) | `scripts/fetch_osm.py`, `scripts/process_osm.py` | gata |
| Simulator senzor → gateway → backend | `parksync_sim/sim.py` | gata |
| Bucla de optimizare + teste de defect | `scripts/optimize.py` → `results/optimization_report.md` | gata |
| Harta interactivă statică (Leaflet) | `scripts/build_map.py` → `web/index.html` | gata |
| Sistem live: senzori UDP → gateway → MQTT → backend → hartă | `parksync_live/`, `scripts/run_live.py` | gata |
| Experiment live cu defecte (atac, pană broker, crash gateway) | `scripts/run_live.py --experiment` → `results/live_report_*.md` | gata |
| Teste (12) | `tests/` | trec |

## Rulare

Cerințe: Python 3.12+. Instalarea pachetelor:

```bash
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

Partea offline (date + simulare + harta statică):

```bash
python scripts/fetch_osm.py      # descarcă parcările din OpenStreetMap (Overpass API)
python scripts/process_osm.py    # -> data/parking_lots.geojson + inventory_summary.json
python scripts/optimize.py       # -> results/experiments.csv + optimization_report.md (~30 s)
python scripts/build_map.py      # -> web/index.html (deschide-l în browser)
```

Sistemul live (pornește toate cele 5 procese; harta e la http://127.0.0.1:8080):

```bash
.venv\Scripts\python scripts\run_live.py
```

Experimentul cu defecte (~3 min fiecare):

```bash
.venv\Scripts\python scripts\run_live.py --experiment
.venv\Scripts\python scripts\run_live.py --experiment --loss 0.2
.venv\Scripts\python scripts\run_live.py --experiment --policy fifo
```

Testele:

```bash
.venv\Scripts\python -m pytest tests
```

## Sistemul live (`parksync_live/`)

```
 4000 senzori ──UDP :1700 (cadre binare 20 B, CRC-16 + HMAC)──► gateway ──MQTT QoS1──► broker :1883 ──► backend :8080 ──WebSocket──► hartă
 (sensors.py)        ◄── ACK autentificat 11 B ──              (gateway.py)            (broker.py)      (backend.py)        (web/live.html)
 contoare barieră + stație de sol CubeSat (feeds.py) ──────────────MQTT QoS1──────────────►┘                └► SQLite (data/parksync_live.db)
```

| Proces | Ce face | Concepte de rețea demonstrate |
|---|---|---|
| `broker.py` | broker MQTT 3.1.1 scris de la zero (asyncio): QoS 0/1, retained, wildcard, keepalive, Last Will, sesiuni persistente, autentificare | protocol aplicație peste TCP, publish/subscribe; **testat cu clientul standard paho-mqtt**, deci e înlocuibil cu Mosquitto |
| `sensors.py` | câte un nod virtual per loc, cu configurația aleasă de optimizare; pierderi radio injectabile | UDP, ACK + retransmisie cu backoff exponențial, numere de secvență, jitter anti-sincronizare |
| `gateway.py` | validează (lungime → CRC → registru → MAC), trimite ACK, deduplică, anti-replay, store-and-forward cu coalescing | integritate, autentificarea nodurilor, idempotență, toleranță la căderea uplink-ului |
| `feeds.py` | contoare la barieră + numărare din imagini satelitare, livrate doar la trecerea CubeSat-ului (95 min) | ferestre de contact, date întârziate |
| `backend.py` | stare din MQTT (inclusiv retained după restart), latență per mesaj, senzori tăcuți, SQLite, REST + WebSocket | stație de sol, observabilitate |

**Topicuri MQTT:**

| Topic | Conținut | QoS / retained | Publicat de |
|---|---|---|---|
| `parksync/v1/spot/{lot}/{n}` | starea unui loc | QoS 1, retained | gateway |
| `parksync/v1/lot/{lot}/count` | numărul de mașini | QoS 1, retained | barieră / satelit |
| `parksync/v1/gateway/{gw}/status` | `online` / `offline` | retained | Last Will al gateway-ului |
| `parksync/v1/gateway/{gw}/stats` | metrici | QoS 0 | gateway |

**Cadrul radio (20 B, față de ~140 B ca JSON):**

| Octeți | Câmp |
|---|---|
| 1 | versiune + tip |
| 4 | `sensor_id` |
| 2 | `seq` |
| 1 | flag-uri |
| 2 | baterie (mV) |
| 4 | timestamp (ms) |
| 2 | CRC-16/CCITT |
| 4 | HMAC-SHA256 trunchiat |

Cheia fiecărui nod se derivă din cheia master și ID-ul nodului: `K = HMAC(master, id)`.

### Rezultate live (4000 de senzori, timp simulat ×60, rețea reală pe localhost)

Rapoartele complete sunt în `results/live_report_*.md`. Acuratețea e procentul senzorilor pentru care harta din backend
arată exact starea detectată de senzor, comparată instantaneu.

| Fază | Coalescing, 2% pierderi | Coalescing, 20% pierderi | FIFO, 2% pierderi |
|---|---|---|---|
| 1. Normal: acuratețe / latență p50 / p95 | 99,90% / 2 / 5 ms | 99,90% / 3 / 313 ms | 99,95% / 3 / 6 ms |
| 2. Atac radio (200 de cadre) | 99,88%, toate respinse | 99,85%, toate respinse | 99,90%, toate respinse |
| 3a. Broker căzut 15 s | 91,60% | 91,70% | 91,77% |
| 3. La 15 s după repornirea brokerului | 99,90% (p95 8,1 s: backlog livrat) | 99,98% | 99,88% |
| 4. Gateway căzut 10 s | 94,47% | 94,38% | 94,45% |
| 4c. După un heartbeat | **100,00%** | 99,90% | 99,98% |
| Buffer maxim în gateway în timpul penei | 3.998 | 3.992 | 4.696 |
| Încercări TX / senzor / zi → baterie | 106 → 8,4 ani | 148 → 6,3 ani | 107 → 8,4 ani |

Ce arată:
- **Atacul.** 50 de cadre cu MAC fals, 50 de la noduri neînrolate și 50 corupte au fost respinse fără ACK. Cele 50 de replay-uri au primit ACK, dar n-au fost publicate.
- **Pana de broker.** Gateway-ul a ținut ~4.000 de mesaje în buffer, fără niciun mesaj pierdut din partea senzorilor. Harta revine la ~99,9% în mai puțin de 15 s după repornire.
- **Crash-ul gateway-ului.** Senzorii pierd mesajele trimise în cele 10 s (~2.000 au eșuat după 3 retransmisii), deoarece nu bufferează local. Heartbeat-ul aduce harta înapoi la 100%: aici se vede rolul heartbeat-ului, pe care simularea îl impusese ca cerință.
- **20% pierderi radio.** Acuratețea rămâne aceeași, dar p95 urcă la ~313 ms (o retransmisie), iar bateria estimată scade de la 8,4 la 6,3 ani.
- **Coalescing vs FIFO, live.** Câștigul e mai mic decât prezicea simularea: ~15% mai puține mesaje în buffer și ~700 de publicări evitate, cu acuratețe practic egală după revenire. Pe localhost, backlog-ul se golește în sub o secundă, deci stările-fantomă sunt prea scurte ca să le prindă eșantionarea. Pe un uplink lent (NB-IoT sau releu satelitar) golirea ar dura mult mai mult, iar efectul prezis de simulare ar conta. O concluzie onestă pentru articol: **simularea a supraestimat beneficiul în condiții de rețea locală rapidă.**
- **Bateria.** Estimarea live (8,4 ani) e sub cea din simulare (≥10 ani), pentru că experimentul include boot-ul și retransmisiile din timpul crash-ului.

### Bug-uri reale găsite de experiment (de pus în articol, la „lecții învățate”)

1. **Socket UDP „surd” pe Windows după un atac.**
   - *Cauza:* gateway-ul trimitea ACK-uri spre socketul închis al atacatorului. Windows răspunde cu ICMP „port unreachable”, iar următorul `recvfrom` eșuează cu `WSAECONNRESET` (10054).
   - *Efectul:* bucla asyncio implicită (Proactor) nu mai re-armează citirea, deci gateway-ul nu mai primește nimic, dar pare „online”.
   - *Soluția:* `SelectorEventLoop` pentru procesele UDP (`common.udp_loop_factory`). Aceeași problemă făcea flota de senzori să nu mai primească ACK-uri după căderea gateway-ului.
2. **Heartbeat-uri sincronizate („thundering herd”).**
   - *Cauza:* senzorii porniți în aceeași fereastră de 3 s trimiteau heartbeat-urile toți odată.
   - *Efectul:* rafale de ~4000 de mesaje la fiecare 20 s, cu liniște între ele.
   - *Soluția:* primul heartbeat decalat aleator, plus jitter de ±10% la fiecare ciclu.
3. **Colaps de congestie în broker.**
   - *Cauza:* prima versiune retrimitea pe timer (la 5 s) toate mesajele QoS 1 neconfirmate.
   - *Efectul:* după pana de broker, backend-ul a rămas în urmă, retrimiterile l-au îngropat în duplicate și au întârziat și mai mult confirmările. A rezultat un feedback pozitiv: 0 mesaje noi/s, ~2.000 de duplicate/s și o acuratețe care a căzut la 59%.
   - *Soluția:* retrimitere doar la reconectare, cum cere MQTT 3.1.1. TCP garantează deja livrarea în cadrul conexiunii.
4. **Flota de senzori oprită de un fișier blocat.**
   - *Cauza:* `os.replace` eșua cu WinError 5 când launcher-ul sau OneDrive aveau fișierul de diagnostic deschis. Bucla auxiliară era în același `gather` cu bucla de trimitere.
   - *Efectul:* excepția a oprit toți cei 4.000 de senzori.
   - *Soluția:* buclele auxiliare tolerează erorile de I/O, iar launcher-ul raportează în fiecare fază procesele oprite neintenționat.
5. **Procese „zombie” pe Windows.** `python.exe` din venv e un stub care pornește interpretorul real ca proces copil, deci `Popen.kill()` lăsa brokerul viu și portul 1883 ocupat. Launcher-ul folosește acum `taskkill /T` și verifică la pornire dacă porturile sunt libere.

## Datele despre Cluj

- **Precedent real:** CityParking Cluj (2020), cu senzori Bosch implementați de Telekom. La lansare acoperea
  367 de locuri pe 10 străzi din zona centrală, iar planul era de peste 1.200 de senzori. Datele nu sunt publice,
  deci simulăm.
- **OpenStreetMap:** 887 de parcări, dintre care 577 publice, plus 592 de locuri desenate individual.
  Doar 98 de parcări au capacitatea completată.
- **Capacitatea lipsă** se estimează din suprafață. Constanta a fost calibrată pe cele 76 de parcări din Cluj
  care au capacitate cunoscută: 22 m²/loc la parcările de suprafață și 16,5 m²/loc pe marginea străzii.
  Eroarea per parcare e de ~30%, deci cifrele sunt orientative.
- **Total estimat:** ~44.400 de locuri, dintre care ~32.400 publice, față de ~51.000 cât raportează primăria.
  Diferența vine mai ales din parcarea pe stradă, prost cartografiată în OSM.

## Arhitectura (hibridă, pe tipuri de parcare)

```
 [senzor magnetic/loc] --LoRaWAN/NB-IoT--> [gateway de zonă] --MQTT--> [backend] --REST/WS--> [hartă web]
 [contor la barieră]   --------------------------------------> MQTT ->     |
 [imagine satelitară] -> [detecție mașini] -> [releu CubeSat, ferestre de contact] ->|
```

| Sursă | Unde | Actualizare | Parcări în model |
|---|---|---|---|
| Senzor pe loc | centru, parcări pe stradă și mici | timp real | 528 |
| Contor la barieră | parkinguri supraetajate și subterane | timp real | 20 |
| Imagine satelitară | parcări mari de suprafață (mall-uri, periferie) | la trecerea satelitului (95 min) | 29 |

**Imaginile satelitare, cu realism.** Sentinel-2, care e gratuit, are rezoluție de 10 m, deci nu poate număra mașini.
Pentru asta e nevoie de imagini de 0,3–0,5 m: ortofoto ANCPI, Esri World Imagery (folosit ca fundal pe hartă)
sau imagini comerciale. În proiect, satelitul are două roluri:
1. o singură dată, pentru verificarea capacității parcărilor mari;
2. ca sursă simulată de ocupare, cu întârzierea dată de ferestrele de contact.

## Rezultatele buclei de optimizare (rezumat)

Configurația câștigătoare a senzorului: **raportare pe eveniment, debounce 20 s, heartbeat 20 min, 3 retransmisii.**

| | Periodic 60 s | **ParkSync (eveniment)** |
|---|---|---|
| Acuratețea hărții | 99,0% | **99,6%** |
| Ocupări fantomă / loc / zi | 2,5 | **0,01** |
| Latență p95 | 74 s | **24 s** |
| Mesaje / senzor / zi | 1.440 | **80** |
| Baterie estimată | 0,7 ani | **≥ 10 ani** |

Ce a corectat bucla la propriile iterații (detaliile sunt în `optimize.py`):
1. **Scorul era prea sensibil.** Diferențe de 0,01 pp decideau configurația. S-a introdus o toleranță,
   iar la egalitate câștigă bateria mai lungă.
2. **Optimizatorul a „trișat”.** A ales heartbeat la 2 h, care arată perfect doar într-o rețea fără pierderi.
   S-a trecut la un scor robust (cel mai prost caz dintre 2% și 20% pierderi) și la o cerință operațională:
   un senzor mort trebuie detectat în cel mult 1 h. Bateria a fost plafonată la 10 ani, cât trăiește fizic.
3. **Buffer-ul FIFO crea fantome după o pană de uplink**, pentru că retrimitea istoricul vechi.
   Soluția e coalescing la gateway, adică doar ultimul mesaj per senzor: fantomele scad de la 0,37 la 0,01 pe zi.

Testele de defect:
- **20% pierderi:** acuratețea rămâne 99,6%, dar bateria scade la 7,4 ani.
- **Fără retransmisii:** acuratețea cade la 96%.
- **Releul CubeSat** (o trecere de 10 min la fiecare 95 min): 85% acuratețe. E nepotrivit pentru date live la nivel de loc,
  dar e potrivit pentru agregate și prognoze la Park & Ride.

## Limite (de spus explicit în articol)

- Ocuparea e simulată din profiluri orare ipotetice pe zone, nu din date reale.
- Rețeaua live rulează pe localhost: latențele măsoară stiva software (UDP, MQTT, Python), nu propagarea radio reală.
  Pierderile radio sunt injectate artificial.
- Brokerul propriu nu are QoS 2, TLS sau persistență pe disc: la restart se pierd mesajele retained.
  În producție s-ar folosi Mosquitto cu TLS.
- Cheia master e una de demo, scrisă în cod.
- Modelul energetic folosește ipoteze declarate: 100 mJ/TX, 1,5 J/zi bază, baterie de 3,6 Ah.
- Fiecare loc e simulat independent; coliziunile radio dintre senzori nu sunt modelate.
