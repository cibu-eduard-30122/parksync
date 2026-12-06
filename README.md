# ParkSync Cluj

Sistem IoT de parcare inteligentă pentru Cluj-Napoca: **senzori ultrasonici** pe locuri, gateway, broker MQTT,
backend, dashboard web pentru operator și **aplicație Android (React Native / Expo)** pentru șoferi.
Peste parcările publice, aplicația adaugă **ParkSync Market**: o piață cu plată pentru locuri private („Airbnb pentru
parcări”): gazdele își închiriază locul pe orele în care nu-l folosesc, la un preț ales într-un interval calculat din
tarifele publice; șoferii rezervă o dată sau cu abonament, plătesc cu cardul, Google Pay sau Apple Pay, iar platforma
reține un comision. Încrederea se măsoară: senzorul locului vede sosirea și plecarea. Analiza de piață și modelul de
business sunt în [`docs/PIVOT.md`](docs/PIVOT.md).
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
| Piața de locuri private: conturi, orare, rezervări, abonamente, plăți în lei | `parksync_live/market.py`, `market_api.py` | gata |
| Prețul: interval din tarifele publice, recomandare după cerere și calendar, învățare din rezervări | `parksync_live/pricing.py`, `data/market_prices.json`, `data/events.json` | gata |
| Plăți: metode (card, Google Pay, Apple Pay, sold), autorizare / încasare / restituire, virări | `parksync_live/payments.py` | procesator **simulat** |
| Modelul de încredere (marjă adaptivă) și potrivirea după cost generalizat | `parksync_live/trust.py`, `matching.py` | gata |
| Căutare de destinații: nume parțiale, prescurtări, greșeli de tastare, stradă + număr | `parksync_live/search.py`, `scripts/fetch_search_index.py` | gata |
| Simulare cu 900 de șoferi și 350 de gazde | `scripts/simulate_market.py` → `results/market_report.md` | gata |
| Aplicația Android (Expo SDK 58, Expo Router, react-native-maps) | `mobile/` | rulează pe telefon prin Expo Go |
| Articolul științific (șablon IEEE, în română) | `docs/articol/ParkSync_articol_IEEE.docx` și `.pdf`; se regenerează cu `articol.py` + `figuri.py` | gata |
| Prezentarea (16 slide-uri, tranziții Morph, animații, agendă interactivă) | `docs/prezentare/ParkSync_prezentare.pptx`; se regenerează cu `prezentare.py` | gata |
| Experiment live cu defecte (atac, pană broker, crash gateway) | `scripts/run_live.py --experiment` → `results/live_report_*.md` | gata |
| Teste Python (67) | `tests/` | trec |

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
- **Explorează:** harta cu parcări publice (număr de locuri libere) și locuri private (preț), plus recomandările „Pentru tine, acum”.
- **Planifică parcarea:** destinație (căutare locală peste 7.300 de locuri, 1.215 străzi și 22.000 de adrese din OpenStreetMap), ora sosirii, durata și prioritatea (preț mic / echilibrat / aproape).
- **Potriviri:** opțiunile ordonate după potrivire, fiecare cu motivele ei.
- **Loc privat:** gazda, orarul, prețul, marja ta și până când poți rămâne; de aici se rezervă.
- **Rezervare:** numărătoare inversă până la plecare, starea senzorului locului (sosirea și plecarea se detectează singure), prelungire, nota de la final.
- **Notificări de plecare** (`src/lib/reminders.ts`): telefonul programează local câte o notificare cu 15 min înainte de
  începutul rezervării, cu 15 min înainte de sfârșit, la ora de plecare și la 10 min după, dacă mașina e încă pe loc.
  Se resincronizează la pornire, la revenirea în aplicație, la fiecare minut și imediat după o prelungire sau o plecare
  (id-ul notificării conține ora de sfârșit, deci o prelungire le mută singură). Apăsarea deschide rezervarea. Se opresc
  din Profil. Merg în Expo Go: doar notificările push trimise de server cer un build propriu.
- **Locul meu:** locurile pe care le împrumuți, orarul lor, cine vine și cât ai câștigat.
- **Două interfețe, ca la Airbnb:** din Profil treci între modul **șofer** (Explorează, Rezervări) și modul **gazdă**
  (Locurile mele: câștiguri, sold, abonați, locuri; Rezervări primite).
- **Plată:** la rezervare vezi prețul gazdei, taxa de serviciu de 7% și totalul, apoi alegi cardul, Google Pay, Apple Pay
  sau soldul. **Abonament:** zilele și orele tale, prețul pe 4 săptămâni și cât economisești față de rezervările la bucată.
