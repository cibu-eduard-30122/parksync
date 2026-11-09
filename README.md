# ParkSync Cluj

Sistem IoT de parcare inteligentă pentru Cluj-Napoca: **senzori ultrasonici** pe locuri, gateway, broker MQTT,
backend, dashboard web pentru operator și **aplicație Android (React Native / Expo)** pentru șoferi.
Proiect pentru Rețele de Calculatoare / IoT (UTCN), încadrat în tema „CubeSat & IoT”.

## Întrebarea experimentală

> Cât de mult putem reduce traficul radio și consumul unui senzor ultrasonic de parcare fără ca harta
> locurilor libere să devină mai puțin corectă, și cum se comportă sistemul la pierderi de pachete,
> pene de uplink, atacuri radio și senzori acoperiți?

## Ce există

| Componentă | Fișier | Stare |
|---|---|---|
| Inventarul parcărilor din Cluj (OSM) | `scripts/fetch_osm.py`, `scripts/process_osm.py` | gata |
| Simulator senzor → gateway → backend | `parksync_sim/sim.py` | gata |
| Optimizarea senzorului **ultrasonic** (2 profiluri de montaj) | `scripts/optimize_ultrasonic.py` → `results/ultrasonic_report.md` | gata |
| Optimizarea inițială (magnetometru, folosită ca referință) | `scripts/optimize.py` → `results/optimization_report.md` | gata |
| Sistem live: senzori UDP → gateway → MQTT → backend | `parksync_live/`, `scripts/run_live.py` | gata |
| Backend + API REST/WebSocket pentru aplicație | `parksync_live/backend.py` | gata |
| Dashboard web pentru operator (alerte, fiecare loc, istoric) | `web/live.html` (servit de backend) | gata |
| Aplicația Android (Expo SDK 58, Expo Router, react-native-maps) | `mobile/` | prima versiune; netestată pe un dispozitiv real |
| Experiment live cu defecte (atac, pană broker, crash gateway) | `scripts/run_live.py --experiment` → `results/live_report_*.md` | gata |
| Teste Python (17) | `tests/` | trec |

## Rulare

Cerințe: Python 3.12+ și Node 20+.

### Backend + senzori (pe laptop)

```bash
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

```bash
.venv\Scripts\python scripts\run_live.py --lan
```

Comanda pornește cele 5 procese: broker, backend, gateway, feeds și senzori. Dashboard-ul pentru operator e la
http://127.0.0.1:8080. Cu `--lan`, backend-ul ascultă pe toate interfețele, iar comanda afișează adresa pentru telefon.
La prima rulare, Windows Firewall întreabă dacă permiți Python în **rețele private**: răspunde „Da”.

### Aplicația pe telefon (Android)

1. Instalează **Expo Go** din Play Store.
2. Pornește serverul de dezvoltare:

   ```bash
   cd mobile
   ```

   ```bash
   npm install --legacy-peer-deps
   ```

   ```bash
   npx expo start
   ```

3. Scanează codul QR cu Expo Go. Telefonul și laptopul trebuie să fie în **aceeași rețea Wi-Fi**.

Aplicația găsește singură backend-ul: în Expo Go, IP-ul laptopului e cunoscut din serverul Expo, iar backend-ul e pe
același laptop, la portul 8080. Dacă nu se conectează, pune adresa manual în **Setări**. Pe emulator, adresa e `http://10.0.2.2:8080`.

Ecrane:
- **Hartă:** parcările colorate după locurile libere, plus butonul „Găsește loc”, care alege cea mai apropiată parcare cu cel puțin 3 locuri libere.
- **În apropiere:** listă sortată după distanță, cu căutare și filtre (cu locuri libere / gratuite).
- **Favorite.**
- **Setări.**
- **Detaliul unei parcări:** locurile libere în timp real, fiecare loc cu senzorul lui, istoricul zilei și butonul „Navighează aici” (deschide Google Maps).

