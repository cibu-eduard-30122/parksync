# ParkSync: cercetare UX și pattern-uri de copiat

*Scris pe 11 dec 2026. Surse: pagini publice scrapate (Firecrawl) de la JustPark, YourParkingSpace (YPS), Parclick, SpotHero, ParkBee, Neighbor, Stashbee, sirch., yeParking, Airbnb, Baymard. Unde nu am o pagină scrapată, scrie „observat în produs”: acel lucru vine din cunoașterea generală a aplicației și trebuie verificat pe telefon înainte să-l copiem orbește.*

Paleta rămâne cea aprobată (`src/lib/theme.ts`): fundal `#F4F6FA`, suprafețe albe, bleumarin `#0C1E52` pentru acțiunea principală, galben `#FFB81C` pentru timp/preț/selecție, verde `#0E9F6E` doar pentru „gratuit / confirmat”. Fără dark mode ca aspect principal.

**Pe scurt, ce am învățat:**
1. Toți liderii au **aceeași căutare în 3 câmpuri**: *Unde → De la → Până la*, plus un selector de tip (orar / lunar / aeroport). Nimeni nu cere vehiculul în bara de căutare. Îl cer o singură dată, în profil sau la plată.
2. **Prețul total pe intervalul ales** e standardul (Airbnb l-a impus global în apr. 2025). Prețul pe oră e informație secundară.
3. Gazdele intră pe platformă din **siguranță + control + bani**, în ordinea asta. Neighbor pune garanția de 1M $ chiar sub hero. YPS și JustPark repetă întruna „tu decizi când”.
4. După rezervare, ecranul de rezervare devine un **„permis de parcare”**: adresă copiabilă, „Deschide în Waze/Google Maps”, instrucțiuni de acces, „Prelungește”, „Contactează gazda”.
5. sirch. (concurentul direct din Cluj) are deja un ton cald și local, dar e încă pre-lansare: Android doar cu pre-înregistrare, iPhone „la lansare”, suport pe WhatsApp. Ne putem diferenția prin finisaj și prin încrederea dată de senzor.

---

## 1. Acasă și căutare