- **Gazda** alege prețul în intervalul recomandat pentru locul de pe hartă, vede de ce („cea mai ieftină alternativă:
  stradal zona I, 8 lei/oră…”) și cât ar câștiga pe lună, și decide dacă acceptă abonamente și cu ce reducere.
- **Profil:** comutatorul șofer / gazdă, scorul de încredere explicat, soldul, metodele de plată, verificările contului,
  notificările de plecare, adresa serverului.

Pentru o previzualizare rapidă în browser, fără telefon (harta folosește acolo plăci OpenStreetMap simple):

```bash
npm run web
```

Contul demo („Încearcă cu contul demo”) intră fără parolă într-un cont cu istoric, generat local la prima pornire a backend-ului.

Verificări rulate: `npx tsc --noEmit`, `npx expo lint`, `npx expo-doctor` (20/20), `npx expo export --platform android`
(bundle-ul Android se compilează) și parcurgerea tuturor ecranelor în browser, inclusiv o rezervare completă.
**Nu a fost rulată pe un telefon**, pentru că pe laptop nu există Android SDK: harta nativă (Google Maps cu stil întunecat),
vibrațiile și stocarea securizată a sesiunii sunt neverificate.
Pentru un APK instalabil (`eas build`) e nevoie de o cheie Google Maps pentru Android (`androidGoogleMapsApiKey` în
config plugin-ul `react-native-maps`). Expo Go funcționează fără cheie.

### Simulare, experimente, teste

```bash
.venv\Scripts\python scripts\optimize_ultrasonic.py
```

```bash
.venv\Scripts\python scripts\simulate_market.py
```

```bash
.venv\Scripts\python scripts\run_live.py --experiment
```

```bash
.venv\Scripts\python -m pytest tests
```

## ParkSync Market: locuri private cu plată, pe încredere

Un loc privat stă gol cât proprietarul e plecat. Gazda îi pune un orar săptămânal („L–V 08:00–17:00”), un preț pe oră
în lei și, opțional, un scor minim cerut șoferilor. Șoferul rezervă un interval (sau se abonează) și trebuie să plece
înainte de întoarcerea gazdei.

**Bani (ipoteze de business, de testat; detalii în `docs/PIVOT.md`):**

| Ce | Regula |
|---|---|
| Prețul pe oră | ales de gazdă în intervalul permis: maximum 85% din cea mai ieftină alternativă publică din apropiere, minimum 35% (cel puțin 1 leu) |
| Plafon zilnic | peste 6 ore se plătește cel mult prețul a 6 ore |
| Comisioane | gazda: 10% (concurentul direct din Cluj, sirch., reține 20%); șoferul: taxă de serviciu de 7%, afișată separat |
| Abonament | zilele și orele alese, pe 4 săptămâni, cu reducerea gazdei (30–50%), plafonat la 85% din chiria lunară mediană a unui loc 24/7 (~321 lei); o zi nefolosită nu scade scorul |
| Plata | suma se blochează pe card la rezervare și se încasează la plecare; depășirea se plătește separat, cu aceeași metodă |

Tarifele de referință (zona I 8 lei/oră, zona II 3 lei/oră, Parking Unirii 16 lei/oră după 2 ore, parkinguri de cartier
3 lei prima oră etc.) sunt în `data/market_prices.json`, cu sursele. Exemplu în zona I: interval 3–6,50 lei/oră; o
rezervare de 2 ore la 5 lei costă 10,70 lei cu taxa, față de 16 lei pe stradă.

**Prețul recomandat (`pricing.py`)** pornește de la reper și se mișcă în interval după un indice de cerere: ocuparea live
a parcărilor publice din jur (senzorii noștri), căutările din zonă față de oferta de locuri private, evenimentele și
sărbătorile din calendar (`data/events.json`; evenimentele de acolo sunt exemple de test, nu un program real). Peste
reguli, recomandarea învață din piață: pentru fiecare zonă de ~1 km numără afișările și rezervările la fiecare nivel de
preț (posterior Beta) și se mută spre prețul cu venit așteptat maxim. Fiecare recomandare vine cu motivele ei.

**Plățile (`payments.py`)** trec printr-un procesator **simulat**, cu etapele unuia real (autorizare, încasare, eliberare,
plată separată, restituire). Serverul nu primește și nu păstrează date de card; „cardurile” sunt etichete de test. Pentru
bani reali e nevoie de firmă, cont de comerciant (Stripe sau un procesator local) și un build propriu al aplicației.

**Reguli (în `market.py`, acoperite de teste):**

