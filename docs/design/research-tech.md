# ParkSync: research tehnic pentru UI (Expo SDK 58, iOS + Android + web)

*Data: 11 dec 2026. Stack verificat în `mobile/package.json`: expo ~58.0.24, expo-router ~58.0.31, RN 0.88.1, React 19.3, react-native-web 0.21, react-native-maps 1.29.11, react-native-svg 15.16, @expo/vector-icons 15. Versiunile compatibile SDK 58 de mai jos sunt citite direct din `node_modules/expo/bundledNativeModules.json` (aceeași sursă pe care o folosește `npx expo install`) și din documentația `docs.expo.dev/versions/v58.0.0`. Stelele și datele GitHub sunt luate prin GitHub API pe 11 dec 2026.*

## 0. Pe scurt: ce avem deja și ce contează

- `src/lib/theme.ts` + `src/components/ui.tsx` sunt deja un mic design system: tokeni (`c`, `font`, `r`, `sp`, `lift`), tipografie (`T`), `Press` cu arc pe `Animated`, `Button`, `Chip`, `Segmented`, `Card`, `Tag`, `Field`, `Stepper`, `Empty`, `ScoreRing`, `Stars`. **Concluzia principală: nu schimbăm sistemul de stilizare.** Orice migrare (NativeWind, Tamagui, Unistyles) ar rescrie fiecare ecran și ar aduce încă un sistem lângă cel existent. Skill-ul oficial Expo `expo-design-system` spune explicit același lucru: „Never introduce a second system beside an existing one”.
- Animația merge acum pe `Animated` din RN, cu `useNativeDriver`. E suficient pentru apăsări și pentru intrarea foii de jos. Reanimated devine necesar abia când vrem gesturi legate de animații (foaie trasă cu degetul, galerie cu paralaxă, header care se micșorează la scroll).
- Harta are deja varianta pentru web (`MapCanvas.web.tsx`, plăci raster + proiecție Web Mercator), separată de `MapCanvas.tsx` (react-native-maps). Tiparul `.web.tsx` e cel corect.
- **Constrângere importantă:** aplicația rulează pe telefon prin **Expo Go**. Orice bibliotecă cu cod nativ care nu e inclusă în Expo Go ar obliga la development build. Toate recomandările de mai jos sunt marcate „Included in Expo Go” în documentația SDK 58, cu excepția celor marcate explicit.
- Două lucruri găsite în treacăt, de corectat separat: `app.json` are `"userInterfaceStyle": "dark"` și `backgroundColor: "#0B0D10"`, deși tema actuală e albă cu bleumarin. Pe Android asta poate da flash închis la pornire și controale de sistem întunecate. `android.adaptiveIcon.backgroundColor` e tot `#0B0D10`.

---

## 1. Aplicații open-source de tip booking / marketplace

Verdictul sincer: **nu există pe GitHub o aplicație Expo de booking open-source de calitate „de producție”.** Clonele Airbnb sunt aproape toate tutoriale (sub 400 de stele, SDK-uri vechi). Calitatea de producție o găsești în aplicații universale mari care nu sunt de booking (Bluesky, Expensify). De la clone copiem tiparele de ecran, iar de la Bluesky tiparele de inginerie (web + native).