Verificări rulate: `npx tsc --noEmit`, `npx expo lint`, `npx expo-doctor` (20/20) și `npx expo export --platform android`
(bundle-ul Android se compilează). **Nu a fost rulată pe un dispozitiv real**, pentru că pe laptop nu există Android SDK.
Pentru un APK instalabil (`eas build`) e nevoie de o cheie Google Maps pentru Android (`androidGoogleMapsApiKey` în
config plugin-ul `react-native-maps`). Expo Go funcționează fără cheie.

### Simulare, experimente, teste

```bash
.venv\Scripts\python scripts\optimize_ultrasonic.py
```

```bash
.venv\Scripts\python scripts\run_live.py --experiment
```

```bash
.venv\Scripts\python -m pytest tests
```

## Senzorii ultrasonici

Cerința proiectului: senzori ultrasonici (ieftini, de exemplu JSN-SR04T rezistent la apă sau HC-SR04, cu ESP32).
Simularea arată pe ce se duce energia și cum trebuie configurați.

**Diferența esențială față de un magnetometru:** ultrasonicul e un senzor *activ*. Trebuie să emită un ping periodic,
pe când magnetometrul se trezește singur la schimbarea câmpului magnetic. La ultrasonic, **măsurarea consumă 67–92%
din energie**, nu radioul.

Am definit două profiluri de montaj, cu parametrii aleși de `optimize_ultrasonic.py`:

| Profil | Unde | Configurație | Acuratețe | Fantome/zi | Latență p95 | Energie | Autonomie |
|---|---|---|---|---|---|---|---|
| **în carosabil** | parcări pe marginea străzii | ping 60 s, K=3, confirmare la 10 s | 99,08% | 0,03 | 87 s | 34 J/zi | **3,0 ani** pe baterie 3,6 Ah |
| **pe stâlp / tavan** | parcări la sol, parkinguri | ping 10 s, K=3, confirmare la 10 s | 99,53% | 0,23 | 33 s | 141 J/zi | alimentat (rețea sau panou de 0,5 W) |
| *referință: magnetometru* | | eveniment, debounce 20 s | 99,64% | 0,00 | 20 s | 10 J/zi | ≥10 ani |

- **„Confirmare rapidă”** (optimizare proprie): când o citire contrazice starea curentă, senzorul face 2 ping-uri de
  confirmare la 10 s distanță, în loc să aștepte perioada întreagă. Latența p95 scade de la 211 s la 87 s practic fără
  cost energetic. **Restricție găsită de optimizare:** fereastra de confirmare `(K-1) × gap` trebuie să fie mai lungă decât
  trecerea unui pieton sau a unei mașini peste senzor (~20 s). Cu un gap de 5 s, fantomele cresc de 40 de ori.
- **Senzor acoperit (zăpadă, murdărie):** e defectul tipic al ultrasonicului montat în carosabil. Firmware-ul îl recunoaște
  după K citiri < 5 cm și trimite flag-ul „obturat”. Backend-ul scoate locul din numărătoare, ca să nu fie promis ca liber,
  și ridică o alertă în dashboard. În sistemul live, 1% din senzorii din carosabil se acoperă în timpul rulării.
- **Recomandare pentru articol:** ultrasonicul e ieftin și precis montat *deasupra* locului, cu alimentare. Pe baterie,
  în carosabil, ține ~3 ani, față de ≥10 ani la magnetometru. E un compromis de declarat explicit.

## Arhitectura

```
 4000 senzori ultrasonici ──UDP :1700 (cadre binare 22 B, CRC-16 + HMAC)──► gateway ──MQTT QoS1──► broker :1883 ──► backend :8080
 (sensors.py)                 ◄── ACK autentificat 11 B ──                 (gateway.py)            (broker.py)      (backend.py)
 contoare barieră + stație de sol CubeSat (feeds.py) ─────────────────MQTT QoS1──────────────────►┘                 │
                                                                     SQLite ◄─────────────────────────────────────┤
                                       dashboard operator (web/live.html) ◄── REST + WebSocket ──────────────────┤
                                       aplicația Android (mobile/)        ◄── REST + WebSocket (Wi-Fi local) ────┘
```