| Situație | Ce se întâmplă |
|---|---|
| Rezervare | suma (preț + taxă) se blochează; adresa exactă și instrucțiunile de acces apar abia acum |
| Plecare la timp | suma se încasează; gazda primește prețul minus 10%; scorul șoferului crește |
| Plecare întârziată (peste 5 min) | dublul prețului pe minutele depășite, plătit separat, ajunge la gazdă (minus 10%); scorul scade și marja viitoare crește |
| Anulare cu peste 30 min înainte | gratuită |
| Anulare târzie | gazda păstrează jumătate |
| Neprezentare (30 min fără sosire) | gazda primește tot; șoferul pierde din scor |
| Gazda anulează | restituire completă; scade scorul gazdei |

**Sosirea și plecarea le detectează senzorul locului.** Fiecare loc privat are propriul senzor ultrasonic (`PS-9xxxxx`).
Când senzorul vede o mașină în intervalul unei rezervări, rezervarea pornește singură; când vede locul liber, se încheie
singură, iar întârzierea se calculează din ora măsurată de senzor, nu din ce declară șoferul. Asta face scorul de
încredere greu de păcălit:

| Situație | Ce face sistemul |
|---|---|
| Mașina apare cu cel mult 10 min înainte de începutul rezervării | sosire înregistrată („văzută de senzor”) |
| Locul se eliberează în timpul rezervării | plecare înregistrată, cu întârzierea măsurată |
| Șoferul apasă „Am plecat”, dar senzorul încă vede mașina | refuzat: rezervarea se încheie când pleacă de fapt |
| Mașină pe loc cât gazda e plecată, fără rezervare | alertă pentru gazdă („ocupat fără rezervare”) |
| Senzor acoperit sau tăcut de peste 3 minute | sosirea și plecarea se confirmă din aplicație, ca rezervă |

Drumul unei citiri e același ca la parcările publice: nod senzor → radio (UDP, cadru de 22 B cu HMAC) → gateway → MQTT →
backend → piață. Senzorii locurilor private nu sunt în registrul gateway-ului: backend-ul îi **înrolează din mers**,
publicând pe MQTT `parksync/v1/enroll/{sid}` (retained), iar gateway-ul acceptă cadrele unui senzor doar după înrolare.
Măsurat prin rețeaua reală: sosirea apare în aplicație după ~4 s de la intrarea mașinii (3 citiri de confirmare + rețea).

În demo nu există o mașină reală, așa că ecranul rezervării are o secțiune **„Simulare pentru prezentare”**: butoanele
„Mașina intră” și „Mașina pleacă” trimit o comandă (`POST /api/demo/car` → MQTT `parksync/v1/sim/car/{sid}`) nodului
simulat al senzorului, care o raportează apoi prin gateway exact ca un senzor real. Cu un ESP32 + JSN-SR04T montat pe
un loc, procesul `private_nodes.py` dispare și nimic altceva nu se schimbă. Comanda e dezactivată cu `--no-demo`.

**Marja de încredere (`trust.py`).** Riscul gazdei e să-și găsească locul ocupat. În loc de o marjă fixă, fiecare șofer
primește una calculată din punctualitatea lui dovedită:

- `p` = probabilitatea să întârzie (estimare Beta-Binomială, cu prior de 1 întârziere din 5);
- `m` = întârzierea medie atunci când întârzie;
- marja `B = m · ln(p / ε)`, astfel încât riscul de a depăși marja să fie cel mult `ε` (implicit 3%).

Un cont nou are 40 de minute; după 20 de plecări la timp, 10 minute; cine întârzie des ajunge la peste o oră.

**Potrivirea (`matching.py`).** Opțiunile nu se sortează după distanță, ci după un cost generalizat în minute:
`2 × mers pe jos + preț / valoarea timpului + timp de căutat loc + risc`. Un loc privat rezervat nu are timp de căutare;
o parcare publică are o probabilitate de a mai avea loc la sosire, estimată din ocuparea de acum. Cursorul
„Preț mic ↔ Aproape” schimbă valoarea timpului. Lista scurtă păstrează cel puțin 4 locuri private, ca alternativă garantată.

**Căutarea de destinații (`search.py`).** Rulează local, peste un index construit din OpenStreetMap, deci ce caută
utilizatorii nu părăsește serverul. Înțelege nume parțiale în orice ordine și fără diacritice („camin 1f”, „spital copii”),
prescurtări („str observatorului 34”, „bd 21 decembrie”), greșeli de tastare („obsevatorului”), felul locului și cartierul
(„kaufland marasti”, „gara”) și adrese cu număr, rezolvate la poziția casei. Ordinea ține cont de potrivirea textului,
de importanța locului și de distanță. O căutare durează în medie ~8 ms. Indexul se reface cu
`python scripts/fetch_search_index.py`. Limită: găsește doar ce există în OpenStreetMap, cu numele de acolo.

