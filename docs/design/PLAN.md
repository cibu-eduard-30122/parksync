# ParkSync: refacerea interfeței (plan pe iterații)

Ținta: o piață de locuri de parcare pentru oricine are un loc gol (curte, spatele curții, alee, garaj, teren
nefolosit, loc la bloc, parcarea unei firme), cu o interfață prietenoasă, pentru toată familia, pe Android, iOS și
web, dintr-un singur cod (Expo + React Native Web).

Surse: [research-ux.md](research-ux.md) (Booking, Airbnb, JustPark, YPS, Parclick, SpotHero, ParkBee, Neighbor,
sirch.), [research-tech.md](research-tech.md) (exemple GitHub, biblioteci, skill-uri, testare) și
[research-harta.md](research-harta.md) (aplicații cu harta în centru: Airbnb, Uber, SpotHero, Zillow, Citymapper).

## Reguli de lucru

- O iterație = 2–3 ecrane, terminate și verificate, nu tot deodată.
- După fiecare iterație: `npm run typecheck`, `npm run lint`, `npm run shots:build` (capturi la 390×844 și 1280×860,
  erori de consolă), apoi verificare pe telefon prin Expo Go.
- Rămânem pe StyleSheet + `theme.ts` + `ui.tsx` (fără NativeWind, Tamagui etc.). Dependențe noi doar când un ecran
  chiar le cere (expo-image pentru poze, Reanimated pentru foaia de peste hartă).
- Culori: alb, bleumarin pentru acțiuni, galben doar pentru timp și evidențieri (text închis pe galben, niciodată
  text galben pe alb).

## Iterația 1: acasă, cardul de anunț, pagina locului (gata, 11 dec 2026)

- Ilustrații proprii pentru 7 tipuri de loc, în locul pozelor (respinse: „prea cartoonish”, șterse în iterația 1b). Tipurile noi `alee` și `teren` există deocamdată doar în interfață, nu și în backend.
- Acasă (`(tabs)/index.tsx`): antet bleumarin, căutare cu chenar galben (Unde · De la · Până la), comutator
  Pe ore / Abonament lunar, „Ce fel de loc cauți?”, locuri din apropiere (întâi cele private), invitație pentru
  gazde și pentru firme, trei motive de încredere. Pe ecran lat: grilă de 4 carduri.
- Harta a devenit tab separat (`(tabs)/map.tsx`).
- `ListingCard`: imagine, insigne, notă, distanță pe jos, preț total cu taxe.
- Pagina locului: imagine mare, notă și zonă, fapte cheie, banda senzorului, gazda, hartă cu zona aproximativă,
  program, „De știut” (anulare gratuită cu ora calculată, întârziere, neprezentare), bară fixă jos cu totalul și
  intervalul.
- Harness: `scripts/shots.mjs` (Playwright 1.60, export static servit pe :8090) și galeria `/dev`.

## Iterația 1b: harta în centru (gata, 11–12 dec 2026)

Feedback: iterația 1 arăta „prea cartoonish”, iar harta trebuia să fie mai importantă; căutarea a plăcut.

- Harta web pe MapLibre GL + OpenFreeMap (gratuit, fără cheie), recolorată în paleta noastră (`mapStyle.ts`),
  cu clădiri 3D și perspectivă (45–48°), plus zbor de intro la deschidere. Pe telefon: Google Maps pe Android,
  Apple Maps pe iOS, cu stil discret, clădiri și fără puncte de interes.
- Acasă = harta pe tot ecranul: căutare pe sticlă sus, filtre (Curți, Garaje, La bloc, Firme, Abonament,
  Acoperit, EV, Publice), foaie de jos cu trei poziții (`Sheet.tsx`) și carusel de carduri sincronizat cu acele.
- Ace pe două niveluri: pastile cu preț pentru locurile private și ce e selectat, puncte colorate pentru
  parcările publice văzute de departe; rărire separată pe fiecare nivel.
- Cardurile și pagina locului folosesc un decupaj real de hartă (`MapThumb`) în perspectivă, cu gradient
  bleumarin și prețul peste el, până vor exista poze ale gazdelor.
