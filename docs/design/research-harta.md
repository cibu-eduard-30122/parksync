# ParkSync: research vizual „harta pe primul loc”

*Data: 11 dec 2026. Context: feedback-ul pe primul redesign a fost „prea cartoonish” (ilustrațiile SVG plate) și „mai mult accent pe hartă”. Bara de căutare a plăcut. Paleta: alb, bleumarin #0C1E52, galben amber #FFB81C. Varianta dark + lime a fost respinsă. Stack: Expo SDK 58, RN 0.88, react-native-web, rulare prin Expo Go.*

*Ce există deja în cod (verificat în `mobile/src/components`): `MapCanvas.tsx` (react-native-maps, `customMapStyle` deschis la culoare, `showsBuildings`, `userInterfaceStyle="light"`, intro cu `animateCamera` de 2200 ms) și `MapCanvas.web.tsx` (maplibre-gl 6 + OpenFreeMap `positron`, strat propriu `ps-3d` cu clădiri extrudate, `flyTo`). Fundația e bună. Documentul descrie ce lipsește ca să arate premium.*

*Limitări ale research-ului: API-ul GitHub a fost limitat pe IP-ul ăsta (rate limit), iar creditele Firecrawl erau epuizate. Stelele de mai jos sunt citite de pe paginile GitHub. Datele de update lipsesc unde pagina nu le-a arătat. Videoclipurile nu le-am putut viziona: le-am identificat după titlu, descriere și repo-uri asociate și am marcat ce nu e confirmat.*

---

## 1. Aplicații map-first: ce tehnici vizuale folosesc