| Repo | ⭐ | Ultimul push | Stack | Nivel |
|---|---|---|---|---|
| [Galaxies-dev/airbnb-clone-react-native](https://github.com/Galaxies-dev/airbnb-clone-react-native) | 337 | iun 2024 | Expo 49, Router 2, Reanimated 3, @gorhom/bottom-sheet 4, react-native-map-clustering, expo-blur, Clerk | **Tutorial**, dar cel mai bine lucrat vizual |
| [brandondurham1/hotel-booking-expo-app](https://github.com/brandondurham1/hotel-booking-expo-app) | 14 | 8 dec 2026 | **Expo 58, RN 0.88.1**, expo-router 58, expo-image; backend Express+Mongo, consolă staff React | Proiect de portofoliu complet, **același SDK ca noi** |
| [sashtriyasam/ParkEasy](https://github.com/sashtriyasam/ParkEasy) | 2 | mai 2026 | Expo 54, Router 6, Reanimated 4, react-native-maps | Tutorial/portofoliu. Singurul parking cu două roluri (client + furnizor) |
| [ZikaZaki/airbnb-mobile-app](https://github.com/ZikaZaki/airbnb-mobile-app), [denvudd/airbnb-expo](https://github.com/denvudd/airbnb-expo), [kashaf12/airbnb](https://github.com/kashaf12/airbnb) | <20 | 2024 | variante ale tutorialului Galaxies | Tutorial (copii) |
| [bluesky-social/social-app](https://github.com/bluesky-social/social-app) | 18.4k | zilnic | Expo, un singur codebase iOS/Android/web, 72 de fișiere `.web.tsx`, Maestro e2e | **Producție**. Referință pentru web universal, nu pentru booking |
| [Expensify/App](https://github.com/Expensify/App) | 5.1k | zilnic | RN + react-native-web, producție | **Producție**, dar foarte mare și greu de urmărit |
| [obytes/react-native-template-obytes](https://github.com/obytes/react-native-template-obytes) | 4.4k | oct 2026 | Expo 54, Uniwind, gorhom 5, moti, FlashList, jest-expo + RNTL, `+html.tsx` | Template de calitate. Util pentru setup-ul de teste, nu pentru stil |
| [founded-labs/react-native-reusables](https://github.com/founded-labs/react-native-reusables) | 8.8k | nov 2026 | „shadcn/ui pentru RN”, NativeWind/Uniwind | De calitate, dar cere Tailwind. Îl folosim doar ca inspirație de API |

**Ce merită copiat (tipare, nu cod):**

1. **Galaxies Airbnb** (`components/ExploreHeader.tsx`, `ListingsBottomSheet.tsx`, `ListingsMap.tsx`, `app/listing/[id].tsx`, `app/(modals)/booking.tsx`):
   - *Search header*: o „pastilă” de căutare (Unde? · Oricând · Oricine) plus un rând orizontal de categorii cu iconiță și subliniere animată sub cea activă. La noi categoriile ar fi: Lângă mine, Acoperit, Încărcare EV, Lângă stadion/UBB, Lunar.
   - *Bottom sheet peste hartă*: harta pe tot ecranul, lista într-o foaie cu 2 poziții (un mâner cu „N locuri”, apoi listă completă) și un buton plutitor „Hartă” când lista e deschisă. Același model are Airbnb.
   - *Detaliu listing*: galerie sus cu paralaxă (`useScrollViewOffset` din Reanimated), header transparent care devine opac la scroll, cu acțiunile Share/Favorit, și **bară de rezervare fixă jos** (preț/oră + buton „Rezervă”).
   - *Modal de rezervare pe pași*: carduri acordeon (Unde → Când → Cine) care se extind pe rând, pe fundal `BlurView`, cu „Șterge tot / Caută” jos. La noi: Unde → Când (azi/mâine + interval orar) → Vehicul.
   - Atenție: codul e pe SDK 49, Reanimated 3 și gorhom 4. Tiparele sunt bune, API-urile nu se mai copiază direct.
2. **Azure Bay (hotel-booking-expo-app)**: structura de rute pe SDK 58 cu grupuri `(app)/(tabs)`, `hotel/[id]`, `trips/[id]`, `stay/[id]/...`. Arată cum se separă descoperirea de „șederea activă”. Pentru noi: „rezervarea în curs” ca ecran propriu cu timer și chitanță (avem deja `booking/[id]`). Folosește doar expo-image în plus față de template. Asta confirmă că se poate un UI bun cu puține dependențe.
3. **ParkEasy**: împărțirea pe roluri `(customer)` / `(provider)` și fluxul `booking/vehicle → payment → success`. E util pentru wizard-ul de gazdă (`(provider)/add-facility.tsx`). Calitatea vizuală e medie.
4. **Bluesky social-app**: `src/alf/breakpoints*.ts` și `useWebMediaQueries`, adică breakpoints centralizate, fișiere `.web.tsx` doar acolo unde chiar diferă, și fluxuri Maestro în `__e2e__/flows/*.yml`. E cel mai bun exemplu de app Expo universal în producție.

Pentru **wizard-ul de gazdă** (multi-step) nu am găsit niciun exemplu open-source bun. Recomand să-l construim noi: un `Stack` dedicat în `src/app/host/new/` cu pași ca rute (`location`, `photos`, `schedule`, `price`, `review`), o bară de progres sus și „Înapoi / Continuă” fixe jos. Ciorna se ține în store, ca să nu se piardă la back. Așa face Airbnb „Become a host”.

---

## 2. Skills pentru agenți (Claude Code) pe UI/UX

Nu am instalat nimic. Starea actuală pe mașina lui Edy: `frontend-design@claude-plugins-official` este **deja instalat**, iar `expo` nu este.

| Skill | Ce conține | Util pentru noi? | Instalare |
|---|---|---|---|
| **[expo/skills](https://github.com/expo/skills)** (oficial Expo, 4.4k ⭐, actualizat azi) | 23 de skill-uri: `expo-design-system` (tokeni, audit de „drift”, `native-slop.md` cu 20 de anti-tipare ale ecranelor generate de AI, plus verificări prin grep), `expo-native-ui` (HIG, efecte, gradient, responsive), `expo-animation` (Reanimated + Gesture Handler + haptics, „ar trebui să animeze?”), `expo-router` (stack, modale, form sheets, NativeTabs, header search), `expo-ui` (@expo/ui), `eas-hosting`, `eas-workflows` (Maestro în CI), `expo-upgrade` | **Da, prioritar.** E scris pentru SDK-ul curent și corectează API-urile depășite pe care le-ar propune un model din memorie. Pluginul înregistrează și Expo MCP Server. Atenție: `expo-ui` și `expo-native-ui` împing spre look nativ Apple, iar noi vrem un brand propriu (Booking/Airbnb), așa că le folosim cu discernământ | `claude plugin install expo@claude-plugins-official` (sau `/plugin install expo@claude-plugins-official`); alternativ `npx skills add expo/skills` |
| **[anthropics/skills](https://github.com/anthropics/skills) → `frontend-design`** (207k ⭐) | Ghid de direcție estetică: tipografie, paletă, evitarea look-ului generic | **Deja instalat.** Util pentru direcția vizuală, dar e gândit pentru web/HTML | — |
| **anthropics/skills → `webapp-testing`** | Scripturi Python Playwright plus `with_server.py`, care pornește serverul, rulează testul și îl oprește | Maybe. Avem deja Playwright MCP, iar `@playwright/test` în proiect e mai simplu | `/plugin marketplace add anthropics/skills` |
| **[nextlevelbuilder/ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill)** (162k ⭐, activ) | 80 de stiluri, 194 de palete, 74 de perechi de fonturi, 141 de reguli UX, plus un script Python `search.py` (fără rețea) care generează design system. Stack „React Native” fără mențiuni de Expo | **Maybe, prioritate mică.** E bun ca listă de verificare UX (accesibilitate, formulare). Paleta și fonturile sunt deja decise la noi, iar generatorul ar propune alt sistem. Cere Python 3 | `/plugin marketplace add nextlevelbuilder/ui-ux-pro-max-skill` apoi `/plugin install ui-ux-pro-max@ui-ux-pro-max-skill` |
| **[vercel-labs/agent-skills](https://github.com/vercel-labs/agent-skills)** (35.8k ⭐) | `react-native-skills` (performanță liste, Reanimated, imagini, fonturi) și `web-design-guidelines` (audit UI web: accesibilitate, focus, formulare) | **Da pentru `web-design-guidelines`** (auditează varianta web). `react-native-skills` se suprapune cu Expo | `npx skills add vercel-labs/agent-skills --skill web-design-guidelines` |
| **[callstackincubator/agent-skills](https://github.com/callstackincubator/agent-skills)** (1.7k ⭐) | `react-native-best-practices` (FPS, startup, bundle), `react-native-testing` (RNTL), `agent-device` (automatizare pe emulator, screenshot-uri), `dogfood` (QA exploratoriu) | Maybe: `react-native-testing`, dacă facem teste RNTL | `npx skills@latest add callstackincubator/agent-skills --skill react-native-testing` |
| [ComposioHQ/awesome-claude-skills](https://github.com/ComposioHQ/awesome-claude-skills) (81k ⭐), [travisvn/awesome-claude-skills](https://github.com/travisvn/awesome-claude-skills) (16k ⭐) | Liste curatoriate, nu skill-uri | Doar pentru descoperire | — |

---

## 3. Biblioteci: compatibilitate SDK 58 + web, mentenanță, recomandare

Legendă: **USE** = adăugăm acum; **MAYBE** = la nevoie, pentru o funcție anume; **AVOID** = nu.

| Bibliotecă | Versiune SDK 58 | Web | Expo Go | Mentenanță | Verdict |
|---|---|---|---|---|---|
| **react-native-reanimated** (+ `react-native-worklets`) | 4.7.1 / 0.13.0 | da | da | Software Mansion, release ieri (4.8.1 e pentru SDK următor; **nu** urcăm peste ce dă `expo install`) | **USE** când facem foaia trasă cu degetul, header-ul la scroll și galeria. Plugin-ul Babel e configurat automat de `babel-preset-expo` |
| **react-native-gesture-handler** | ~3.3.0 | da | da | activ (3.5 pe npm) | **USE**, împreună cu Reanimated, pentru foaia de pe hartă |
| **expo-image** | ~58.0.18 (docs: ~58.0.19) | da | da | Expo | **USE**: cache, `placeholder` cu blurhash, `transition` de fade, `contentFit`. Înlocuiește `Image` în carduri și galerie. Pe web randează `<img>` optimizat |
| **expo-linear-gradient** | ~58.0.4 | da | da | Expo | **USE** (mic): gradient peste poza din card și header, plus shimmer pentru skeleton |
| **expo-blur** | ~58.0.6 | da (CSS `backdrop-filter`) | da | Expo | **MAYBE**: pe Android blur-ul real cere `blurMethod="dimezisBlurView"`, altfel apare doar translucid. Folosit doar pentru butoanele plutitoare peste hartă și fundalul modalului |
| **@expo/ui** (`BottomSheet` universal + drop-in `@expo/ui/community/bottom-sheet`, compatibil cu API-ul gorhom) | bundled ~58.0.28 (docs: ~58.1.1) | da (pe web e un `<dialog>`) | da | Expo, foarte activ | **MAYBE → USE pentru foi modale** (filtre, alegere vehicul, confirmări). Pe iOS/Android e foaie nativă reală (SwiftUI/Compose). **Nu** e potrivit pentru foaia persistentă peste hartă: e modal. Nu suportă `BottomSheetBackdrop/Footer/FlashList`. `DateTimePicker`-ul drop-in e **doar iOS/Android** |
| **@gorhom/bottom-sheet** | 5.2.14 (peer: reanimated ≥3.16 \|\| ≥4, RNGH ≥2.16) | parțial | da | **Risc**: ultimul release pe 9 mai 2026. Din noiembrie–decembrie stau deschise multe PR-uri de fix pentru Reanimated 4 (spring care nu se oprește, `index`+`snapPoints` în același render, tastatura pe iOS, închiderea modalului pe web) | **AVOID deocamdată.** Foaia de pe hartă o facem noi cu Reanimated + RNGH (~150 de linii, 2–3 poziții de oprire), modalele cu @expo/ui |
| **moti** | 0.30.0 | da | da | **Abandonat de facto**: ultimul push în martie 2025. Issue deschis pe 1 dec 2026: Reanimated ≥4.6 dă warning din `useMotify` și `Skeleton` | **AVOID** |
| **@shopify/flash-list** | 2.3.2 | da | da | Shopify, activ | **MAYBE**: abia la sute de rezultate. Pentru zeci de locuri, `FlatList` ajunge |
| Carusel: **react-native-reanimated-carousel** | 5.2.2 (peer RNGH <4, reanimated ≥4.1) | da | da | activ (nov 2026) | **AVOID ca dependență**: galeria din listing se face cu `FlatList horizontal pagingEnabled` + expo-image + puncte de paginare. Pe web merge cu scroll-snap, fără nicio bibliotecă |
| Date range: **react-native-ui-datepicker** | 3.3.0, JS pur (dayjs) | da | da | 888 ⭐, ultimul release mai 2026 | **MAYBE**, doar pentru abonamente lunare sau intervale pe mai multe zile. Pentru rezervarea pe ore: chip-uri (Acum, +1h, +2h, Diseară, Mâine) + `Stepper`-ul existent, iar pe web `<input type="date">` într-un `.web.tsx` |
| **@marceloterreiro/flash-calendar** | 2.0.0 (cere FlashList) | parțial | da | 1.5k ⭐, ultimul release martie 2026 | AVOID (aduce încă o dependență) |
| **react-native-calendars** (Wix) | 1.1314 | da | da | 10k ⭐, greu, stil vechi | AVOID |
| Skeleton (`react-native-skeleton-placeholder`, `expo-skeleton`) | — | — | — | cer `react-native-linear-gradient` nativ, respectiv sunt abandonate | **AVOID**: facem `Skeleton` în `ui.tsx` cu `Animated` (opacitate 0.5↔1) sau cu shimmer din expo-linear-gradient, folosind `c.sunken` |
| Iconițe: **lucide-react-native** | 1.90 (peer react-native-svg ≤15 ✓) | da | da | foarte activ | **AVOID**: avem deja `@expo/vector-icons`, care include **Feather** (strămoșul Lucide, același stil liniar 2px ca Airbnb) și Ionicons outline. Zero dependențe noi. Lucide ar merita doar dacă lipsesc iconițe specifice (ex. EV) |
| **NativeWind** v4.2.7 / v5 | v5 e încă **RC** (rc.2 pentru SDK 58); `latest` pe npm e v4 (Tailwind 3) | da | da | activ | **AVOID**: ar însemna migrarea tuturor stilurilor, iar v5 nu e stabil |
| **Uniwind** 1.14 (Tailwind 4, de la autorii Unistyles) | — | da | — | activ | AVOID (același motiv) |
| **Tamagui** 3.3 | — | da | — | activ, dar complex (compilator, config mare) | **AVOID** |
| **Unistyles 3** (3.9.1) | peer RN ≥0.85, **react-native-nitro-modules** | da | **nu** (cere build nativ) | activ | **AVOID**: ar scoate aplicația din Expo Go |
| **gluestack-ui** v5 | — | da | — | activ, dar bazat pe NativeWind | AVOID |
| Hartă pe web: **maplibre-gl** 6.22 + **react-map-gl** 8.1 (`react-map-gl/maplibre`) | doar web | da | n/a | foarte active | **MAYBE**, numai în `MapCanvas.web.tsx`: hartă vectorială reală (zoom fluid, pinch, clustere) în locul plăcilor raster. Bundle-ul mare (~250 kB gzip) se încarcă leneș. `@vis.gl/react-google-maps` e alternativa cu cheie Google |
| **expo-maps** | ~58.0.11 | **nu** | nu (cere build) | Expo | AVOID: iOS 17+, fără web. Rămânem pe react-native-maps |

**Principiul de selecție:** din cele 6 biblioteci care primesc „USE/MAYBE”, toate în afară de Reanimated/RNGH sunt module Expo (aceeași echipă, versiuni blocate pe SDK, web și Expo Go garantate).

---

## 4. Expo Router universal: bune practici pentru web

1. **Layout responsive (telefon vs desktop):**
   - Un singur hook `useLayout()` în `src/lib/`, bazat pe `useWindowDimensions()`, cu breakpoints `compact < 768 ≤ medium < 1120 ≤ wide`. Așa face și Bluesky (`src/alf/breakpoints.ts`). Nu folosim `Platform.OS === 'web'` pentru layout: o fereastră îngustă pe web trebuie să arate ca telefonul.
   - Pe `wide`, ecranul principal devine **listă în stânga (~420–480 px) + hartă în dreapta**, ca pe Airbnb/Booking desktop, nu foaie peste hartă. Detaliul unui loc are conținutul pe ~720 px și un **card de rezervare sticky în dreapta** în loc de bara fixă jos.
   - Lățime maximă pentru conținutul de tip formular sau profil: `maxWidth: 720, alignSelf: 'center'`.
2. **Header/footer doar pe web:** pentru tab-uri folosim `src/app/(tabs)/_layout.web.tsx` alături de `_layout.tsx`. Documentația SDK 58 confirmă că fișierul `.web.tsx` **înlocuiește complet** layout-ul pe web, dar numai dacă există și varianta fără extensie. Pe web punem un **top nav** (logo, căutare, „Devino gazdă”, cont), construit cu tab-urile headless `expo-router/ui` (`Tabs`, `TabList`, `TabTrigger`, `TabSlot`; marcate *experimental*), plus un footer simplu. Pe telefon rămâne tab bar-ul de jos. `NativeTabs` (`expo-router/native-tabs`) nu are tab bar de sistem pe web și cade pe o implementare de bază, deci tot avem nevoie de `_layout.web.tsx`.
3. **Modale pe web:** în SDK 58, rutele cu `presentation: 'modal'` sau `'formSheet'` apar **ca pagini obișnuite pe web**, iar modalul web experimental a fost scos. Rutele `auth` și `search` se văd deci ca pagini întregi. Dacă vrem overlay: `presentation: Platform.OS === 'web' ? 'transparentModal' : 'modal'` și randăm noi fundalul și cardul centrat (vezi „Build custom web modals” în docs).
4. **Fișiere pe platformă:** tiparul `MapCanvas.tsx` / `MapCanvas.web.tsx` e corect. Îl folosim doar pentru componente care chiar diferă (hartă, date picker, eventual galerie cu săgeți pe desktop). Logica comună stă în fișierul fără extensie.
5. **SEO / static rendering:** acum `web.output` e `"single"` (SPA). Pentru SEO trebuie `"output": "static"` plus `src/app/+html.tsx`. **În SDK 58**, `+html.tsx` trebuie să randeze `headNodes`/`bodyNodes` din `useServerDocumentContext()`, iar metadatele care trebuie să existe înainte de JS se pun cu `generateMetadata()`. `<Head>` din `expo-router/head` le actualizează doar după hidratare. Rutele dinamice (`spot/[id]`) cer `generateStaticParams()` la build, sau `output: "server"` cu data loaders (stabile în SDK 58). **Recomandare:** rămânem pe `"single"` până avem pagini publice care contează pentru Google (landing, „Parcare în Cluj – Centru”). Atunci trecem pe `static` doar pentru ele. Conținutul de după login n-are nevoie de SEO.
6. **Hărți pe web:** `react-native-maps` (MapView) e oficial doar Android/iOS. Păstrăm `MapCanvas.web.tsx`. Upgrade-ul opțional e MapLibre (vezi mai sus), cu aceeași interfață `MapHandle.flyTo` și `Pin[]`, ca ecranele să nu se schimbe.
7. **Detalii web care fac diferența:** `cursor: 'pointer'` și hover pe `Press` (prin `Pressable` cu `hovered` în style callback), focus vizibil pentru tastatură (acum există `WEB_NO_OUTLINE` care scoate outline-ul; trebuie înlocuit cu un inel de focus în culoarea `c.brand`, nu eliminat), `title` pe pagini, plus link-uri reale (`<Link href>`), ca să meargă click-dreapta și „deschide în tab nou”.

---

## 5. Testare UI: ce se poate rula într-o buclă de agent

| Unealtă | Ce acoperă | Pe Windows-ul lui Edy | Cost de setup | Verdict |
|---|---|---|---|---|
| **Playwright** (`@playwright/test` 1.66) contra Expo web | Screenshot-uri ale rutelor la 390×844 și 1280×800, fluxuri de click, regresie vizuală cu `toHaveScreenshot` | **Da, nativ**, fără emulator. Există deja și Playwright MCP | mic | **#1** |
| **jest-expo + React Native Testing Library** | Teste de componente și navigare (`renderRouter` din `expo-router/testing-library`), logică (format, store) | da | mic. Docs SDK 58: `npx expo install jest-expo jest @types/jest -- --dev` + `@testing-library/react-native` (v14 cere și `test-renderer` ca peer) | **#2** |
| **Maestro** (16.7k ⭐) | Fluxuri pe Android emulator / iOS simulator în YAML, plus web. Are `maestro mcp` și Maestro Studio (desktop, include Windows) | merge, cu Java 17+ și emulator Android; iOS doar pe macOS | mediu | **#3**, după ce există un emulator Android stabil. Bluesky îl folosește în producție. EAS Workflows are job Maestro (alpha) |
| **Expo „e2e”** (nou, prin agent-device, cu pași scriși în limbaj natural) | emulator/simulator | **doar prin WSL**, cere release build | mare | Nu acum |
| Visual regression SaaS (Argos, Chromatic) | diff-uri în CI | — | cont nou | Nu. `toHaveScreenshot` local ajunge |

**Setup minimal recomandat pentru bucla de agent (Playwright):**

- `mobile/playwright.config.ts`:
  - `webServer`: `npx expo start --web --port 8099` cu `reuseExistingServer: true`, `timeout: 180_000` (primul bundle Metro e lent). Pentru rulări deterministe: `npx expo export -p web` apoi `npx serve dist -s -l 8099`. `-s` e fallback SPA, necesar fiindcă output-ul e `single`.
  - `projects`: `phone` = `{ viewport: {width: 390, height: 844}, deviceScaleFactor: 3, isMobile: true, hasTouch: true }`; `desktop` = `{ viewport: {width: 1280, height: 800} }`. Ambele pe Chromium.
  - `expect.toHaveScreenshot`: `{ animations: 'disabled', maxDiffPixelRatio: 0.01 }`.
- `mobile/e2e/routes.spec.ts`: pentru fiecare rută (`/`, `/search`, `/results`, `/bookings`, `/host`, `/profile`, `/auth`, plus un `/spot/<id>` și un `/lot/<id>` cunoscute) se face `goto`, apoi `await page.evaluate(() => document.fonts.ready)` (fonturile Barlow se încarcă asincron și altfel produc diff-uri false), apoi `toHaveScreenshot(\`${route}.png\`, { mask: [page.getByTestId('map')] })`. Harta se maschează: plăcile vin din rețea și nu sunt deterministe.
- **Date:** pe web, `api.ts` se leagă de `http://<host>:8080`. Fie pornim backend-ul cu date seed înainte, fie interceptăm cu `page.route('**:8080/**', …)` și servim fixture-uri JSON din `e2e/fixtures/`. Interceptarea e mai stabilă pentru screenshot-uri.
- Scripturi în `package.json`: `"test:ui": "playwright test"`, `"test:ui:update": "playwright test --update-snapshots"`, `"test": "jest"`.
- Bucla agentului: modificare → `npm run typecheck && npm run lint` → `npm run test:ui` → citește PNG-urile din `test-results/` (diff, actual, expected) → corectează. Baseline-urile se actualizează doar când schimbarea vizuală e intenționată.

---

## Recomandare

### A. Dependențe de adăugat, în ordinea priorității

1. **Imagini și gradient** (risc zero, module Expo, web + Expo Go):
   ```sh
   npx expo install expo-image expo-linear-gradient
   ```
2. **Animație și gesturi** (pentru foaia de pe hartă, paralaxa din galerie și header-ul la scroll). Le adăugăm când începem acele ecrane, nu înainte:
   ```sh
   npx expo install react-native-reanimated react-native-worklets react-native-gesture-handler
   ```
3. **Foi modale native** (filtre, vehicul, confirmări). Opțional, după un test rapid pe web:
   ```sh
   npx expo install @expo/ui
   ```
4. **Opțional, la nevoie:** `npx expo install expo-blur` (butoane peste hartă) și `npx expo install react-native-ui-datepicker` (doar pentru abonamente pe mai multe zile).
5. **Nu adăugăm:** NativeWind/Uniwind/Tamagui/Unistyles/gluestack, moti, @gorhom/bottom-sheet, lucide, biblioteci de carusel sau skeleton, expo-maps. Skeleton-ul, galeria, chip-urile de timp și foaia de pe hartă le construim în `ui.tsx`, cu tokenii existenți.

### B. Skills de instalat (decide Edy)

1. **Expo oficial:** `claude plugin install expo@claude-plugins-official`. Primele de folosit: `expo-design-system` (audit cu `native-slop.md`), `expo-animation`, `expo-router`.
2. **Vercel `web-design-guidelines`:** `npx skills add vercel-labs/agent-skills --skill web-design-guidelines`, pentru auditul variantei web.
3. `frontend-design` e deja instalat. **ui-ux-pro-max** doar ca listă de verificare UX, nu ca generator de design system.

### C. Harness de testare, în ordinea priorității

1. **Playwright pe Expo web**, cu screenshot-uri la 390×844 și 1280×800 pentru toate rutele principale, harta mascată și API-ul interceptat:
   ```sh
   npx expo install @playwright/test -- --dev
   npx playwright install chromium
   ```
2. **jest-expo + RNTL** pentru componentele din `ui.tsx` și pentru navigare:
   ```sh
   npx expo install jest-expo jest @types/jest @testing-library/react-native -- --dev
   ```
3. **Maestro** (fluxurile căutare → rezervare și gazdă → adaugă loc) pe emulator Android, după ce primele două rulează stabil.

### D. Ordinea de lucru propusă

1. Reparăm `app.json` (`userInterfaceStyle` și culorile de fundal la tema albă).
2. Instalăm Playwright și facem baseline-ul de screenshot-uri **înainte** de redesign, ca să vedem diferențele.
3. Construim `useLayout()` + `(tabs)/_layout.web.tsx` (top nav pe desktop).
4. Adăugăm expo-image + gradient și refacem cardul de listing (poză, preț, distanță, disponibilitate).
5. Adăugăm Reanimated + RNGH și facem foaia de pe hartă cu poziții de oprire, galeria cu paralaxă și bara de rezervare sticky.
6. Facem wizard-ul de gazdă pe rute.

---

### Surse principale

- Expo: [Skills](https://docs.expo.dev/skills/), [@expo/ui SDK 58](https://docs.expo.dev/versions/v58.0.0/sdk/ui/), [BottomSheet universal](https://docs.expo.dev/versions/v58.0.0/sdk/ui/universal/bottomsheet/), [drop-in gorhom](https://docs.expo.dev/versions/v58.0.0/sdk/ui/drop-in-replacements/bottomsheet/), [Static rendering](https://docs.expo.dev/router/web/static-rendering/), [Platform-specific extensions](https://docs.expo.dev/router/advanced/platform-specific-modules/), [Custom tabs](https://docs.expo.dev/router/advanced/custom-tabs/), [Native tabs](https://docs.expo.dev/router/advanced/native-tabs/), [Web modals](https://docs.expo.dev/router/advanced/web-modals/), [Data loaders](https://docs.expo.dev/router/web/data-loaders/), [Unit testing](https://docs.expo.dev/develop/unit-testing/), [Router testing](https://docs.expo.dev/router/reference/testing/), [Using e2e](https://docs.expo.dev/guides/using-e2e/), [Maestro pe EAS](https://docs.expo.dev/eas/workflows/examples/e2e-tests/), [MapView](https://docs.expo.dev/versions/v58.0.0/sdk/map-view/), [expo-maps](https://docs.expo.dev/versions/v58.0.0/sdk/maps/)
- NativeWind v5 RC: [release plan #1818](https://github.com/nativewind/nativewind/discussions/1818), [migrare v4→v5](https://www.nativewind.dev/v5/guides/migrate-from-v4)
- Repo-uri: cele din tabelele de mai sus (stele și date prin GitHub API, 11 dec 2026); issues deschise la [gorhom](https://github.com/gorhom/react-native-bottom-sheet/issues) și [moti](https://github.com/nandorojo/moti/issues)
- Skills: [expo/skills](https://github.com/expo/skills), [anthropics/skills](https://github.com/anthropics/skills), [ui-ux-pro-max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill), [vercel-labs/agent-skills](https://github.com/vercel-labs/agent-skills), [callstack agent-skills](https://github.com/callstackincubator/agent-skills), [Maestro](https://github.com/mobile-dev-inc/Maestro)
