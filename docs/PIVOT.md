# ParkSync, pivot spre business: „Airbnb pentru locuri de parcare” în Cluj-Napoca

Document de lucru pentru echipă și pentru Innovation Labs. Ultima actualizare: 23 noiembrie 2026.
Cifrele de piață au sursă; ce e ipoteză e marcat ca ipoteză.

## 1. Promptul, rescris (ce construim)

> Construiește ParkSync ca **piață cu plată pentru locuri de parcare private din Cluj-Napoca**, după modelul
> Airbnb / BlaBlaCar: proprietarii (gazdele) își listează locul pe intervalele în care nu îl folosesc, șoferii îl
> rezervă și plătesc în aplicație, iar platforma reține un **comision din fiecare rezervare**.
>
> 1. **Două interfețe în aceeași aplicație**, cu comutator „Parchez” / „Închiriez”: șoferul caută, compară și
>    plătește; gazda își administrează locurile, orarul, prețul, rezervările și câștigurile.
> 2. **Prețul îl alege gazda, dar într-un interval dat de noi.** Intervalul pornește de la tariful celei mai apropiate
>    alternative publice (zona 1 / zona 2, parkinguri cu barieră, mall) și e plafonat sub ea, ca șoferul să plătească
>    **întotdeauna mai puțin decât în parcarea publică** din zonă, inclusiv comisionul. Recomandarea din interval
>    ține cont de cerere: ocuparea live a parcărilor din jur (senzorii noștri), numărul de căutări din zonă,
>    ora și ziua, sărbători și evenimente (calendar), plus ce a acceptat piața la prețuri similare.
> 3. **Abonamente**: șoferul care merge zilnic la muncă își păstrează același loc în zilele și la orele lui
>    (ex. L–V 08:00–17:00), cu reducere față de rezervările la bucată și plată lunară automată.
> 4. **Plată simplă**: card, Google Pay, Apple Pay. Banii se blochează la rezervare și se încasează la plecare
>    (detectată de senzor), ca depășirea să se taxeze automat. Gazda își vede soldul și cere virarea în cont.
> 5. **Încrederea rămâne avantajul**: sosirea și plecarea se măsoară de senzorul ultrasonic al locului, deci
>    nu există dispute despre cine a stat cât. Scorul de încredere al șoferului îi dă marjă mai mică și acces la
>    locurile mai bune.
> 6. Verifică piața înainte de fiecare decizie: concurenți, comisioane, tarife oficiale din Cluj.

## 2. Ce există deja (verificat 23 nov 2026)