| Proces | Ce face | Concepte de rețea demonstrate |
|---|---|---|
| `broker.py` | broker MQTT 3.1.1 scris de la zero (asyncio): QoS 0/1, retained, wildcard, keepalive, Last Will, sesiuni persistente, autentificare | protocol aplicație peste TCP, publish/subscribe; **testat cu clientul standard paho-mqtt**, deci e înlocuibil cu Mosquitto |
| `sensors.py` | câte un nod ultrasonic virtual per loc, cu profilul montajului; pierderi radio injectabile; defecte injectate | UDP, ACK + retransmisie cu backoff exponențial, numere de secvență, jitter anti-sincronizare |
| `gateway.py` | validează (lungime → CRC → registru → MAC), trimite ACK, deduplică, anti-replay, store-and-forward cu coalescing | integritate, autentificarea nodurilor, idempotență, toleranță la căderea uplink-ului |
| `feeds.py` | contoare la barieră + numărare din imagini satelitare, livrate doar la trecerea CubeSat-ului (95 min) | ferestre de contact, date întârziate |
| `backend.py` | stare din MQTT (inclusiv retained după restart), latență per mesaj, senzori tăcuți sau obturați, istoric, SQLite, REST + WebSocket | stație de sol, observabilitate, API pentru clienți |

**API-ul backend-ului:**

| Endpoint | Ce întoarce |
|---|---|
| `GET /api/summary` | totaluri: locuri libere, parcări live, ora simulată, număr de alerte |
| `GET /api/lots?lat=&lon=&only_free=` | parcările (sortate după distanță dacă se dă poziția) |
| `GET /api/lots/{id}` | detaliu: fiecare loc (liber / ocupat / defect, distanța măsurată, bateria), istoricul zilei |
| `GET /api/nearest?lat=&lon=&min_free=` | cele mai apropiate parcări cu locuri libere |
| `GET /api/alerts` | senzori obturați, baterie slabă, senzori tăcuți, gateway-uri offline |
| `WS /ws` | în timp real: parcările modificate + rezumatul + metricile de rețea |

**Topicuri MQTT:**

| Topic | Conținut | QoS / retained | Publicat de |
|---|---|---|---|
| `parksync/v1/spot/{lot}/{n}` | starea unui loc, distanța măsurată, flag-ul „obturat” | QoS 1, retained | gateway |
| `parksync/v1/lot/{lot}/count` | numărul de mașini | QoS 1, retained | barieră / satelit |
| `parksync/v1/gateway/{gw}/status` | `online` / `offline` | retained | Last Will al gateway-ului |
| `parksync/v1/gateway/{gw}/stats` | metrici | QoS 0 | gateway |

**Cadrul radio v2 (22 B, față de ~150 B ca JSON):**

| Octeți | Câmp |
|---|---|
| 1 | versiune + tip |
| 4 | `sensor_id` |
| 2 | `seq` |
| 1 | flag-uri: ocupat, baterie slabă, **obturat** |
| 2 | baterie (mV) |
| 2 | **distanța măsurată (cm)** |
| 4 | timestamp (ms) |
| 2 | CRC-16/CCITT |
| 4 | HMAC-SHA256 trunchiat |

Cheia fiecărui nod se derivă din cheia master și ID-ul nodului: `K = HMAC(master, id)`.

**Surse de date pe tipuri de parcare:**

| Sursă | Unde | Actualizare | Parcări |
|---|---|---|---|
| Senzori ultrasonici pe stâlp | parcări la sol | timp real | 3.571 de locuri în demo |
| Senzori ultrasonici în carosabil | parcări pe marginea străzii | timp real | 429 de locuri în demo |
| Contor la barieră | parkinguri supraetajate și subterane | timp real | 20 |
| Imagine satelitară | parcări mari de suprafață (mall-uri, periferie) | la trecerea satelitului (95 min) | 29 |