### Simulare cu conturi de utilizatori

350 de gazde (pe pozițiile parcărilor private reale din OSM), 900 de șoferi cu punctualitate ascunsă și 8.864 de cereri
în 21 de zile, rulate cu exact codul din backend. Un conflict = gazda se întoarce și își găsește locul ocupat.

| Politica de marjă | Cereri potrivite | Conflicte / 1000 rezervări | Marjă medie |
|---|---|---|---|
| fixă 0 min | 61,1% | 10,5 | 0 min |
| fixă 30 min | 59,4% | 2,5 | 30 min |
| fixă 60 min | 57,7% | 0,4 | 60 min |
| **adaptivă, risc 3%** | 59,2% | **1,5** | 36 min |
| adaptivă, risc 1% | 57,8% | 0,4 | 58 min |

- Marja adaptivă reduce conflictele cu ~40% față de marja fixă de 30 min, pierzând 0,2 puncte procentuale din rezervări
  (rulare din 23 nov 2026, cu prețurile noi în lei; rularea anterioară, cu credite, dădea ~65%).
- Sistemul învață singur cine e punctual: marja medie scade săptămânal pentru șoferii punctuali (37 → 33 → 30 min) și
  crește pentru cei care întârzie cronic (48 → 66 → 77 min).
- **Câștigul e modest și numerele de conflicte sunt mici** (8 față de 13 în ~5.250 de rezervări), deci diferența are
  zgomot statistic. Adevărata limită e oferta: ~40% din cereri nu găsesc niciun loc privat la 10 minute de mers pe jos.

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
| `backend.py` | stare din MQTT (inclusiv retained după restart), latență per mesaj, senzori tăcuți sau obturați, istoric, SQLite, REST + WebSocket; înrolează senzorii locurilor private și le trimite citirile pieței | stație de sol, observabilitate, API pentru clienți, plan de control |
| `private_nodes.py` | câte un nod ultrasonic, în timp real, pentru fiecare loc privat înrolat; heartbeat la 60 s; în demo, mașina se mută prin comenzi | același protocol radio ca nodurile publice, înrolare dinamică |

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
| `parksync/v1/enroll/{sid}` | înrolarea senzorului unui loc privat | QoS 1, retained | backend |
| `parksync/v1/sim/car/{sid}` | doar demo: mașina simulată intră / pleacă | QoS 1 | backend |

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
6. **Buclă infinită după miezul nopții simulat.**
   - *Cauza:* după prima zi, `(86400 + t) - 86400` nu mai e exact `t` în virgulă mobilă, așa că programarea senzorului
     întorcea la nesfârșit același moment pentru „următoarea schimbare”.
   - *Efectul:* flota trimitea ~700 de mesaje/s și nu mai raporta nimic. A apărut abia la o rulare de peste 16 minute.
   - *Soluția:* toleranță de 1 ms la căutare, plus un test de regresie.
7. **Pregătirea senzorilor ultrasonici dura 35 s.** Modelul simula fiecare din cele ~35 de milioane de ping-uri/zi în Python. Soluția: vectorizare cu numpy (bucla rulează doar peste citirile care contrazic starea) plus calcul pe toate nucleele. Durata a scăzut la ~5 s, cu rezultate identice.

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
- Cheia master a senzorilor e una de demo, scrisă în cod. Datele parcărilor publice sunt accesibile fără cont.
- Piața: verificarea contului (email, telefon, număr de înmatriculare) e simulată, dintr-o apăsare. Sosirea și plecarea
  sunt detectate de senzorul locului, dar senzorii privați sunt simulați, iar în demo mașina se mută din aplicație.
  Senzorul vede că locul e ocupat, nu și ce mașină e: o mașină străină parcată în intervalul rezervării ar trece drept
  sosire. Recunoașterea plăcuței de înmatriculare ar închide și această breșă.
- Notificările de plecare sunt locale, programate de telefon. Dacă pleci mai devreme cu aplicația închisă, cele rămase
  sosesc totuși, până la următoarea deschidere a aplicației. Notificări push trimise de backend la evenimentul senzorului
  ar rezolva asta, dar cer un build propriu (EAS) și Firebase Cloud Messaging.
- Piața: comportamentul șoferilor și al gazdelor din simulare e ipotetic. Nu există date reale de utilizare.
- Juridic: locurile de reședință închiriate de la primărie nu pot fi, de regulă, subînchiriate. Modelul are sens pentru
  locuri aflate în proprietate (curți, garaje, parcări de firmă). Răspunderea pentru daune nu e tratată.