| Cine | Ce face | Model de bani | Relevanță |
|---|---|---|---|
| **sirch.** (Cluj, lansat aug 2026) | Exact ideea noastră: gazde cu locuri private (curți, garaje, alei) listează intervale și preț; șoferii rezervă și plătesc în aplicație | **20% din suma gazdei**, șoferul nu plătește taxă în plus | **Concurent direct**, cu 3+ luni avans. Țintă: 400–500 de locuri până la finalul lui 2026. Incubat la UBB, apoi Campus Founders (Heilbronn). [cluj24.ro, 4 aug 2026](https://cluj24.ro/doi-tineri-din-cluj-vor-sa-rezolve-criza-parcarilor-cu-o-aplicatie-proprietarii-isi-pot-inchiria-locul-cand-nu-il-folosesc-300064.html) |
| **yeParking** (Cluj, Brașov, Iași, din 2019) | Park sharing: îți pui locul la dispoziție când lipsești, primești acces la alte locuri | Aplicație gratuită, reduceri/parteneri | „Peste 3.000 de locuri în sistem” (2020). Model comunitar, nu tranzacțional. [yeparking.ro](https://yeparking.ro/blog/33) |
| **ParkApp.ro** | Anunțuri de închiriere lunară, contact direct cu proprietarul | Fără plată în aplicație | Reper pentru abonamente: în Cluj, preț median **60 €/lună (~321 lei)** din 27 de anunțuri active (snippet de căutare; pagina arăta 43 de locuri la verificare). [parkapp.ro/cluj](https://www.parkapp.ro/cluj) |
| **TPARK, UPPARK, Cluj Parking** | Plata parcării publice / locuri libere în parkingurile cu barieră | Taxă de serviciu la plată | Nu închiriază locuri private, dar sunt obiceiul de plată al șoferilor. |
| **YourParkingSpace** (UK) | Piață P2P matură | **+20% adăugat peste prețul gazdei**, plătit de șofer | [support.yourparkingspace.co.uk](https://support.yourparkingspace.co.uk/hc/en-us/articles/211994145-Do-you-charge-commission) |
| **JustPark** (UK) | Piață P2P, sugerează prețul din cererea locală | Comisioane mari, criticate public de gazde | [justpark.com](https://www.justpark.com/resource-centre/how-to-price-your-parking-space-a-space-owner-guide-to-getting-it-right) |

**Concluzie sinceră:** ideea nu e nouă în Cluj. Nu putem câștiga doar cu „și noi facem asta”. Diferențiatorii reali:

1. **Senzor pe fiecare loc** → sosire/plecare/depășire măsurate, nu declarate. Fără dispute, depășirea se
   taxează automat, gazda vede live dacă locul e liber. Nici sirch, nici yeParking nu au asta.
2. **Abonamente pentru navetiști**, cu loc garantat în zilele lor. E produsul cu cea mai mare valoare per client
   (vezi calculul de la §3).
3. **Preț garantat sub piață**, calculat din tarifele oficiale și din ocuparea live a parcărilor publice.
4. **Comision mai mic pentru gazdă** (10% față de 20% la sirch): în faza de lansare, oferta (locurile) e partea
   greu de adus.

## 3. Tarifele din Cluj (reperul nostru de preț)

| Alternativă | Tarif 2026 | Sursa |
|---|---|---|
| Stradal zona I | **8 lei/oră**, maximum 2 ore; card prin TPARK 8,80 lei/oră | [Ziarul Făclia, 19 dec 2025](https://ziarulfaclia.ro/tarifele-la-parcari-la-cluj-napoca-pentru-2026/), [visitcluj.ro](https://visitcluj.ro/tourist_spot/parcarea-cu-plata-orara/), [tpark.io](https://tpark.io/oras/plata-parcare-cluj-napoca/) |
| Stradal zona II | **3 lei/oră** | aceleași |
| Parking Unirii / Mihai Viteazul | 8 lei/oră primele 2 ore, apoi **16 lei/oră** (8 ore = 112 lei) | [primariaclujnapoca.ro](https://primariaclujnapoca.ro/parcari/parkinguri/parcare-cu-tarifare-orara-in-parkinguri/) |
| Parking Moților (L–V, 7–19) | 8 lei/oră (8 ore = 64 lei); noaptea 7,5 lei | idem |
| Cipariu, Hașdeu (vizitatori) | 3 lei/oră, 72 lei/24 h | idem |
| Parkinguri de cartier (Primăverii, Băișoara, Mogoșoaia) | 3 lei prima oră, 9 lei pentru 8 ore, 12,5 lei/24 h | idem |
| Park & Ride | 5 lei pentru 6–12 ore, 16 lei/24 h, 401 lei/30 de zile | idem |
| Iulius Mall | 5 lei/oră (07–24) | [cluj.iuliusmall.com](https://cluj.iuliusmall.com/ro/regulament-parcare) |
| Parcare aeroport | 400 lei/lună | [airportcluj.ro](https://www.airportcluj.ro/transport-si-acces/parcare/) |
| Abonament rezidenți, zona centrală 2 | 148 lei/lună (persoane fizice) | Ziarul Făclia |
| Abonament rezidenți cartier | 94 lei/an (loc), 165 lei/an (parking) | Ziarul Făclia |

Ce înseamnă pentru produs:

- **Centrul e locul unde avem cel mai mult de oferit.** Un navetist în zona I nu poate sta legal 8 ore pe stradă
  (maximum 2 ore), iar în Parking Moților plătește 64 lei/zi (~1.340 lei/lună lucrătoare). Un abonament
  ParkSync de ~290 lei / 4 săptămâni, într-o curte la 5 minute de mers, e de peste 4 ori mai ieftin.
- **În cartiere, publicul e foarte ieftin** (3 lei/oră, 165 lei/an pentru rezidenți). Acolo marja e mică, iar
  prețul recomandat iese jos, ceea ce e corect.
- **Locurile atribuite de primărie nu pot fi subînchiriate.** Acceptăm doar locuri în proprietate privată
  (curți, garaje, parcări de bloc private, parcări de firmă), ca și sirch.

## 4. Modelul de bani (ipoteze de testat)

- Gazda alege prețul pe oră **în intervalul recomandat**. Peste 6 ore se plătește cel mult prețul a 6 ore
  (plafon zilnic, ca la JustPark), ca să fim competitivi pentru navetiști.
- **Comision gazdă 10%** (sirch: 20%). **Taxă de serviciu șofer 7%**, afișată separat la plată, ca la Airbnb.
  Plafonul intervalului e pus astfel încât preț + 7% să rămână sub alternativa publică.
- **Abonament**: zilele și orele alese × 4 săptămâni, cu reducere stabilită de gazdă (implicit 40%), plătit
  la 4 săptămâni; aceleași comisioane. Plafon: 85% din chiria lunară mediană a unui loc închiriat 24/7 în Cluj
  (~321 lei, ParkApp), pentru că altfel navetistul ar închiria direct un loc din anunțuri. Locul e rezervat pe tot intervalul, chiar dacă șoferul nu vine într-o zi
  (nu i se scade scorul pentru o zi lipsă).
- Depășirea: dublul prețului pe oră pentru minutele peste marjă, încasată automat după ce pleacă mașina.
- Anulare gratuită până cu 30 de minute înainte. Mai târziu: jumătate din preț merge la gazdă.

Exemplu, zona I: gazda cere 5 lei/oră; șoferul stă 2 ore → plătește 10 + 0,70 = **10,70 lei** (stradal: 16 lei).
Gazda primește 9 lei, platforma 1,70 lei. Abonament L–V 08–17 la 4 lei/oră: plafon zilnic 6 ore → 24 lei/zi
× 20 zile = 480 lei, minus 40% = 288 lei, plafonat la 273 lei → șoferul plătește **292,11 lei / 4 săptămâni**
(cu taxa de 7%), față de ~1.340 lei în Parking Moților. Gazda primește 245,70 lei, platforma 46,41 lei.

**Realitate de business:** la 1,70 lei pe o rezervare scurtă, trebuie volum mare. Abonamentele (~45 lei/lună de
client) sunt ce poate susține afacerea. Recomandare: lansăm cu abonamentele din centru ca produs principal.

## 5. Prețul recomandat („AI”-ul de preț), cum funcționează acum

Implementat în `parksync_live/pricing.py`, explicabil (fiecare recomandare vine cu motivele ei):

1. **Reperul**: cea mai ieftină alternativă publică relevantă din apropiere (tabelul de la §3,
   `data/market_prices.json`), ținând cont de program (zona I se plătește 07–21, noaptea e gratuit).
2. **Intervalul**: maximum = 85% din reper (cu taxa de 7% rămâne sub reper), minimum = 35% din reper, nu sub 1 leu.
3. **Indicele de cerere (0–1)** din: ocuparea live a parcărilor publice pe o rază de 700 m (senzorii noștri),
   profilul orar/zilnic, căutările din zonă raportate la oferta de locuri private, evenimentele din calendar
   (`data/events.json`: BT Arena, Cluj Arena, Sala Polivalentă etc.) și sărbătorile legale.
4. **Învățare din piață**: pentru fiecare zonă, aplicația ține evidența prețurilor la care locurile au fost
   afișate și a celor la care au fost rezervate (posterior Beta pe rata de rezervare) și mută recomandarea spre
   prețul cu venit așteptat maxim. La început nu are date și folosește doar regulile; devine mai bună cu fiecare
   rezervare. Un model antrenat (gradient boosting pe istoric) are sens abia după câteva mii de rezervări reale.

Nu pretindem mai mult decât face: e un model statistic simplu și transparent, nu o rețea neuronală.

## 6. Plăți

- În prototip: **procesator simulat** (fără bani reali), cu aceleași etape ca un procesator real: autorizare
  la rezervare, încasare la plecare, anulare/restituire, plată separată pentru depășire.
- Șoferul plătește cu card, Google Pay, Apple Pay sau din soldul ParkSync (câștigurile lui ca gazdă).
  Aplicația nu vede și nu păstrează date de card: în prototip se adaugă un „card de test”.
- Pentru lansare: **Stripe** (PaymentSheet are card, Google Pay și Apple Pay; Connect face plățile către gazde
  și verificarea identității lor) sau un procesator local (Netopia, EuPlătesc). Necesită firmă (SRL), cont
  de comerciant, facturare (e-Factura) și un build propriu al aplicației (nu Expo Go).

## 7. Riscuri de spus la Innovation Labs

- **Concurență directă** (sirch) deja pe piață → diferențiere prin senzor + abonamente + comision mai mic.
- **Oul și găina**: fără locuri nu vin șoferii. Lansare pe 2–3 zone din centru (Gheorgheni, Andrei Mureșanu,
  zona UTCN/UMF), cu firme care au parcări goale noaptea și în weekend.
- **Juridic și fiscal**: locurile de la primărie nu se subînchiriază; gazdele au venit impozabil (cedarea
  folosinței bunurilor), răspunderea pentru daune trebuie acoperită prin termeni și eventual asigurare.
- **Costul senzorului** (~ESP32 + JSN-SR04T + baterie): trebuie inclus în calculul de rentabilitate per loc;
  alternativă pentru început: confirmare prin aplicație + senzor doar pentru gazdele „Verificat”.
- **Unit economics**: comisioane mici per rezervare; abonamentele trebuie să fie majoritare.

## 8. Ce e gata în cod (iterația 1) și ce urmează

Gata în această iterație: prețuri în lei, comisioane, procesator de plată simulat cu metode de plată,
abonamente lunare, interval de preț recomandat cu explicații, comutator șofer/gazdă în aplicație, ecran de plată.

Urmează: Stripe în mod test (build EAS), virări reale către gazde (Connect), calendar personal (Google Calendar)
pentru orarul gazdei, feed real de evenimente, panou de analiză pentru gazdă (venit pe lună, grad de ocupare),
termeni și condiții, pitch deck pentru Innovation Labs.