- Pe ecran lat (site): navigarea în stânga, panou de 452 px cu căutarea în stil Booking și lista, harta în rest.
- Tab-ul separat „Hartă” a dispărut; primul tab se numește „Explorează”.

## Iterația 1c: culori cu viață, zi și noapte (gata, 12 dec 2026)

Feedback: „foarte bun upgrade”, dar culorile „triste, soulless”. Referință: reel cu Argos Atlas (harta „live” a
lumii): ce o face atrăgătoare sunt culorile care strălucesc pe fundal închis, câte o culoare pe fiecare strat și
senzația că harta e vie.

- Ziua: teren crem, parcuri verzi, apă albastră saturată, bulevarde galbene (culoarea ParkSync), clădiri 3D de la
  crem la lavandă după înălțime.
- Noaptea: hartă bleumarin, bulevarde chihlimbar ca luminile orașului, blocurile înalte mai luminoase; acele
  strălucesc în culoarea lor (locurile private albe cu margine galbenă, parcările publice verde/portocaliu/roșu).
- Implicit după oră (19:00–07:00 noapte), buton lună/soare pe hartă, `?mood=noapte` / `?mood=zi` în adresa web.
  Aceleași stări pe Android/iOS (stil Google Maps de zi/noapte, `userInterfaceStyle` pe iOS).
- Punct verde care „respiră” lângă numărul de locuri libere (date live de la senzori).

## Iterația 1d: lecții din Argos Atlas (gata, 12 dec 2026)

Am studiat harta live argosatlas.com/map. Ce am preluat, adaptat pentru o aplicație de familie:

- O culoare pe fiecare tip de loc (`KIND_COLOR` în `theme.ts`): curte turcoaz, garaj violet, la bloc albastru,
  subteran cyan, firmă roz. Apare ca punct în pastila de preț, pe iconița filtrului și ca strălucire noaptea.
  Verde/portocaliu/roșu rămân doar pentru cât de liberă e o parcare publică.
- Filtrele arată câte locuri are fiecare acum (ca numărătorile de lângă straturile Argos).
- Bord „LIVE” pe hartă: ora cu secunde și locurile libere din Cluj.
- Acul selectat are două inele care se lărgesc la bază.
- Noaptea, căutarea și filtrele devin sticlă închisă cu margine aurie fină și strălucire interioară.
- Ecran de pornire o dată pe sesiune: marca, „Parcarea din Cluj, live.”, bară de progres și pașii încărcării.

Nepreluate (nu se potrivesc unei aplicații de familie): fontul monospace, imaginea din satelit, efectul de
scanare, tonul „de supraveghere”.

## Iterația 1e: audit după skill-urile de design (gata, 12 dec 2026)

Surse citite (doar text, nimic instalat): anthropics/skills frontend-design, pbakaus/impeccable,
Nutlope/hallmark, heydamir/unslop, Leonxlnx/taste-skill, emilkowalski/skills, nextlevelbuilder/ui-ux-pro-max-skill,
meta/astryx. Bibliotecile doar pentru web (shadcn, Magic UI, GSAP, Motion, Hairline) nu se aplică aplicației.

Rezolvate:
- Separatorii „·” scoși peste tot (regula ta din 13 nov, și semn de design generat); eticheta cu majuscule de pe
  promoția pentru gazde scoasă.
- „lei” nu se mai rupe de număr (spațiu care nu se desparte); filtrele au 40 pt și zonă de atingere extinsă.
- Stare goală pentru filtre fără rezultate: de ce e gol și „Arată toate locurile”.
- Mișcare: apăsare de 120 ms fără arc; foaia cu arcul Emil (300 ms, 0,8), se oprește când o apuci, elastic peste
  margini, fără depășire la capete; acele intră de la 0,85 fără arc, eșalonare de cel mult 240 ms; pulsul „live”
  la 2,4 s; totul respectă „Reduce motion” (fără zbor de deschidere, fără puls, fără ecran de pornire).
- Ecranul de pornire acoperă și bara de jos și dispare când sosesc datele (0,9–1,8 s), nu după un timp fix.
- Acele nu se mai suprapun în timpul zborului de deschidere.