| Aplicație | Stil hartă | Pini | Căutare / sheet | Mișcare | Ce copiem |
|---|---|---|---|---|---|
| **Uber** | Bază Google restilizată în gri foarte stins, ca datele să nu „concureze” cu harta ([Uber Design: Crafting Data-Driven Maps](https://medium.com/uber-design/b0835b620554)); la navigație, traseul negru pentru contrast maxim ([Uber Navigation 2022](https://medium.com/uber-design/designing-the-latest-generation-of-uber-navigation-maps-built-for-ridesharing-de3ede031ce1)) | Pin de pickup negru, mașini ca sprite-uri mici rotite pe direcție | Câmp „Where to?” plutitor, sheet cu opțiuni | Mașinile alunecă interpolat între poziții, pulsul pe pickup | **Harta de bază aproape monocromă, UI-ul și pinii cu contrast puternic.** |
| **Bolt** | Același principiu: bază deschisă și stinsă, brandul verde doar pe acțiuni. Refresh de brand în 2024 cu Koto ([Creative Boom](https://www.creativeboom.com/inspiration/bolt-gets-a-striking-new-identity-by-koto/)) | Pini simpli, culoarea de brand doar pe selecție | Sheet cu peek mare | Discretă | Culoarea de brand folosită rar, doar unde e acțiune. |
| **Airbnb (map view)** | Bază Google stinsă, POI-urile reduse | **Pastile albe cu preț, text negru. Selectat: pastilă neagră, text alb, ușor mărită. Vizitat: gri.** Pe două niveluri: pastile de preț doar pentru top 30–50 de anunțuri, restul „mini-pini” fără preț ([Airbnb Tech: ranking for maps](https://airbnb.tech/?p=683), [rezumat](https://techscoop.substack.com/p/how-airbnb-made-map-search-smarter), [arXiv 2407.00091](https://arxiv.org/abs/2407.00091)) | Pastilă de căutare sus; sheet cu mâner „N locuințe”; buton plutitor „Hartă” când lista e deschisă | Tap pe pin: apare un card jos, iar camera nu sare | **Pastila de preț cu selectat inversat și pinii pe două niveluri.** E tiparul cel mai potrivit pentru o piață cu prețuri. |
| **Apple Maps** | `mutedStandard`, clădiri 3D la pitch, la zoom mare „detailed city experience” ([Apple Newsroom](https://apple.com/newsroom/2021/09/apple-maps-introduces-new-ways-to-explore-major-cities-in-3d)) | Glife rotunde colorate pe categorie | **Sheet cu 3 detente (peek / medium / large), translucid (Liquid Glass din iOS 26)** | Arcuri fizice, fără ease liniar | Sheet-ul cu trei poziții și sticla numai pe UI-ul plutitor. |
| **Citymapper** | Paletă contextuală: vie pe ecranul principal, **stinsă în timpul planificării, ca traseul să iasă în față** ([Econsultancy](https://econsultancy.com/six-features-to-appreciate-about-citymappers-ux/)) | Iconuri de transport cu culori de linie | Carduri dense de date | Minimală | **Când un loc e selectat, estompează restul hărții** (opacitate pe ceilalți pini). |
| **Waze** | Cartoon, playful | Avatare | – | Multă | Contraexemplu: exact ce a respins fondatorul. Merită luat doar modul de noapte automat. |
| **Turo** | Bază standard | Pastile de preț | **Carusel orizontal de carduri jos, sincronizat cu pinii** | La swipe, pinul activ se schimbă | Sincronizarea card ↔ pin. |
| **Zenly** (închis) | Hartă proprie 3D, lumină după ora reală, umbre, apă animată ([TechCrunch](https://techcrunch.com/2022/05/18/social-maps-app-zenly-rolls-out-its-own-maps/amp/)) | Avatare cu fizică | – | Cameră 3D „de joc”, fără loading screen | De luat: **camera cinematică și lumina**. De lăsat: emoji-urile, pe care până și recenzenții le-au numit „candy aisle” ([TechCrunch](https://techcrunch.com/2022/04/22/how-zenly-made-social-maps-cool-again-and-whats-next)). |
| **Find My** | Apple Maps standard | Avatare rotunde cu halou alb | Sheet cu listă | Puls pe locația proprie | Haloul alb și umbra sub pin dau senzația de profunzime. |
| **SpotHero / ParkWhiz / JustPark** | Bază standard | Pastile cu preț; la SpotHero „Spot Signal”, un motiv de baliză luat din logo ([SpotHero blog](https://blog.spothero.com/spothero-new-look)) | Listă + hartă, „Search this area” | Puține | Prețul pe pin e standard de piață. Un studiu UX arată că pinii fără context (preț, tip) îi derutează pe utilizatori ([UX case study](https://medium.com/usabilitygeek/improving-parking-experience-a-ux-design-case-study-ef1c58fbcfdc)). |
| **Tesla app** | Întunecat, minimal | Mașina randată 3D ca „erou” | Carduri cu sticlă | Lente | Doar ca referință pentru modul de noapte. |
| **Lime / Bird** | Bază deschisă plus **zone colorate semi-transparente** (no-parking, viteză redusă) | Vehicul cu nivel de baterie | Sheet cu vehicul selectat | Puls de „scan” | **Poligoane de zonă**: zonele tarifare din Cluj sau „zona campus UBB/UTCN” ca strat discret. |

Galerii utile pentru comparație vizuală: [Mobbin: map screens](https://mobbin.com/explore/mobile/screens/map), [Mobbin: map pins](https://mobbin.com/explore/mobile/ui-elements/map-pin) (cel mai comun tipar găsit de ei: pin cu punct în centru plus etichetă), [Dribbble: Smart Parking collection](https://dribbble.com/veeresh-sarangmath/collections/7452358-Smart-Parking-System), [SpotHero pe Dribbble](https://dribbble.com/SpotHero/shots).

**Concluzia secțiunii:** aplicațiile premium au trei lucruri în comun: (1) harta de bază e aproape fără culoare, (2) culoarea apare numai pe date și pe selecție, (3) mișcarea e fizică (arcuri, cameră cu pitch), nu decorativă. Niciuna nu folosește ilustrații.

---

## 2. Creatori și videoclipuri

| Sursă | Link | Tehnici de copiat |
|---|---|---|
| **Expo blog: „How to create Apple Maps style liquid glass sheets in Expo”** (Arunabh Verma, nov 2025) | [expo.dev/blog](https://expo.dev/blog/how-to-create-apple-maps-style-liquid-glass-sheets) | Detente `[0.1, 0.5, 1]`; fundalul conținutului transparent ca sticla să se vadă; sheet-ul nu se închide prin tragere (`gestureEnabled: false`). **Atenție:** toate cele trei variante (expo-swift-ui, formSheet, TrueSheet) folosesc cod nativ, deci în Expo Go folosim @gorhom/bottom-sheet. |
| **Galaxies.dev (Simon Grimm): Airbnb clone** | [repo, 337 ⭐](https://github.com/Galaxies-dev/airbnb-clone-react-native), [galaxies.dev](https://galaxies.dev) | Hartă cu clustering (`react-native-map-clustering`), listă în @gorhom/bottom-sheet peste hartă, modal pe fundal `BlurView`. Videoclipul e pe YouTube-ul Galaxies, dar link-ul exact nu apare în README. |
| **notJust.dev: „Build the Uber Clone in React Native”** și **„Build the Airbnb App – Advance UI”** | [Class Central: Uber](https://classcentral.com/classroom/youtube-build-the-uber-clone-in-react-native-tutorial-for-beginners-121350), [Class Central: Airbnb](https://classcentral.com/classroom/youtube-build-the-airbnb-app-in-react-native-advance-ui-121351/63c9e88047c3c) | Mașini randate pe hartă, rută desenată între puncte, listă de opțiuni într-un sheet. Sunt videoclipuri mai vechi: tiparele se mai aplică, API-urile nu. |
| **JavaScript Mastery: Uber clone (Expo)** | [fork cu link la tutorial](https://github.com/shivxmr/ryde) | Hartă pe tot ecranul cu un sheet gorhom; ecran de „ride” cu rută. |
| **Expo / Beto Moedano: „Expo Maps Deep Dive”** (neconfirmat, atribuit pe pagini secundare) | [anunț expo-maps](https://expo.dev/blog/introducing-expo-maps-a-modern-maps-api-for-expo-developers) | `expo-maps` (Apple Maps și Google prin SwiftUI/Compose). **Nu e pentru noi acum:** e alpha și cere development build. |
| **William Candillon: „Can it be done in React Native?”** | [canal](https://youtube.com/user/wcandill), [repo 4.2k ⭐](https://github.com/wcandillon/can-it-be-done-in-react-native) | N-am găsit un episod dedicat hărților. Merită pentru gesturi legate de animații (Reanimated + Gesture Handler) și Skia (umbre, blur, gradient-uri desenate). Skia 3 e anunțat recent ([RN Radio 355](https://infinite.red/react-native-radio/rnr-355-react-native-skia-for-high-performance-ui-with-william-candillon)). |
| **Catalin Miron** (AnimateReactNative.com) | [talk „React Native Animations Should Be Fun”](https://gitnation.com/contents/react-native-animations-should-be-fun), [stack carousel](https://github.com/catalinmiron/react-native-advanced-stack-flatlist-carousel) | Problema „index-1 / index / index+1” la caruseluri: interpolarea scale/opacity după scroll pentru cardul activ. Se aplică direct caruselului de carduri peste hartă. |
| **Jason Brown (egghead): „Create Animated Map Markers Linked to Scrolling Content”** | [egghead](https://egghead.io/lessons/react-create-animated-map-markers-linked-to-scrolling-content-in-react-native) | Exact tiparul Turo: `scrollX` interpolat spre scale/opacity pe marker și `animateToRegion` la schimbarea cardului. E vechi, dar ideea e corectă. |
| **Software Mansion: bottom sheet cu Reanimated** | [repo video](https://awesome.ecosyste.ms/projects/github.com%2Fsoftware-mansion-labs%2Freanimated-bottom-sheet-video) | Cum se leagă snap-urile de gest și de un `sharedValue` pe care îl poți folosi apoi la padding-ul hărții. |
| **DesignCode: Map app (Figma, glassmorphism)** | [partea 1](https://designcode.io/quick-apps-figma-map1), [partea 4](https://designcode.io/quick-apps-figma-map4) | Butoane plutitoare cu blur peste hartă și sheet modal. E varianta dark-neon: luăm structura, nu culorile. |

Despre DesignCourse, Flux Academy, Juxtopposed, Mizko și Sajid: n-am găsit în căutări videoclipuri despre hărți. Ce oferă ei e general (ierarhie, tipografie, „cum să nu arate a template”), deci nu le dau link-uri inventate.

---

## 3. Repo-uri

| Repo | ⭐ | Notă |
|---|---|---|
| [react-native-maps/react-native-maps](https://github.com/react-native-maps/react-native-maps) | 16.0k | Ce folosim deja. Inclus în Expo Go. |
| [gorhom/react-native-bottom-sheet](https://github.com/gorhom/react-native-bottom-sheet) | 9.1k | v5 (Reanimated 3+, GH 2), compatibil Expo și web. Este JS pur peste module care sunt în Expo Go. |
| [venits/react-native-map-clustering](https://github.com/venits/react-native-map-clustering) | 751 | Animația de cluster merge doar pe iOS. Cu sub ~150 de locuri în Cluj, clustering-ul nu e încă necesar. |
| [maplibre/maplibre-react-native](https://github.com/maplibre/maplibre-react-native) | 679 | Ar da aceeași hartă vectorială pe mobil și pe web, dar **cere development build** (nu e în Expo Go). E pentru mai târziu. |
| [Galaxies-dev/airbnb-clone-react-native](https://github.com/Galaxies-dev/airbnb-clone-react-native) | 337 (ultimul push iun 2024, după `research-tech.md`) | Cel mai curat exemplu de „hartă + sheet + pastilă de căutare”. |
| [catalinmiron/react-native-advanced-stack-flatlist-carousel](https://github.com/catalinmiron/react-native-advanced-stack-flatlist-carousel) | – | Interpolări de carusel. |
| MapLibre GL JS: exemple oficiale | – | [Display buildings in 3D](https://maplibre.org/maplibre-gl-js/docs/examples/3d-buildings/), [Animate camera around a point](https://maplibre.org/maplibre-gl-js/docs/examples/animate-camera-around-point/) (orbită lentă, bună pentru hero-ul site-ului), [Fly to](https://www.maplibre.org/maplibre-gl-js/docs/examples/flyto/), [fill-extrusion rounded corners](https://maplibre.org/maplibre-gl-js/docs/examples/fill-extrusion-rounded-corners/). Tutorial cu pitch 60, bearing 82: [Stadia](https://docs.stadiamaps.com/tutorials/adding-3d-buildings-to-your-maps-with-maplibre/). |

---

## 4. Stiluri de hartă: gratuite, fără cheie, legale în producție

**OpenFreeMap (alegerea actuală, rămâne).** Stiluri: `positron`, `bright`, `liberty`, `dark`, `fiord` la `https://tiles.openfreemap.org/styles/<nume>` ([quick start](https://openfreemap.org/quick_start/)). Nu cere cheie API. Am descărcat JSON-urile stilurilor: **numai `liberty` are strat 3D** (`building-3d`, `fill-extrusion`, minzoom 14, înălțimea din `render_height`, filtru `hide_3d`). `positron` nu are, dar sursa vectorială e aceeași (`openmaptiles`, source-layer `building`, cu `render_height` și `render_min_height`), deci stratul se poate adăuga, cum face deja `MapCanvas.web.tsx`. [ToS](https://openfreemap.org/tos/): serviciu „as-is”, fără SLA. Restricțiile țin de download offline în masă (max 3.000 tile-uri / 50 MB, 4 cereri paralele), nu de afișare. Atribuirea „OpenFreeMap © OpenMapTiles, Data from OpenStreetMap” trebuie să rămână vizibilă (cerută de ODbL). Riscul real e lipsa SLA-ului. Plasa de siguranță: proiectul e open source și se poate găzdui separat.

**Protomaps:** tile-uri PMTiles cu build-uri zilnice gratuite, licență ODbL Produced Work (atribuire OSM) ([downloads](https://docs.protomaps.com/basemaps/downloads)). Self-hosted (un fișier pe un bucket S3/R2) e varianta comercială curată. API-ul găzduit e gratuit doar non-comercial. **Stadia** și **MapTiler**: planurile gratuite **nu permit uz comercial** ([Stadia FAQ](https://stadiamaps.com/faqs/), [MapTiler Cloud terms](https://www.maptiler.com/terms/cloud/)). Le excludem.

**Atenție la Cluj:** în OSM, multe clădiri din Cluj nu au etaje sau înălțime, așa că extrudările pot ieși ca „cutii” egale. Testăm la zoom 15–16 în Centru, Mărăști și Zorilor. Dacă arată plat, păstrăm 3D-ul discret (opacitate 0,6–0,8, culoare foarte apropiată de sol) sau îl activăm doar în intro.

**react-native-maps în Expo Go (mobil):**
- **Android = Google Maps.** `customMapStyle` (JSON tip Google styling wizard / Snazzy Maps) funcționează și îl avem deja. `googleMapId` (cloud styling) cere cheie și proiect Google proprii, deci nu în Expo Go. În Expo Go nu trebuie cheie. La build-ul de magazin trebuie `androidGoogleMapsApiKey` ([Expo MapView docs](https://docs.expo.dev/versions/latest/sdk/map-view/)).
- **iOS = Apple Maps.** **`customMapStyle` nu se aplică** (secțiunea de styling din README e „Google Maps Only”). Pârghiile premium pe iOS sunt: `mapType="mutedStandard"` (făcut exact ca markerii să iasă în față), `pointsOfInterestFilter` (lista goală sau doar `parking`), `showsBuildings`, `camera.pitch` 45–60, `userInterfaceStyle`, `showsCompass={false}` și `legalLabelInsets` ca logo-ul Apple să nu stea sub sheet ([MapView docs](https://github.com/react-native-maps/react-native-maps/blob/master/docs/mapview.md)). **`mutedStandard` lipsește acum din `MapCanvas.tsx`**: e o schimbare de o linie.
- `animateCamera` cu `duration` nu e suportat pe iOS: Apple folosește propria curbă. Intro-ul va avea durate ușor diferite pe iOS și Android. E acceptabil.
- Markeri: pe Android, view-urile custom sunt „fotografiate” ca bitmap. `tracksViewChanges={false}` după primul render e obligatoriu pentru performanță. Când pinul devine selectat, pornim tracking-ul pentru ~300 ms ([itnext: performant custom markers](https://itnext.io/performant-custom-map-markers-for-react-native-maps-ddc8d5a1eeb0)). Consecința: **animațiile de scale pe pin merg fluid pe iOS și web, dar pe Android sunt doar schimbări de stare**. Pe Android mutăm „wow-ul” în cameră și în card.

**Module din Expo Go utile aici:** `react-native-reanimated`, `react-native-gesture-handler`, `expo-blur`, `expo-linear-gradient`, `expo-haptics` (îl avem), `expo-glass-effect` (`GlassView` doar pe iOS 26+, cu fallback la `View` ([docs](https://docs.expo.dev/versions/v58.0.0/sdk/glass-effect/)); nu pune `opacity: 0` pe părinte, altfel sticla nu se mai randează). @gorhom/bottom-sheet e JS peste ele. Nu instalez nimic acum, doar le notez pentru iterație.

---

## 5. Carduri fără poze: ce punem în loc

Variante văzute în aplicații map-first:
1. **Placeholder gri cu icon de cameră** (Booking/Airbnb când lipsește poza): arată a gol, a anunț neterminat.
2. **Gradient de brand cu icon** (fintech, Revolut-style): curat, dar generic și „AI-looking” dacă toate cardurile sunt la fel.
3. **Card tipografic dens** (Uber, Citymapper, Linear): preț mare, date în rânduri, fără imagine. Arată premium, dar fără ancoră vizuală.
4. **Snapshot de hartă cu locul exact** (Find My, Apple Maps place card, Zillow fără poze): fiecare card e unic, real și relevant („unde e”), și nu e ilustrație.
5. **Hartă blurată**: atmosferic, dar ascunde exact informația utilă.

**Recomandare: 4 + 3 combinate, adică un „map-crop cover”.** Partea de sus a cardului (16:9 sau 4:3) e un decupaj al hărții noastre, în același stil deschis, la zoom 17, pitch 45 (cu clădiri 3D unde există), cu pinul locului în centru, plus un gradient de jos în sus de la `rgba(12,30,82,0.55)` la transparent pe ultima treime. Peste gradient: tipul locului („Curte · acoperit”) cu alb, și o pastilă amber dacă e „disponibil acum”. Dedesubt, corpul tipografic: preț mare (Barlow Condensed, cifre tabulare), „lei/oră”, minute de mers până la reperul căutat, rating, iconuri de atribute (EV, acoperit, poartă). Când gazda urcă poze, poza înlocuiește decupajul și harta mică trece în colț ca „inset” rotund de 56 px. Așa cardul arată la fel de bine înainte și după poze.

Implementare fără dependențe noi:
- **Android:** `MapView` cu `liteMode` (Google Lite Mode, bitmap static, ieftin într-o listă).
- **iOS:** `MapView` non-interactiv randat o dată, apoi `takeSnapshot()` și rezultatul pus în cache (AsyncStorage / fișier) pe id-ul locului.
- **Web:** o singură instanță maplibre ascunsă, cu `preserveDrawingBuffer`, care trece prin coordonatele cardurilor vizibile și face `canvas.toDataURL()`. Alternativ, o instanță mică `interactive:false` creată doar pentru cardurile din viewport.
- Mai târziu: generare server-side a imaginilor la publicarea anunțului.

---

## Direcția recomandată

### Spec vizual pentru ecranul principal map-first (strat cu strat, de jos în sus)

**Stratul 0: Harta (85–100% din ecran la prima deschidere)**
- *Web:* OpenFreeMap `positron` recolorat: sol `#F3F5F9`, drumuri `#FFFFFF` cu contur `#E3E8F0`, drumuri mari `#E6EAF2`, apă `#D5E1F1`, parcuri `#E6EDE8` (saturație mică), etichete `#6B7590` cu halo alb, POI-uri ascunse. Clădiri 3D cu stratul `ps-3d`: `#E4E9F2` → `#CDD6E6` după înălțime, opacitate 0 → 0,85 între zoom 14 și 15.
- *Android:* JSON-ul `customMapStyle` existent, aliniat la culorile de mai sus.
- *iOS:* `mapType="mutedStandard"`, `pointsOfInterestFilter={[]}`, `showsBuildings`, `showsCompass={false}`.
- *Cameră de repaus:* zoom ~15, **pitch 45°**, bearing −12° (unghiul îi dă adâncime față de o hartă plată).
- *Accent noapte (opțional, automat după 20:00 sau din toggle):* stil derivat din `dark`/`fiord`, recolorat pe bleumarin: sol `#0A1633`, drumuri `#14264F`, etichete `#8C9AC0`, clădiri `#1A2C5C`, pini albi/amber. Fără verde, fără lime.

**Stratul 1: Date pe hartă**
- Opțional, poligoane de zonă (campus, zone tarifare) cu fill `rgba(12,30,82,0.05)` și contur punctat `rgba(12,30,82,0.25)`, 1 px.
- Locația utilizatorului: punct bleumarin 14 px, inel alb 3 px, halou amber `rgba(255,184,28,0.25)` care pulsează.

**Stratul 2: Pini**
- *Pastilă de preț (top ~40 după relevanță):* fundal alb, text `#0C1E52` Barlow Semi Condensed 600 13–14 px („12 lei”), înălțime 28, padding 10, raza 14, bordură 1 px `rgba(12,30,82,0.12)`, umbră `0 4 12 rgba(12,30,82,0.18)`, coadă de 6 px. Un punct amber de 6 px în stânga dacă e „liber acum”.
- *Mini-pin (restul):* cerc alb de 10 px cu centru bleumarin de 4 px.
- *Selectat:* fundal `#0C1E52`, text alb, inel amber de 2 px, scale 1,12, zIndex maxim. Ceilalți pini scad la opacitate 0,55 (ideea Citymapper).
- *Vizitat:* text `#6B7590`.
- *Clustere (doar dacă depășim ~150 de locuri):* cerc bleumarin cu număr alb și inel alb de 3 px.

**Stratul 3: Căutarea (bara care a plăcut, mutată să plutească)**
- Pastilă plutitoare sus, la 12 px sub safe area, margini 16, înălțime 56, raza 28. Pe iOS 26 e `GlassView`. Altfel, `expo-blur` intensity 40, tint `light`, peste alb 78%. Umbră `0 8 24 rgba(12,30,82,0.12)`.
- Sub ea, un rând de chip-uri de filtru („Acum”, „Acoperit”, „EV”, „Lunar”, „Lângă UBB”) pe sticlă, iar chip-ul activ e bleumarin plin.
- Buton rotund de 44 px pentru „locația mea”, pe sticlă, în dreapta-jos deasupra sheet-ului.

**Stratul 4: Sheet-ul**
- @gorhom/bottom-sheet cu 3 snap-uri: **peek 104 px** (mâner + „142 de locuri în Cluj · de la 3 lei/h”), **44%** (carusel/listă), **92%** (listă completă, iar harta rămâne vizibilă sus).
- Fundal alb, raza 24 sus, mâner 36×4 `#D5DAE5`, umbră `0 -6 24 rgba(12,30,82,0.10)`.
- `mapPadding.bottom` legat de poziția sheet-ului, ca pinul selectat să nu ajungă sub sheet.
- La 92% apare un buton plutitor „Hartă” (bleumarin, text alb).

**Stratul 5: Carduri**
- În peek/44%: carusel orizontal cu carduri de 84% din lățime, snap, interval 12. Cardul activ are scale 1 și opacitate 1, vecinii 0,94 și 0,7.
- Cardul are cover-ul „map-crop” (secțiunea 5) și corpul tipografic. Raza 20, bordură 1 px `#E8ECF3`, fără umbre grele.
- Sincronizare: swipe pe card → pinul devine selectat și camera se mută; tap pe pin → caruselul face scroll la cardul lui.

**Mișcare (durate și easing)**

| Moment | Ce se întâmplă | Durată / curbă |
|---|---|---|
| Intro la deschidere | Din zoom 12, pitch 0 spre zoom 15, pitch 45, bearing −12 | 2200 ms, easeInOutCubic (`flyTo` cu `curve 1.4`, `speed 1.1` pe web). Pe iOS curba e a sistemului. Sare peste intro dacă `reduceMotion` e activ. |
| Pini după intro | Apar pe rând, de la centru spre margini | Stagger 25 ms; fiecare cu spring (damping 14, stiffness 180): scale 0,6 → 1, translateY −8 → 0, opacitate 0 → 1. Pe Android doar fade. |
| Căutare și chip-uri | Intră după ce camera se oprește | 280 ms, easeOutCubic, translateY 8 → 0 |
| Selectare pin | Scale 1 → 1,12, culoare inversată, haptic `selection` | 180 ms, spring (damping 18) |
| Card ↔ cameră | Camera centrează locul (offset deasupra sheet-ului) | 450 ms, easeOutCubic |
| Snap sheet | Între detente | spring, damping 22, stiffness 220 |
| Puls locație | Haloul crește de la 1 la 2,2 cu opacitate 0,35 → 0 | 2000 ms în buclă, easeOut |
| Inactivitate pe web (hero) | Orbită lentă a camerei | 1° pe secundă, oprită la orice interacțiune |

**Culori, pe scurt:** alb și gri-albăstrui pentru 85% din ecran, bleumarin `#0C1E52` pentru text, selecție și acțiuni, amber `#FFB81C` sub 5% din suprafață (punct „liber acum”, inel de selecție, CTA-ul principal). Amber-ul folosit rar e cel care îl face să pară scump.

### Cele 8 tehnici de implementat primele (după wow / efort)

1. **Hartă de bază stinsă peste tot**: `mutedStandard` + `pointsOfInterestFilter={[]}` pe iOS și alinierea culorilor pe Android/web. *Efort: o oră. Efect: imediat „mai scump”.*
2. **Pitch 45° + clădiri 3D + intro fly-to și pe mobil** (pe web există deja): camera de repaus înclinată, nu plată. *Efort: mic.*
3. **Pastile de preț pe două niveluri, cu selectat bleumarin + inel amber și restul pinilor estompați.** *Efort: mic–mediu. E semnătura vizuală a ecranului.*
4. **Căutarea plutitoare pe sticlă + chip-uri**: aceeași bară care a plăcut, dar peste hartă. *Efort: mic (`expo-blur` / `expo-glass-effect`).*
5. **Sheet cu 3 snap-uri și padding-ul hărții sincronizat.** *Efort: mediu (gorhom + reanimated, ambele merg în Expo Go).*
6. **Carusel de carduri sincronizat cu pinii** (swipe → cameră, tap pe pin → card). *Efort: mediu. Asta face harta să fie interfața, nu decorul.*
7. **Cover „map-crop” în locul pozelor lipsă**, cu gradient bleumarin și tipografie de date. *Efort: mediu. Rezolvă și problema „cartoonish”, pentru că ilustrațiile dispar complet.*
8. **Micro-mișcare: pini care apar pe rând, puls pe locație, haptic la selecție.** *Efort: mic–mediu. Pe Android doar fade.*

Bonus, după cele 8: modul de noapte pe bleumarin și orbita lentă a camerei pe hero-ul site-ului.

**Ce să nu facem:** sticlă peste tot (doar pe elementele care plutesc peste hartă), umbre colorate, gradient-uri amber pe suprafețe mari, emoji sau ilustrații pe pini, și 3D „la maxim” acolo unde datele OSM din Cluj fac clădirile să arate ca niște cutii egale.