## Rezultate live

Datele vin din 4.000 de senzori ultrasonici (3.571 pe stâlp, 429 în carosabil), într-o rețea reală pe localhost, cu
timpul simulat accelerat de 60 de ori. Rapoartele complete sunt în `results/live_report_*.md`. Acuratețea e procentul
senzorilor pentru care harta din backend arată exact starea detectată de senzor (senzorii obturați sunt excluși).

| Fază | Coalescing, 2% pierderi | Coalescing, 20% pierderi | FIFO, 2% pierderi |
|---|---|---|---|
| 1. Normal: acuratețe / latență p50 / p95 | 99,97% / 2 / 6 ms | 99,77% / 3 / 314 ms | 99,92% / 2 / 10 ms |
| 2. Atac radio (200 de cadre) | 99,87%, toate respinse | 99,82%, toate respinse | 99,80%, toate respinse |
| 3a. Broker căzut 15 s | 91,87% | 91,67% | 91,82% |
| 3. La 15 s după repornirea brokerului | 99,82% (p95 8,2 s: backlog livrat) | 99,92% | 99,90% |
| 4. Gateway căzut 10 s | 94,39% | 94,29% | 94,27% |
| 4c. După un heartbeat | **99,97%** | 99,87% | 99,97% |
| Buffer maxim în gateway | 4.000 | 3.994 | 4.745 |
| Senzori în carosabil: energie → baterie | 36 J/zi → 2,8 ani | 40 J/zi → 2,5 ani | 36 J/zi → 2,8 ani |

Ce arată:
- **Atacul.** 50 de cadre cu MAC fals, 50 de la noduri neînrolate și 50 corupte au fost respinse fără ACK. Replay-urile au primit ACK, dar n-au fost publicate.
- **Pana de broker.** Gateway-ul a ținut ~4.000 de mesaje în buffer, fără niciun mesaj pierdut din partea senzorilor. Harta revine la ~99,9% în mai puțin de 15 s după repornire.
- **Crash-ul gateway-ului.** Senzorii pierd mesajele din cele 10 s (~2.200 au eșuat după 3 retransmisii), deoarece nu bufferează local. Heartbeat-ul aduce harta înapoi la ~100%.
- **Senzorii acoperiți.** 4 senzori din carosabil au fost acoperiți în timpul fiecărei rulări. Toți au fost detectați, scoși din numărătoare și semnalați ca alerte în dashboard.
- **20% pierderi radio.** Acuratețea rămâne ~99,8%, dar p95 urcă la ~314 ms (o retransmisie), iar bateria senzorilor din carosabil scade de la 2,8 la 2,5 ani.
- **Coalescing vs FIFO, live.** Câștigul e mai mic decât prezicea simularea: ~15% mai puține mesaje în buffer, cu acuratețe practic egală după revenire. Pe localhost, backlog-ul se golește în sub o secundă. Pe un uplink lent, efectul prezis de simulare ar conta. O concluzie onestă pentru articol: **simularea a supraestimat beneficiul în condiții de rețea locală rapidă.**

### Bug-uri reale găsite de experiment (de pus în articol, la „lecții învățate”)

1. **Socket UDP „surd” pe Windows după un atac.**
   - *Cauza:* gateway-ul trimitea ACK-uri spre socketul închis al atacatorului. Windows răspunde cu ICMP „port unreachable”, iar următorul `recvfrom` eșuează cu `WSAECONNRESET` (10054).
   - *Efectul:* bucla asyncio implicită (Proactor) nu mai re-armează citirea, deci gateway-ul nu mai primește nimic, dar pare „online”.
   - *Soluția:* `SelectorEventLoop` pentru procesele UDP (`common.udp_loop_factory`).