Verificat și în regulă: un singur set de iconițe (Ionicons); galbenul apare doar pe bleumarin (niciodată text
galben pe alb, care ar avea contrast 1,7:1).

Rămase:
- Foaia și caruselul folosesc PanResponder (pe firul JS). Ambele skill-uri de animație cer Reanimated +
  gesture-handler pentru tot ce atinge degetul; sunt incluse în Expo Go, dar e o rescriere separată.
- Strălucirea acelor noaptea e pe lista „semnelor de AI” din Hallmark/Unslop; am păstrat-o pentru că ai cerut-o
  explicit (stilul Argos). De reevaluat după ce o vezi pe telefon.
- Fundalul crem al hărții de zi e apropiat de crem-ul „implicit” al designurilor generate (#F4F1EA).

## Iterația 1f: culori vii și mișcare fluidă (gata, 12 dec 2026)

Cerința: „nu neapărat stilul Argos, ci ceva atractiv vizual, fluid, interactiv, cu culori vii, vibrante”.

- Paletă: albastru electric #2B47F5 pentru acțiuni (în loc de bleumarin), galben floarea-soarelui #FFC21A,
  verde/portocaliu/roșu mai saturate; textul rămâne bleumarin închis.
- Harta de zi: verde proaspăt (#F2F6EF), parcuri #B5E3A1, apă albastru-cer #6EC3FF, bulevarde galbene, clădiri
  3D lila-albastre care se închid la culoare cu înălțimea. Crem-ul a dispărut.
- Fiecare tip de loc are culoarea lui peste tot: acele de preț (varianta adâncă, text alb peste 5:1), coperta
  cardului (gradient în culoarea tipului), filtrul activ (se umple cu culoarea lui).
- Foaia de jos: Reanimated + Gesture Handler (pe firul interfeței, merg în Expo Go). Caruselul: cardul din centru
  e în față, cele de lângă se micșorează și se estompează în timp real, după deget.
- Noaptea rămâne opțională (butonul lună/soare), nu e direcția principală.

Neverificat: fluiditatea reală pe telefon (Expo Go). Pe web gesturile merg, dar senzația contează pe telefon.

## Iterația 1g: iconițe colorate și grupuri pe hartă (gata, 12 dec 2026)

Surse: UI UX Pro Max (reguli pentru iconițe: un singur set, un singur stil pe nivel, mărimi fixe; fără emoji în
loc de iconițe), skill-urile oficiale Expo (expo-design-system), WWDC26 „Principles of great design”, câștigătorul
ADA 2026 la vizual (Tide Guide: culorile urmează cerul), clipul „How I make UI color palettes” (gri nuanțat cu
culoarea mărcii, fiecare culoare cu nuanțe).

- `IconTile` + `ICON` (16/20/24) în ui.tsx: iconiță plină pe un pătrat rotunjit în culoarea ei, ca în Setările iPhone.
- Pagina locului: faptele cheie (tip, acoperit, EV, plafon) și „bine de știut” cu plăci colorate; stelele recenziilor
  sunt iconițe, nu caractere ★; iconițele tipurilor de loc sunt pline, aceleași ca în filtre.
- Profilul fără cont: trei avantaje cu plăci colorate (locuri garantate, plătești cât stai, câștigi din locul tău).
- Harta: parcările publice văzute de departe se grupează după distanță în bule cu numărul lor (inel verde/portocaliu/
  roșu după cât de libere sunt); atingerea apropie harta. Web (MapLibre) și telefon (react-native-maps).
- Ecranul de pornire nu mai apare cu „Reduce motion”; capturile așteaptă să dispară.

Idee pentru mai departe: culorile hărții și ale antetului să urmeze cerul de-a lungul zilei (dimineață, prânz,
apus, noapte), ca la Tide Guide, în loc de doar zi/noapte.

## Audit cu skill-urile instalate (12 dec 2026)

UI UX Pro Max (căutare „parking finder map marketplace mobile”): confirmă direcția (albastru de încredere, verde
liber, roșu ocupat, stil minimal). Fontul propus (Poppins / Open Sans) e generic; păstrăm Barlow (indicator rutier).

Reparate:
- Contrast: verdele, portocaliul și roșul vii picau ca text (2,3–3,8:1). Au acum variante pentru text
  (`okText`, `warnText`, `badText`, peste 4,7:1 și pe fundalurile nuanțate); culorile vii rămân pentru puncte și
  iconițe. `faint` închis la #636B80; textul de pe banda albastră la #E3E9FF (5,2:1); textul din LIVE la 12 pt.
- Jetoane (expo-design-system): culorile de noapte strânse în `night`, plus `amber`, `handle`, `cardLine`,
  `mapDay`, `onInkSub`; nicio culoare scrisă direct în ecrane (excepție: stilul hărții native, care e el însuși temă).
- Mișcare (expo-animation): apăsarea butoanelor pe Reanimated (era Animated de bază), bara ecranului de pornire
  prin `scaleX` (era `width`), intrarea `Rise` la 300 ms.
- Evitat: decupajul de hartă de pe telefon ar fi importat MapLibre (doar web) și ar fi stricat aplicația nativă.

Verificat și în regulă: toate butoanele doar cu iconiță au nume pentru cititorul de ecran; filele nu glisează;
fără `setState` în gesturi; fără `runOnJS`; ținte de atingere cu `hitSlop`.

Rămas (de decis): fluiditatea reală se judecă într-un build de release, nu în Expo Go (regula expo-animation).

## Semn și ecran de pornire (12 dec 2026)

Edy a respins logo-ul „P”, ecranul de pornire bleumarin și culorile lui. Trei direcții puse una lângă alta pe
/brand (A „Senzorul”, B „Electric”, C „Harta vie”); ales: **ecranul B cu semnul din A**.
- Semnul (`components/brand.tsx`, `MarkBay`): locul de parcare văzut de sus, cu intrarea deschisă, și punctul
  locului liber (verde pe țiglă albastră; galben pe ecranul albastru). Numele scris mic: `parksync`.
- Pornirea: tot ecranul albastru, semnul intră o dată (de la 0,94), încărcarea e o bordură vopsită galben-alb
  care se umple prin `scaleX`.
- Iconițele aplicației se generează din același semn: `node scripts/icons.mjs` (scrie în `assets/`).
- Risc rămas: la dimensiuni mici semnul se poate citi ca litera „U”; de încercat varianta cu liniile vecinilor.

## Ace care nu deschideau nimic și pozele locurilor (12 dec 2026)

- Atingerea unui ac care era deja în listă doar îl colora pe ecranul lat (lista din stânga nu se derula). Acum cardul lui
  apare peste hartă, cu buton de închidere; pe telefon, foaia vine la mijloc și caruselul ajunge la card.
- Poze la locuri: gazda alege din galerie sau face poze (cel mult 8; prima e coperta, atinsă devine copertă). Aplicația
  le micșorează la 1600 px și le salvează din nou ca JPEG; serverul primește doar JPEG și scoate metadatele (EXIF cu GPS,
  XMP, comentarii, imaginile anexate), ca poza să nu dea adresa exactă înainte de rezervare. Pozele stau în baza SQLite
  (`spot_photos`), cu chei aleatorii și cache permanent. Coperta apare pe card; pe pagina locului, galerie cu derulare și
  ecran complet. Fără poze rămâne desenul locului.

## Critica Impeccable și reparațiile (12 dec 2026)

`/impeccable critique` pe ecranul principal și pornire: **24/40** (Acceptabil), 15 constatări (1 P1, 8 P2, 6 P3);
raportul e în `mobile/.impeccable/critique/`. Edy a ales: toate P1 și P2, bannerul de gazde la final de listă și în
Profil, noaptea automată.
- F1: pe hartă nuanța spune doar tipul locului (legenda = iconițele filtrelor, în aceeași nuanță adâncă). Parcările
  publice: semnul „P” albastru + locurile libere; plină = gri. Bulele arată totalul locurilor libere, nu câte parcări.
- F2, F3, F10: scoase de pe hartă caseta LIVE (cu ceasul cu secunde), luna și butonul de cont. Noaptea e automată
  (19:00–07:00); alegerea manuală e în Profil (Automat / Zi / Noapte).
- F4, F5: bannerul de gazde nu mai stă sub card; la finalul listei e alb, cu butonul galben. Albastrul rămâne pentru
  selecție, acțiunea principală și semnul „P”.
- F6: coperta cardului e locul văzut de sus (`components/SpotCover.tsx`): locul liber cu punctul senzorului, mașini
  în locurile vecine, acoperiș punctat, fulger EV. A înlocuit mini-harta 3D (o hartă nativă pe fiecare card).
- F9: fără conexiune: „Fără conexiune. Reîncerc singur.” plus butonul „Reîncearcă”.
- F12: pornirea nu mai are așteptare minimă (0,9 s); se termină cum sosesc datele.
- F13: semnul are locurile vecine, stinse, legate de linia din spate: nu se mai citește „U”.
P3, reparate tot pe 12 dec: F7 subtitlul nu mai repetă tipul dacă titlul îl spune; F11 lupa la începutul barei de
căutare (fără logo, fără a doua lupă); F14 semnul de pe pornire 152 px; F15 `expo-splash-screen` instalat și legat în
app.json (fundal albastru, `splash-icon.png`, 200 px; se vede doar într-un build instalabil, nu în Expo Go); pe web,
acele cu preț stau deasupra punctelor și bulelor, ca pe telefon.

## Iterația 2: căutare, rezultate, site-ul pe desktop

- Ecranul de căutare în același limbaj: Unde / De la / Până la ca selectoare de dată și oră, valori implicite bune.
- Rezultate: listă + hartă cu pin-uri cu preț total, comutator listă/hartă, sortare, filtre (acoperit, EV, tip loc).
- Web pe desktop: meniu sus în loc de bara de jos (`(tabs)/_layout.web.tsx`), listă stânga + hartă dreapta,
  card de rezervare fix în dreapta pe pagina locului (ca la Airbnb), subsol cu linkuri.

## Iterația 3: rezervare și „permisul de parcare”

- Plata pe un singur ecran, cu Apple Pay / Google Pay primele, contul creat la final.
- După rezervare: adresă de copiat, butoane Waze / Google Maps, cod de acces cu 30 min înainte, Prelungește,
  Scrie gazdei.
- Mașina salvată în profil și verificarea înălțimii înainte de plată.

## Iterația 4: gazde (persoane fizice)

- Pagina „Câștigă din locul tău”, cu calculator de câștig pe tip de loc și cartier.
- Asistent în 3 faze (Locul tău → Fă-l atrăgător → Program și preț), un singur lucru pe ecran, progres și
  salvare automată. Tipul de loc se alege din cardurile ilustrate.
- Preț recomandat, cu „Șoferul plătește X · Tu primești Y”. Șabloane de program („L–V 8–18”). Pauză fără
  pierderea notelor.
- Backend: tipurile `alee` și `teren`, poze încărcate de gazdă.

## Iterația 5: firme (B2B) și încredere

- Cont de firmă: o listare cu N locuri, program comun, factură lunară pe CUI, rapoarte.
- Garanția ParkSync și pagina „Ce acoperim / ce nu acoperim” (fără promisiuni de asigurare până nu există un
  contract cu un asigurător).
- Insigne vizibile în listă: Senzor live, Rezervare instant, Identitate verificată.

## Rămase de rezolvat

- Iconița aplicației și fundalul ei Android sunt încă din varianta întunecată respinsă (`#0B0D10`).
- Pozele reale ale locurilor (upload în backend + `expo-image`).
- Logica de business (comision, abonamente, prețuri) se revizuiește după ce interfața e stabilă.
- Noaptea harta nu are locuri private (backend-ul arată doar locurile libere încă cel puțin o oră). De gândit:
  locurile care se deschid mai târziu, arătate estompat cu ora („de la 07:00”).
- Înălțimile clădirilor din OpenStreetMap în Cluj sunt incomplete; unele cartiere apar plate în 3D.
- Pe telefon (Expo Go) harta, foaia și caruselul trebuie verificate de mână: capturile automate acoperă doar web-ul.