### Ce fac ei
- **JustPark**: tab-uri *Hourly/Daily · Monthly · Airport*, apoi câmpul *Where?* (placeholder „Where would you like to park?”), *When? From / Until* precompletate cu ora curentă rotunjită și CTA plin „Find parking spaces”. Dedesubt: „Popular Parking Locations” ca tile-uri foto (Aeroport, Stadion, Navetiști, Gară). [justpark.com/how-it-works](https://www.justpark.com/how-it-works)
- **Parclick**: aceeași anatomie. Segmented control *Tickets · Monthly subscription · Airport*, apoi *Address, place or city*, *Arrival* (dată + oră separate), *Departure*. Pe mobil, bara se strânge într-un rezumat „12/12 - 10:00h → 12/12 - 12:00h”. [parclick.com](https://parclick.com/)
- **Stashbee**: chip-uri de categorie chiar sub hero (*Monthly Parking, Hourly Parking, Car Storage…*), fiecare cu filtrul pre-aplicat. [stashbee.com](https://stashbee.com/)
- **sirch.**: switch de rol pe homepage, *Parchez · Adaug un loc · Pentru afaceri*. Căutarea pornește de la oraș. [sirch.ro](https://sirch.ro/?lang=ro)
- **Airbnb**: bara de căutare în formă de pilulă (*Where / Check in / Check out / Who*) cu buton rotund de căutare, plus o bandă orizontală de categorii cu iconițe și subliniere pe cea activă. [superdesign.dev – Airbnb DLS](https://superdesign.dev/blog/airbnb-design-system)
- **SpotHero**: monthly e un tab separat pe ecranul de căutare. Vehiculul se cere la checkout. O recenzie publică se plânge că datele vehiculului s-au pierdut la schimbarea locului și că eroarea „mașina e prea mare” a apărut abia la plată. [App Store SpotHero](https://apps.apple.com/us/app/spothero-1-rated-parking-app/id499097243)

### Ce copiem noi (`src/app/(tabs)/index.tsx`, `search.tsx`)
**Above the fold, de sus în jos:**
1. Salut scurt („Bună, {prenume}”) și orașul: „Cluj-Napoca ▾”.
2. **Card de căutare** (alb, colțuri 20, umbră nivel 1):
   - Segmented: `Orar` · `Lunar (abonament)`. Aeroportul vine mai târziu, ca chip.
   - Rând 1: 📍 „Unde mergi?” (placeholder: „Adresă, loc sau cartier”), cu buton „Lângă mine” în dreapta.
   - Rând 2, două câmpuri jumătate-jumătate: „De la: Azi, 14:00” | „Până la: Azi, 16:00”. Valorile implicite sunt acum rotunjit la 15 min și +2 h. Pentru `Lunar`: „Din: 5 ian” + chip-uri `L–V` / `7 zile` / `Personalizat`.
   - CTA bleumarin pe toată lățimea: „Caută locuri”.
   - **Vehiculul NU stă în bară.** Afișăm un rând mic sub CTA, „🚗 CJ 12 ABC · Dacia Logan · schimbă”, citit din profil.
3. **Căutări recente** (max 3, orizontal): „UMF · azi 14–16”. Un tap re-rulează căutarea cu ora actualizată.
4. **Categorii rapide** (chip-uri cu ilustrație mică): `Lângă UMF/UTCN`, `Centru`, `Cluj Arena / BT Arena`, `Aeroport`, `Spitale`, `Abonament navetiști`.
5. Mai jos, nu above the fold: banner pentru gazde, „Ai un loc liber? Câștigă din el”.

**Filtre** (bottom sheet „Filtre”, cu numărul de filtre active pe buton):
- Preț: slider pe total, cu histogramă.
- Distanță de mers: `≤5 min` `≤10 min` `≤15 min`.
- Chip-uri on/off: `Rezervare instant`, `Acoperit`, `Încărcare EV`, `Acces 24/7`, `Supraveghere video`, `Cu barieră/poartă`, `Senzor ParkSync` (diferențiatorul nostru), `Potrivit SUV/dubă`.
- Înălțime maximă: chip-uri `fără limită` / `≥ 1,9 m` / `≥ 2,1 m`.
- Footer sticky: „Șterge tot” (link) + „Arată 23 locuri” (CTA cu număr live).

---

## 2. Rezultate

### Ce fac ei
- **Airbnb**: card cu foto rotunjită, inimioară de salvare, titlu, rating ★ și **preț total cu taxe** (standard global din apr. 2025, peste 17 milioane de oaspeți foloseau deja comutatorul). Badge „Guest favorite” pe foto, calculat din rating, recenzii și fiabilitate. [news.airbnb.com](https://news.airbnb.com/total-price-display-is-now-standard-globally), [Guest favorites](https://www.airbnb.com/help/article/3495)
- **JustPark**: argumentele de pe card sunt „reviews & photos” și distanța. Extinderea apare doar unde gazda o permite. Garanția de preț e „Best Price Guarantee: match + 20% credit”. [justpark.com/how-it-works](https://www.justpark.com/how-it-works)
- **SpotHero**: pin-uri pe hartă cu prețul scris în ele. Amenities pe facility: *Covered, Valet, On-Site Staff, EV Charging, 24/7*. Filtru dedicat „touchless”. [spothero.com](https://spothero.com/facility/18434/350-e-29th-st-4-parking), [touchless](https://spothero.com/about/touchless-parking)
- **YPS** pe homepage: „Lowest price guarantee”, „Cancel anytime”, „Switch cars anytime”, puse într-un tabel comparativ cu „Others”. [yourparkingspace.co.uk](https://www.yourparkingspace.co.uk/)

### Ce copiem noi (`results.tsx`, `components/cards.tsx`, `MapCanvas`)
- **Implicit: harta pe 60% din ecran + bottom sheet cu lista** (trage în sus = listă completă). Buton flotant „Listă / Hartă” centrat jos, bleumarin, pilulă.
- **Pin**: pilulă albă cu **totalul** („18 lei”). Pin-ul selectat devine galben `#FFB81C` cu text `#231700`. Pin cu ⚡ dacă locul are rezervare instant. Clustere numerice la zoom mic.
- **Anatomia cardului** (în ordine):
  1. Foto 16:9, colțuri 16, indicator de carusel. Badge stânga-sus: `Rezervare instant` (alb), `Senzor live` (verde) sau `Gazdă de încredere` (bleumarin pe alb). Inimioară dreapta-sus.
  2. Titlu, o linie: „Curte privată · str. Observatorului”. Tipul locului e primul cuvânt.
  3. Meta: „🚶 6 min până la UMF · ★ 4,9 (23)”.
  4. Chip-uri, max 3: `Acoperit` `24/7` `EV`.
  5. Rând de preț (exemplu pentru 14:00–18:00): **„38,52 lei total”** bold, dreapta, cu „9 lei/oră” mic și gri sub el. Totalul include taxa de serviciu. Sub preț, cu verde: „Anulare gratuită până la 13:30”.
- **Sortare** (chip deasupra listei): `Recomandate` (implicit) · `Cel mai ieftin` · `Cel mai aproape` · `Cel mai bine notate`.
- **Stare goală**: ilustrație și text, „Niciun loc liber 14:00–16:00. Încearcă 15:00–17:00 (4 locuri)”, cu CTA care aplică noul interval. Nu lăsăm utilizatorul la un ecran gol.

---

## 3. Pagina locului

### Ce fac ei
- **Airbnb** (observat în produs): galerie full-bleed, titlu, rând de fapte cheie, card gazdă (avatar, ani de activitate, Superhost), lista de amenities cu „Arată toate”, recenzii cu sub-scoruri, hartă cu locația aproximativă până la rezervare, politica de anulare, **bară sticky jos** cu prețul și CTA „Reserve”.
- **sirch.** promite exact acest set: „adresa, fotografii și instrucțiuni lăsate de proprietar”. Prețul și intervalul sunt „afișate înainte să confirmi”. [sirch.ro](https://sirch.ro/?lang=ro)
- **SpotHero**: „Things You Should Know” (taxă de supradimensionare peste 65″ înălțime / 181″ lungime, fără in/out etc.), afișat **înainte** de plată, nu doar pe permis. [spothero.com/faq](https://spothero.com/faq)
- **YPS**: datele private ale gazdei se văd doar după ce rezervarea e plătită. [YPS list-your-space](https://www.yourparkingspace.co.uk/list-your-space)

### Ce copiem noi (`spot/[id].tsx`, `lot/[id].tsx` pentru parcări de firmă)
De sus în jos:
1. **Galerie** (swipe, contor „1/6”, butoane rotunde albe *Înapoi* / *Salvează* / *Distribuie*). Prima poză arată intrarea, a doua locul propriu-zis.
2. **Titlu** („Loc în curte, Gheorgheni”) + „★ 4,9 · 23 recenzii · Gheorgheni”.
3. **Rândul de fapte cheie** (4 iconițe pe un rând): `Acoperit/Descoperit` · `Lățime 2,5 m` · `Înălțime max 2,1 m` · `Poartă cu cod`.
4. **Banda de încredere** (fundal `brandTint`): „Senzor ParkSync: locul e liber acum ✓ · Sosirea și plecarea se înregistrează automat.”
5. **Cardul gazdei**: avatar, „Gazdă: Maria · pe ParkSync din 2026 · răspunde în ~10 min”, bifă „Identitate verificată”, buton secundar „Scrie-i Mariei”.
6. **Acces**, înainte de rezervare: „Primești codul porții și indicațiile exacte după confirmare.” Adresa exactă e ascunsă până atunci, iar harta arată un cerc de ~150 m.
7. **Facilități**: 6 vizibile, „Vezi toate (11)”.
8. **De știut** (stilul SpotHero): „Fără ieșiri și intrări repetate”, „Nu se potrivește pentru dube > 2,1 m”, „Depășirea se taxează cu 2× tariful/oră”.
9. **Recenzii**: scor mare + 3 sub-scoruri (*Ușor de găsit*, *Acces*, *Corespunde descrierii*) + 2 recenzii + „Vezi toate”.
10. **Hartă** + „🚶 6 min până la destinația ta”.
11. **Politica de anulare**: o frază cu ora calculată („Gratuit până azi la 13:30, apoi 50%”) + link „Detalii”.
- **Bară sticky jos** (alb, umbră sus): stânga „**38,52 lei** total · azi 14:00–18:00 ▾” (tap = schimbi intervalul într-un sheet), dreapta CTA bleumarin „Rezervă” sau, la cerere, „Trimite cererea”. Dacă intervalul nu e disponibil, CTA-ul devine „Alege alt interval”.
- **Defalcarea prețului** (sheet deschis din „total”): `9 lei × 4 ore = 36 lei`, `Taxă de serviciu 7% = 2,52 lei`, `Total 38,52 lei`. Lângă taxă, un rând explicativ: „Acoperă plata securizată și suportul.”

---

## 4. Checkout și confirmare

### Ce fac ei
- **Baymard**: rata medie de abandon e 70,22%. ~40% abandonează din cauza costurilor suplimentare, 18% când sunt obligați să-și facă cont, 9% când lipsește metoda de plată preferată, 12% când nu văd totalul de la început. [Baymard – reduce abandonment](https://baymard.com/blog/reduce-cart-abandonment), [Checkout UX guide](https://baymard.com/blog/checkout-flow-ux-optimization)
- **SpotHero**: „Look, Book, Park”. Plătești în avans și primești un **Parking Pass** în app și pe email. Garanția: „ai loc la prețul plătit sau banii înapoi”, plus anulare gratuită până în minutul în care începe rezervarea. [Parking Guarantee](https://spothero.com/about/parking-guarantee)
- **JustPark**: după plată primești „full directions and access instructions right away”. Rezervarea se poate modifica. Extinderea se face din *My Bookings → Extend Booking*. [Extend](https://support-us.justpark.com/hc/en-us/articles/30499325974289-How-do-I-extend-my-parking-session)
- **sirch.**: confirmarea e un card „Rezervat prin Sirch 08:00–18:00”. Suportul e pe WhatsApp.
- **Booking.com** (observat în produs): 3 pași etichetați *Your selection → Your details → Final step*, „Free cancellation” scris cu verde și rezumatul rezervării fixat lângă formular.

### Ce copiem noi (`payments.tsx`, `components/pay.tsx`, `booking/[id].tsx`)
**Un singur ecran de checkout** („Confirmă și plătește”), fără wizard:
1. Rezumat compact: thumbnail, titlu, „Azi 14:00–18:00 (4 h)” cu link „Modifică”.
2. Vehicul: „CJ 12 ABC ▾”. **Verificăm aici înălțimea și tipul față de limita locului**, cu avertisment inline, nu cu eroare la plată.
3. Plată: butoane native **Apple Pay / Google Pay** sus, apoi „Card salvat ···· 4242” și „+ Card nou”.
4. Defalcarea prețului (ca mai sus) și totalul bold.
5. Trust strip, 3 rânduri cu iconițe: 🔒 „Plată securizată prin Stripe” · ↺ „Anulare gratuită până la 13:30” · 🛟 „Dacă locul e ocupat, îți găsim altul sau îți dăm banii înapoi”.
6. CTA sticky: „Plătește 38,52 lei”. Contul se creează pe ultimul pas cu Apple/Google sign-in sau doar cu email.

**Confirmarea, adică „Permisul de parcare”** (`booking/[id].tsx`):
- Header verde-tint: „✓ Rezervat! Locul tău te așteaptă azi la 14:00.” Countdown până la start.
- Card mare: adresa exactă (**copiabilă la tap lung**) + butoane `Navighează` (sheet: Google Maps / Waze / Apple Maps).
- **Acces**: cod poartă în font mare, monospace („4 7 1 9”), afișat cu 30 min înainte de start (până atunci: „Codul apare la 13:30”). Pașii gazdei numerotați, cu foto a intrării.
- Acțiuni pe rând: `Prelungește` · `Scrie gazdei` · `Anulează` · `Ajutor`.
- Status live de la senzor: „Te-am văzut ajungând la 14:03 ✓”.
- Notificări: confirmare, cu 30 min înainte (cod + navigare), cu 15 min înainte de final („Prelungești cu 1 h pentru 9 lei?”), la plecare (chitanță + recenzie).

---

## 5. Onboarding gazdă („Adaugă locul tău”)

### Ce fac ei
- **Airbnb** împarte wizard-ul în 3 faze cu nume prietenoase: *Tell us about your place* (tip, locație, capacitate) → *Make it stand out* (poze, titlu, descriere) → *Finish up and publish* (preț de weekday/weekend, promoție pentru primii oaspeți). [Airbnb Resource Center](https://www.airbnb.com/resources/hosting-homes/a/how-to-get-started-on-airbnb-3)
- **JustPark** spune că listarea durează „less than ten minutes”, în 6 pași: cont gratuit → detalii (cod poștal, tip loc, instrucțiuni de acces) → disponibilitate → **preț sugerat** din cererea locală → foto → live. Bonusuri: „Scheduled Pricing” pentru meciuri și concerte și **snooze** (listarea se pune pe pauză, recenziile rămân). [JustPark guide 2026](https://www.justpark.com/resource-centre/how-to-rent-out-your-parking-space-in-2026-a-complete-beginner-s-guide)
- **Neighbor**: tile-uri foto pe tip de spațiu (*Unpaved lot, Garage, Driveway, Shed, Parking lot, Carport, Commercial*), fiecare deschide wizard-ul. Patru verbe: *List your space · Set your rules · Approve requests · Earn*. Promisiunea „You bring the space. Neighbor brings the tools.” vine cu 4 piloni (chiriași, plăți, protecție, suport). Studiu de caz cu o gazdă reală și câștigul ei. Număr de telefon al „activation team”. [neighbor.com/host](https://www.neighbor.com/host)
- **YPS**: 3 bife sub hero (*100% free to list · Verified drivers and vehicles · Set your own prices*), calculator de câștig, plata lunară în prima zi lucrătoare. Datele gazdei sunt dezvăluite doar după plată. [YPS list-your-space](https://www.yourparkingspace.co.uk/list-your-space)
- **Stashbee**: „Free & easy to list · guaranteed, hassle-free payments · booking protection & standard contracts”. [stashbee.com](https://stashbee.com/)
- **sirch.**: primul pas e „În ce oraș este locul tău de parcare?”. Tot ce poți face acum e să-ți pregătești locul pentru lansare. [sirch.ro/listeaza](https://sirch.ro/listeaza?lang=ro)

### Ce copiem noi (`(tabs)/host.tsx` = landing gazdă, `host/spot.tsx` = wizard)
**Landing gazdă:** hero „Locul tău liber poate câștiga ~250 lei/lună” cu un calculator mic (cartier + ore libere/zi → interval de câștig), 3 bife („Gratuit să listezi · Tu decizi când · Șoferi verificați”), tile-uri pe tip de spațiu, banda „Protecție ParkSync” și CTA „Începe, durează ~8 minute”.

**Wizard-ul**: 3 faze, ~10 ecrane, **un singur lucru pe ecran**, cu bara de progres sus (3 segmente, galbenul umple segmentul curent). Footer sticky: „Înapoi” (link) | „Continuă” (CTA). Salvare automată și „Salvează și ieși” sus-dreapta.

| Faza | Ecran | Conținut |
|---|---|---|
| **1. Locul tău** | Tip | 6 carduri ilustrate, 2 pe rând: `Curte / alee`, `Garaj`, `Loc în parcarea blocului (privat)`, `Teren liber`, `Parcare de firmă (mai multe locuri)`, `Altul`. Alegerea „firmă” trimite pe fluxul B2B (§7). |
| | Locație | Adresă cu autocomplete, apoi **„Mută pinul exact pe loc”** (hartă satelit, pin galben mare). |
| | Detalii | Stepper „Câte locuri?”, toggle-uri `Acoperit`, `Poartă/barieră`, câmp `Înălțime max` și `Potrivit pentru` (`Mașină mică`, `SUV`, `Dubă`). |
| | Acces | Text ghidat: „Cum ajunge șoferul de la stradă la loc?” + câmp opțional „Cod poartă” cu nota „🔒 Îl vede doar șoferul cu rezervare, cu 30 min înainte”. |
| **2. Fă-l atrăgător** | Poze | Ghid vizual cu 3 sloturi etichetate: „Intrarea de la stradă”, „Locul”, „Repere (poartă, număr)”. Minim 2 poze. |
| | Titlu | Sugestie generată: „Curte privată lângă UMF”, editabilă, max 40 de caractere. |
| | Facilități | Chip-uri: `24/7`, `Iluminat`, `Camere video`, `Priză/EV`, `Senzor ParkSync` (cu upsell). |
| **3. Program și preț** | Program | Șabloane rapide: `L–V 8–18 (sunt la birou)`, `Nopți`, `Weekend`, `Mereu`. Apoi calendarul săptămânal cu blocuri trase cu degetul. |
| | Preț | **Preț recomandat** („9 lei/oră, recomandat pentru Gheorgheni”) pe un slider cu intervalul permis. Live: „Șoferul vede 9,63 lei · Tu primești 8,10 lei”. Toggle `Abonament lunar −40%`. |
| | Reguli și rezervare | `Rezervare instant` (recomandat) vs `Aprob fiecare cerere`. Reguli cu bife. |
| | Plată | IBAN + nume titular, cu explicația: „Plătim lunar în ziua X. Poți adăuga și mai târziu.” Pasul se poate amâna, ca la YPS. |
| | Revizuire | Preview-ul cardului din rezultate + checklist + „Publică”. |

**Ecranul de după publicare** (sărbătoare discretă): „Locul tău e live! 🎉” (aici permitem emoji), apoi „Ce urmează: 1) Distribuie linkul vecinilor 2) Activează senzorul 3) Ține calendarul la zi”.

---

## 6. Dashboard gazdă

### Ce fac ei
- **ParkBee Owner Portal** pune sus 4 KPI: *aplicații integrate active*, *847 sesiuni luna aceasta*, *„ParkBee Guard: 7 misusers blocked”*, *venit luna trecută* cu trend %. [business.parkbee.com](https://business.parkbee.com/en)
- **JustPark**: calendar cu zile blocate fără penalizare, snooze, preț programat pentru evenimente. Gazdele de lângă stadioane câștigă în medie cu 57% mai mult. [JustPark guide](https://www.justpark.com/resource-centre/how-to-rent-out-your-parking-space-in-2026-a-complete-beginner-s-guide)
- **Neighbor**: cereri de aprobat, plăți lunare. **sirch.** arată în mockup ecrane separate pentru venituri, hartă și profil.

### Ce copiem noi (tab „Gazdă”)
- **Sus:** card „Câștigat în decembrie: **412 lei**”, cu mini bar-chart pe săptămâni și „Următoarea plată: 1 ian”.
- **Acțiuni urgente** (badge galben): „2 cereri noi” (Acceptă / Refuză din listă, cu timer „expiră în 3 h”) și „Senzorul de la Locul 2 nu a raportat de 6 h”.
- **Azi:** timeline cu rezervările zilei, din datele senzorului („Andrei a ajuns 14:03 · pleacă 18:00”).
- **Calendar:** vizualizare lunară, cu zile colorate după ocupare. Tap lung pe o zi = „Blochează”. Buton global „Pune pe pauză”.
- **Performanța locului:** vizualizări → rezervări (conversie), rating, „Prețul tău vs. zonă: −8%” și sugestia „Crește la 10 lei vineri seara (Cluj Arena)”.

---

## 7. Conturi de firmă (B2B)

### Ce fac ei
- **ParkBee**: zero investiție inițială, acces automat (ANPR), **managementul accesului pentru chiriași** (diferite tipuri de utilizatori cu reguli și priorități proprii), raportare transparentă, revenue share din prima zi, „Book a Call” în loc de self-serve. [business.parkbee.com](https://business.parkbee.com/en)
- **JustPark Business**: „data-driven platform to manage spaces”, raportare centralizată, prețuri dinamice, formular de demo cu segmentare pe industrie. [justpark.com/business](https://www.justpark.com/business)
- **YPS Business**: un **singur invoice**, vizibilitate peste toate rezervările, formular cu răspuns în 48 h. [YPS solutions](https://www.yourparkingspace.co.uk/business/solutions), [LinkedIn YPS](https://uk.linkedin.com/company/yourparkingspace-ltd)
- **SpotHero** pe partea de cerere: profil de business separat, chitanțele trimise automat în Concur/Expensify. [App Store](https://apps.apple.com/us/app/spothero-1-rated-parking-app/id499097243)
- **sirch.**: „De la un singur loc … la o parcare întreagă”, cu intrare separată „Pentru afaceri”. [sirch.ro/business](https://sirch.ro/business?lang=ro)

### Ce copiem noi
- **Firma ca ofertant** (`lot/[id].tsx` + flux B2B): 1) date firmă (CUI → autocompletăm denumirea din registru), 2) **o singură listare cu N locuri identice** și **program comun** („Liber L–V 18:00–08:00 și tot weekendul”), 3) locuri rezervate angajaților (excluse din ofertă), 4) **factură lunară cu TVA** generată automat, 5) mai mulți administratori. În dashboard: ocupare pe ore (heatmap), venit și export CSV.
- **Firma ca șofer**: profil „Firmă” în app (comutator Personal / Firmă), facturi pe CUI și opțiunea de plată lunară pe factură.
- **Pentru vânzare**, pagina web are 3 argumente: venit din locuri goale noaptea și în weekend, zero muncă (senzorul înregistrează intrările și ieșirile), control total. CTA „Programează o discuție” plus un calculator.

---

## 8. Limbaj vizual „family-friendly + de încredere”

### Ce fac ei
- **Airbnb DLS**: un singur font (Cereal, geometric-umanist), **o singură culoare de accent rezervată acțiunii principale**, colțuri moi peste tot (~8px butoane, 12–20px carduri, bară de căutare pilulă), adâncime din fotografie și spațiu alb, nu din umbre grele. [superdesign.dev](https://superdesign.dev/blog/airbnb-design-system), [Airbnb Design – Cereal](https://medium.com/airbnb-design/working-type-81294544608b)
- **Neighbor**: „Parking & storage made friendly”, cu fotografii reale ale curților și garajelor gazdelor. **Stashbee** are un ton jucăuș („Woohoo!”, „Easy peasy”). **Parclick**: campanii cu umor, 4 beneficii scurte (*More convenient / Faster / Cheaper / And safer*). **sirch.**: fundal bej cald `#f2f0e9`, fraze scurte, la persoana a II-a.

### Ce copiem noi
- **Culori:** bleumarin = acțiune și încredere (CTA, header-e). Galben = **doar** timp, preț selectat, pin activ și progres (nu text pe alb, contrastul e slab; galbenul e fundal sub text `#231700`). Verde doar pentru „gratuit/confirmat/liber”. Roșu doar pentru erori.
- **Forme:** butoane cu raza 12, carduri 16–20, chip-uri și bara de căutare pilulă, foi (sheets) 24 sus. Umbre doar nivelul 1 pe carduri plutitoare.
- **Tipografie:** Barlow Semi Condensed Bold pentru titluri și prețuri (cifrele condensate încap bine în pin-uri). Pentru corp, un sans umanist lizibil (Inter sau Nunito Sans; Nunito e mai „familial”). Cifrele din prețuri tabulare.
- **Ilustrații:** stil flat, linii groase rotunjite, bleumarin + galben + o nuanță piersică pentru piele. Personaje diverse (părinte cu scaun de copil în mașină, bunic, student). Folosite pe stări goale, în onboarding și pe tipurile de spațiu din wizard. Componenta `components/illustrations.tsx` există deja și o extindem.
- **Fotografie:** reală, luată ziua, cu lumină naturală, de la nivelul ochilor. Fără stock cu parcări subterane întunecate. Prima poză arată mereu intrarea.
- **Ton:** persoana a II-a, „tu”, cald, fără jargon. Fraze sub 12 cuvinte. Cifre concrete în loc de adjective.

| Context | EN (reper) | RO (propus) |
|---|---|---|
| Căutare | Where are you headed? | Unde mergi? |
| CTA căutare | Find parking | Caută locuri |
| Gol | No spots for these times. Try 3–5 pm? | Niciun loc liber acum. Încerci 15–17? |
| Card | Free cancellation until 1:30 pm | Anulare gratuită până la 13:30 |
| Încredere | Payment held securely until you park | Plata e în siguranță până parchezi |
| Confirmare | You're all set! Your spot is waiting. | Gata! Locul tău te așteaptă. |
| Acces | Your gate code appears 30 min before | Codul porții apare cu 30 min înainte |
| Prelungire | Need more time? Extend by 1 h for 9 lei | Mai ai nevoie de timp? +1 h cu 9 lei |
| Gazdă hero | Your empty spot could earn ~250 lei/month | Locul tău liber poate aduce ~250 lei/lună |
| Gazdă control | Your space, your rules. Block any day, no questions. | Locul tău, regulile tale. Blochezi orice zi, fără explicații. |
| Wizard | Let's start with the basics | Hai să începem cu ce e simplu |
| Publicat | You're live! | Locul tău e online! |
| Eroare plată | That didn't go through. Nothing was charged. | Plata n-a mers. Nu ți-am luat niciun ban. |
| Recenzie | How was parking at Maria's? | Cum a fost la Maria? |

---

## 9. Încredere și siguranță

### Ce fac ei
- **Neighbor**: „Every Neighbor host is ID-verified”, rezervările sunt acoperite de până la 1M $ răspundere civilă, iar pagina de garanție listează **onest** ce e acoperit și ce nu. Gazda controlează cine, ce și când. Există o echipă Trust & Safety. [neighbor.com](https://www.neighbor.com/), [Host Guarantee](https://www.neighbor.com/host-guarantee)
- **SpotHero**: garanție de loc sau banii înapoi, suport 7/7 („Customer Heroes”), anulare gratuită până la start. [Parking Guarantee](https://spothero.com/about/parking-guarantee)
- **YPS**: „Verified drivers and vehicles”, date private dezvăluite doar după plată. **Parclick**: „park only in verified car parks”, rating din magazine afișat pe homepage (4,6 App Store / 4,6 Google Play). **Stashbee**: recenziile numesc gazda pe nume („Stuart is a great host”), ceea ce umanizează.

### Ce copiem noi
- **Verificări vizibile:** șofer cu telefon verificat + număr de înmatriculare. Gazdă cu ID verificat (KYC prin Stripe Connect) + adresă confirmată (pin + poză intrare). Badge `Identitate verificată` pe cardul gazdei.
- **Garanția ParkSync** (o pagină și un rând pe checkout): „Dacă locul e ocupat când ajungi, îți găsim altul în apropiere sau îți dăm banii înapoi.” **Senzorul o face verificabilă**: știm dacă locul era ocupat. Pentru gazde: „Protecție ParkSync” cu listă onestă „Ce acoperim / Ce nu acoperim”, după modelul Neighbor. Nu promitem asigurare până nu există contract cu un asigurător.
- **Recenzii bilaterale**, publicate simultan (după ce scriu ambii sau după 7 zile). Sub-scoruri. Doar din rezervări reale.
- **Mesagerie în app** cu numerele de telefon mascate. Butonul „Ajutor” e pe fiecare rezervare. Suport pe WhatsApp în faza de lansare (sirch. face la fel, așa că e minimul local).
- **Rambursări:** automate în cazurile clare (anulare în fereastra gratuită, loc ocupat confirmat de senzor). Statusul se vede în rezervare: „Rambursare 38,52 lei, ajunge în 3–5 zile”.

---

## 10. Top 15 pattern-uri (impact / efort)

Scor: impact 1–5, efort 1–5 (5 = mult), prioritate ≈ impact ÷ efort.

| # | Pattern | Ecran | Impact | Efort | De ce |
|---|---|---|---|---|---|
| 1 | Preț **total** pe intervalul ales în card și pin (taxa inclusă) | results, cards | 5 | 1 | Standard Airbnb 2025. Baymard: ~40% abandonează din cauza costurilor ascunse |
| 2 | Bară de căutare *Unde · De la · Până la*, cu valori implicite inteligente | index, search | 5 | 2 | Anatomia comună JustPark/Parclick, zero gândire pentru utilizator |
| 3 | Bară sticky jos cu total + CTA pe pagina locului | spot/[id] | 5 | 1 | Ține decizia la un tap distanță |
| 4 | „Permis de parcare” după rezervare: adresă copiabilă, Navighează, cod, Prelungește | booking/[id] | 5 | 2 | Rezolvă exact plângerile din recenziile SpotHero |
| 5 | Apple Pay / Google Pay primele, cont creat la final | payments, pay | 5 | 2 | Baymard: 18% abandonează la cont obligatoriu, 9% fără metoda preferată |
| 6 | Linia „Anulare gratuită până la HH:MM” (calculată) în card și checkout | cards, payments | 4 | 1 | Reduce riscul perceput, pattern Booking/SpotHero |
| 7 | Wizard gazdă în 3 faze, un câmp pe ecran, progres + salvare automată | host/spot | 5 | 3 | Airbnb/JustPark: „sub 10 minute” |
| 8 | Preț recomandat + „Șoferul vede X · Tu primești Y” | host/spot | 4 | 2 | JustPark/YPS. Elimină frica de a greși prețul |
| 9 | Hartă cu pin-uri-preț + listă în bottom sheet + toggle | results, MapCanvas | 4 | 3 | SpotHero/Airbnb. Parcarea e o decizie geografică |
| 10 | Badge-uri de încredere: `Senzor live`, `Rezervare instant`, `Identitate verificată` | cards, spot | 4 | 2 | Diferențiatorul nostru față de sirch., vizibil în listă |
| 11 | Vehicul salvat în profil + verificarea înălțimii înainte de plată | profile, payments | 4 | 2 | Evită eroarea „prea mare” apărută abia la plată (SpotHero) |
| 12 | Garanția ParkSync + pagina „Ce acoperim / ce nu” | checkout, web | 4 | 2 | Neighbor/SpotHero. Onestitatea crește încrederea |
| 13 | Landing gazdă cu calculator de câștig + tile-uri pe tip de spațiu | (tabs)/host | 4 | 2 | YPS/Neighbor. Prima impresie pentru partea greu de adus a pieței |
| 14 | Dashboard gazdă: câștig lunar, cereri, calendar cu „Blochează” / „Pauză” | (tabs)/host | 3 | 3 | Liniștește gazdele că păstrează controlul (JustPark snooze) |
| 15 | Flux B2B: o listare cu N locuri, program comun, factură lunară pe CUI | lot/[id], web | 3 | 4 | ParkBee/YPS Business. Valoare mare, dar după ce merge P2P |

**Ordinea de implementare recomandată:** 1, 3, 6 (o zi), apoi 2, 4, 5, 11 (o săptămână), apoi 7, 8, 13 (gazde), 9, 10, 12, iar 14–15 la final.

---

### Surse principale
JustPark: [ghid gazde 2026](https://www.justpark.com/resource-centre/how-to-rent-out-your-parking-space-in-2026-a-complete-beginner-s-guide), [how-it-works](https://www.justpark.com/how-it-works), [extend](https://support-us.justpark.com/hc/en-us/articles/30499325974289-How-do-I-extend-my-parking-session), [business](https://www.justpark.com/business) · YPS: [home](https://www.yourparkingspace.co.uk/), [list-your-space](https://www.yourparkingspace.co.uk/list-your-space), [business](https://www.yourparkingspace.co.uk/business/solutions) · [Parclick](https://parclick.com/) · SpotHero: [App Store](https://apps.apple.com/us/app/spothero-1-rated-parking-app/id499097243), [FAQ](https://spothero.com/faq), [Guarantee](https://spothero.com/about/parking-guarantee) · [ParkBee business](https://business.parkbee.com/en) · Neighbor: [host](https://www.neighbor.com/host), [guarantee](https://www.neighbor.com/host-guarantee) · [Stashbee](https://stashbee.com/) · sirch.: [home](https://sirch.ro/?lang=ro), [listează](https://sirch.ro/listeaza?lang=ro), [business](https://sirch.ro/business?lang=ro) · [yeParking](https://yeparking.ro/blog/2) · Airbnb: [total price](https://news.airbnb.com/total-price-display-is-now-standard-globally), [guest favorites](https://www.airbnb.com/help/article/3495), [get started](https://www.airbnb.com/resources/hosting-homes/a/how-to-get-started-on-airbnb-3) · Baymard: [abandon](https://baymard.com/blog/reduce-cart-abandonment), [checkout guide](https://baymard.com/blog/checkout-flow-ux-optimization).