2. **Heartbeat-uri sincronizate („thundering herd”).**
   - *Cauza:* senzorii porniți în aceeași fereastră de 3 s trimiteau heartbeat-urile toți odată.
   - *Efectul:* rafale de ~4000 de mesaje la fiecare 20 s, cu liniște între ele.
   - *Soluția:* primul heartbeat decalat aleator, plus jitter de ±10% la fiecare ciclu.
3. **Colaps de congestie în broker.**
   - *Cauza:* prima versiune retrimitea pe timer (la 5 s) toate mesajele QoS 1 neconfirmate.
   - *Efectul:* după pana de broker, backend-ul a rămas în urmă, iar retrimiterile l-au îngropat în duplicate (0 mesaje noi/s, acuratețe 59%).
   - *Soluția:* retrimitere doar la reconectare, cum cere MQTT 3.1.1.
4. **Flota de senzori oprită de un fișier blocat.**
   - *Cauza:* `os.replace` eșua cu WinError 5 când launcher-ul sau OneDrive aveau fișierul deschis.
   - *Efectul:* excepția a oprit toți cei 4.000 de senzori.
   - *Soluția:* buclele auxiliare tolerează erorile de I/O, iar launcher-ul raportează procesele oprite neintenționat.
5. **Procese „zombie” pe Windows.** `python.exe` din venv e un stub care pornește interpretorul real ca proces copil. Launcher-ul folosește `taskkill /T`.
6. **Pregătirea senzorilor ultrasonici dura 35 s.** Modelul simula fiecare din cele ~35 de milioane de ping-uri/zi în Python. Soluția: vectorizare cu numpy (bucla rulează doar peste citirile care contrazic starea) plus calcul pe toate nucleele. Durata a scăzut la ~5 s, cu rezultate identice.

## Datele despre Cluj

- **Precedent real:** CityParking Cluj (2020), cu senzori Bosch implementați de Telekom. La lansare acoperea
  367 de locuri pe 10 străzi din zona centrală, iar planul era de peste 1.200 de senzori. Datele nu sunt publice, deci simulăm.
- **OpenStreetMap:** 887 de parcări, dintre care 577 publice, plus 592 de locuri desenate individual.
  Doar 98 de parcări au capacitatea completată.
- **Capacitatea lipsă** se estimează din suprafață, cu o constantă calibrată pe cele 76 de parcări din Cluj cu capacitate
  cunoscută: 22 m²/loc la sol și 16,5 m²/loc pe marginea străzii. Eroarea per parcare e de ~30%.
- **Total estimat:** ~44.400 de locuri, dintre care ~32.400 publice, față de ~51.000 cât raportează primăria.

**Imaginile satelitare, cu realism.** Sentinel-2, care e gratuit, are rezoluție de 10 m, deci nu poate număra mașini.
Pentru asta e nevoie de imagini de 0,3–0,5 m (ortofoto ANCPI, Esri World Imagery sau imagini comerciale).
Releul CubeSat e potrivit pentru agregate (numărul de mașini dintr-o parcare mare), nu pentru starea live a fiecărui loc:
în simulare, cu o trecere la 95 min, acuratețea la nivel de loc e de doar ~85%.

## Limite (de spus explicit în articol)

- Ocuparea e simulată din profiluri orare ipotetice pe zone, nu din date reale.
- Erorile de ecou ale senzorului ultrasonic (1% fals ocupat, 2% mașină ratată) și energia per ping (15 mJ) sunt
  ipoteze. Trebuie măsurate pe un prototip real, de exemplu JSN-SR04T + ESP32, cu un multimetru în serie.
- Rețeaua live rulează pe localhost: latențele măsoară stiva software (UDP, MQTT, Python), nu propagarea radio.
- Brokerul propriu nu are QoS 2, TLS sau persistență pe disc. În producție s-ar folosi Mosquitto cu TLS.
- Cheia master e una de demo, scrisă în cod. Backend-ul nu are autentificare pentru API.
- Aplicația mobilă nu a fost testată pe un dispozitiv real.
