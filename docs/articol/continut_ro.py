"""Textul articolului ParkSync în română (versiunea predată pe 6 dec 2026). Structura blocurilor e descrisă în articol.py."""
TITLE = ("ParkSync: rețea IoT de senzori ultrasonici pentru monitorizarea parcărilor, "
         "tolerantă la pierderi, defecte și atacuri radio")
AUTHORS = "Eduard-George Cibu, Alex Goga, Vlad Botanel, Mihnea Dobocan"
AFFIL = ["Facultatea de Automatică și Calculatoare", "Universitatea Tehnică din Cluj-Napoca", "Cluj-Napoca, România"]

ABSTRACT = (
    "Căutarea unui loc de parcare liber în centrul orașelor produce trafic suplimentar și timp pierdut. Lucrarea prezintă "
    "ParkSync, un sistem IoT complet pentru Cluj-Napoca, construit în jurul unei singure întrebări experimentale: cât de mult "
    "poate fi redus traficul radio și consumul unui senzor ultrasonic de parcare fără ca harta locurilor libere să devină mai "
    "puțin corectă, și cum se comportă sistemul la pierderi de pachete, căderi ale infrastructurii și atacuri radio? Sistemul "
    "cuprinde 4000 de senzori ultrasonici simulați pe parcările reale din OpenStreetMap, un cadru radio binar de 22 B cu CRC-16 "
    "și HMAC, un gateway cu confirmări, deduplicare, protecție anti-replay și store-and-forward, un broker MQTT 3.1.1 scris de "
    "la zero, un backend cu API REST și WebSocket și o aplicație mobilă. Optimizarea senzorului arată că, la ultrasonic, "
    "măsurarea consumă 67–92% din energie, nu radioul; o confirmare rapidă a schimbărilor reduce latența p95 a detecției de la "
    "211 s la 87 s practic fără cost energetic, iar autonomia pe baterie ajunge la 3,0 ani. În rețeaua reală, harta are o "
    "acuratețe de 99,97% în regim normal și 99,77% la 20% pierderi radio, toate cele 150 de cadre invalide sunt respinse, iar "
    "după căderea brokerului sau a gateway-ului acuratețea revine peste 99,9% în cel mult 25 s.")
KEYWORDS = ("Internet of Things, senzori ultrasonici, MQTT, store-and-forward, parcare inteligentă, toleranță la defecte, "
            "CubeSat")

# Blocuri: ("h1", text) | ("h2", text) | ("p", text) | ("bullets", [..]) | ("fig", fișier, legendă)
#          | ("table", legendă, [antet], [[rânduri]], [lățimi relative]) | ("eq", text, nr)
BODY = [
    ("h1", "Introducere"),
    ("p", "În zonele centrale aglomerate, o parte importantă din trafic este formată din șoferi care caută un loc liber, "
          "ceea ce înseamnă timp pierdut, consum de combustibil și emisii suplimentare [1]. Cluj-Napoca are deja un precedent: "
          "aplicația municipală CityParking Cluj, lansată în 2020, afișează starea a 367 de locuri cu senzori de pe 10 străzi "
          "din zona centrală [2]. Datele acestui sistem nu sunt publice, așa că am construit o rețea simulată, dar rulată pe o "
          "infrastructură reală de rețea, pe inventarul parcărilor din OpenStreetMap [3]: 887 de parcări, dintre care 577 "
          "publice."),
    ("p", "Proiectul se încadrează în tema „CubeSat & IoT”: datele urcă de la senzori, prin noduri și gateway, spre o stație "
          "de sol, iar o parte din surse (parcările mari, numărate din imagini) ajung doar în ferestre de contact, ca printr-un "
          "releu satelitar. Cerința profesorului a fost folosirea exclusivă a senzorilor ultrasonici, ieftini, dar activi: "
          "fiecare măsurare costă energie. Contribuțiile lucrării sunt:"),
    ("bullets", [
        "un cadru radio binar de 22 B, autentificat, de aproape șapte ori mai mic decât echivalentul JSON;",
        "un gateway tolerant la defecte: confirmări, deduplicare, anti-replay și store-and-forward cu „coalescing”;",
        "optimizarea parametrilor senzorului ultrasonic pentru două montaje, cu o strategie de confirmare rapidă;",
        "un experiment live cu 4000 de senzori și injecție de defecte (pierderi, atac radio, căderea brokerului și a "
        "gateway-ului), cu metrici comparabile;",
        "o aplicație mobilă și o piață de locuri private în care sosirea și plecarea sunt detectate de senzorul locului.",
    ]),

    ("h1", "Lucrări similare"),
    ("p", "Lin et al. [4] clasifică soluțiile de parcare inteligentă după modul de detecție (magnetometru, ultrasonic, "
          "infraroșu, cameră), de colectare a informației și de diseminare către șoferi. Al-Turjman și Malekloo [5] analizează "
          "problemele de proiectare ale sistemelor de parcare în orașele IoT: tehnologia senzorilor, comunicația și "
          "consumul. Implementările stradale folosesc des magnetometre în carosabil, pentru autonomia lor de mulți ani; "
          "ultrasonicul e mai ieftin și precis, dar trebuie să emită periodic. Față de aceste studii, lucrarea de față "
          "cuantifică compromisul energie–latență–acuratețe al ultrasonicului și testează întregul lanț, de la cadrul radio la "
          "aplicație, sub defecte controlate. Pentru transport am folosit MQTT 3.1.1 [6], pentru integritate HMAC [7], pentru "
          "ordinea mesajelor aritmetica numerelor de secvență [8], iar pentru scenariul satelitar formatul CubeSat [9]."),

    ("h1", "Arhitectura sistemului"),
    ("p", "Fig. 1 prezintă arhitectura. Senzorii trimit cadre binare prin UDP (care ține locul legăturii radio) către un "
          "gateway; acesta le validează, le confirmă și le publică în broker. Backend-ul, echivalentul stației de sol, se "
          "abonează la topicurile senzorilor, păstrează starea fiecărui loc și o servește dashboard-ului operatorului și "
          "aplicației prin REST și WebSocket. Pe lângă acest plan de date există și un plan de control: backend-ul înrolează "
          "senzori noi și trimite comenzi prin topicuri MQTT reținute."),
    ("fig", "fig1_arhitectura.png", "Arhitectura ParkSync: planul de date (săgeți pline) și planul de control (linie întreruptă)."),
    ("h2", "Modelul de date"),
    ("p", "Fiecare citire circulă într-un cadru de 22 B (Tabelul I), față de aproximativ 150 B pentru același conținut în "
          "JSON. Cheia fiecărui nod se derivă din cheia principală și din identificator, K = HMAC(Kmaster, id), deci un nod "
          "compromis nu le expune pe celelalte. În MQTT, starea unui loc se publică pe parksync/v1/spot/{parcare}/{loc}, cu "
          "QoS 1 și flag-ul retained, împreună cu sursa datelor (senzor, barieră sau satelit), momentul măsurării și distanța "
          "măsurată."),
    ("table", "Câmpurile cadrului radio (22 B)", ["Câmp", "Octeți", "Tip și unitate"], [
        ["Versiune + tip", "1", "date / heartbeat"],
        ["sensor_id", "4", "întreg fără semn"],
        ["seq", "2", "număr de secvență, modulo 2^16"],
        ["Flag-uri", "1", "ocupat, baterie slabă, obturat"],
        ["Baterie", "2", "tensiune, mV"],
        ["Distanță", "2", "cm (0xFFFF = fără ecou)"],
        ["Timestamp", "4", "ms, ceasul nodului"],
        ["CRC-16/CCITT", "2", "detecția erorilor de transmisie"],
        ["HMAC-SHA256", "4", "autentificare, trunchiat la 4 B"],
    ], [3, 1.2, 4.5]),
    ("h2", "Gateway-ul"),
    ("p", "Gateway-ul verifică un cadru în ordinea costului: lungime, CRC, prezența senzorului în registru, apoi MAC-ul. "
          "Doar cadrele valide primesc un ACK autentificat de 11 B; senzorul retransmite de cel mult trei ori, cu așteptare "
          "exponențială. Duplicatele (ACK pierdut) sunt confirmate, dar nu republicate, iar cadrele vechi retrimise de un "
          "atacator sunt blocate prin compararea numerelor de secvență [8]. Când brokerul nu răspunde, gateway-ul păstrează "
          "mesajele într-un buffer. Am comparat două politici: FIFO, care le păstrează pe toate, și coalescing, care păstrează "
          "doar ultima stare a fiecărui senzor."),
    ("h2", "Brokerul și backend-ul"),
    ("p", "Brokerul MQTT 3.1.1 este scris de la zero, pe asyncio: QoS 0 și 1, mesaje reținute, wildcard-uri, keepalive, "
          "Last Will, sesiuni persistente și autentificare. Compatibilitatea a fost verificată cu clientul standard paho-mqtt, "
          "deci poate fi înlocuit cu Mosquitto. Backend-ul calculează latența fiecărui mesaj, detectează senzorii tăcuți sau "
          "obturați și ridică alerte în dashboard. Gateway-ul își anunță starea prin Last Will, așa că o cădere a lui apare "
          "imediat ca alertă."),

    ("h1", "Senzorul ultrasonic"),
    ("p", "Spre deosebire de magnetometru, care se trezește singur la schimbarea câmpului, ultrasonicul trebuie să măsoare "
          "periodic. Energia zilnică a unui nod este"),
    ("eq", [("E", ""), (" = ", "r"), ("N", ""), ("ping", "sub"), (" · ", "r"), ("E", ""), ("ping", "sub"), (" + ", "r"),
            ("N", ""), ("tx", "sub"), (" · ", "r"), ("E", ""), ("tx", "sub"), (" + ", "r"), ("E", ""), ("somn", "sub")], 1),
    ("p", "unde Nping și Ntx sunt numerele zilnice de măsurători și de transmisii. Am considerat o energie de 15 mJ per "
          "măsurare, un somn de "
          "2,9 J/zi și erori de ecou de 1% (fals ocupat) și 2% (mașină ratată), plus pietoni și mașini care trec peste senzor. "
          "Starea se schimbă doar după K citiri consecutive care o contrazic. Varianta proprie, „confirmarea rapidă”, face cele "
          "K−1 citiri suplimentare la un interval scurt g, în loc să aștepte perioada întreagă. Am evaluat 63 de configurații "
          "pe 90 de locuri, timp de 24 h simulate, pentru două montaje: în carosabil, pe baterie, și pe stâlp sau tavan, "
          "alimentat (Tabelul II, Fig. 2)."),
    ("table", "Configurațiile alese pentru senzorul ultrasonic", ["Variantă", "Acuratețe", "p95", "Energie", "Autonomie"], [
        ["Carosabil: ping 60 s, K=3, g=10 s", "99,08%", "87 s", "34 J/zi", "3,0 ani"],
        ["Stâlp: ping 10 s, K=3, g=10 s", "99,53%", "33 s", "141 J/zi", "alimentat"],
        ["Fără confirmare rapidă (ping 60 s)", "97,51%", "211 s", "33 J/zi", "3,1 ani"],
        ["Magnetometru (referință)", "99,64%", "20 s", "10 J/zi", "≥ 10 ani"],
    ], [2.4, 1.55, 1.1, 1.45, 1.65]),
    ("fig", "fig2_energie_latenta.png", "Compromisul autonomie–latență pentru cele 63 de configurații ale senzorului ultrasonic."),
    ("p", "Două rezultate contează. Primul: la ultrasonic, măsurarea consumă 67% din energie pe baterie și 92% în montajul "
          "alimentat, deci reducerea traficului radio nu mai e pârghia principală. Al doilea: confirmarea rapidă reduce latența "
          "p95 de la 211 s la 87 s practic fără cost energetic, cu o condiție găsită de optimizare: fereastra (K−1)·g trebuie "
          "să fie mai lungă decât trecerea unui pieton sau a unei mașini peste senzor, de aproximativ 20 s. Cu g = 5 s, "
          "detecțiile false cresc de peste 40 de ori. Senzorul acoperit de zăpadă sau murdărie este recunoscut după K citiri sub "
          "5 cm și raportat cu flag-ul „obturat”, iar locul respectiv e scos din numărătoare."),

    ("h1", "Metodologie experimentală"),
    ("p", "Toate procesele rulează pe un singur laptop (Windows), comunicând prin rețeaua locală: 4000 de noduri (3571 pe "
          "stâlp, 429 în carosabil), un gateway, brokerul și backend-ul, cu timpul simulat accelerat de 60 de ori. Fiecare "
          "rulare trece prin aceleași faze: (1) regim normal; (2) atac radio cu 200 de cadre: 50 cu MAC fals, 50 de la noduri "
          "neînrolate, 50 corupte și 50 retrimise; (3) oprirea brokerului timp de 15 s; (4) oprirea gateway-ului timp de 10 s. "
          "Am repetat experimentul cu 2% și 20% pierderi pe legătura radio și cu cele două politici de buffer."),
    ("p", "Acuratețea hărții este fracțiunea senzorilor pentru care backend-ul arată aceeași stare ca senzorul, măsurată "
          "instantaneu (include mesajele încă în tranzit, deci 100% nu se atinge nici în regim normal). Latența este timpul de "
          "la măsurare până la recepția în backend. Mai raportăm rata de confirmare a mesajelor, dimensiunea maximă a buffer-ului "
          "din gateway și autonomia estimată a senzorilor din carosabil."),

    ("h1", "Rezultate"),
    ("table", "Acuratețea hărții în experimentul live", ["Fază", "Coal. 2%", "Coal. 20%", "FIFO 2%"], [
        ["Normal", "99,97%", "99,77%", "99,92%"],
        ["Atac radio", "100,00%", "99,82%", "99,80%"],
        ["Broker căzut (15 s)", "91,95%", "91,67%", "91,82%"],
        ["Broker repornit (20 s)", "99,95%", "99,92%", "99,90%"],
        ["Gateway căzut (10 s)", "94,12%", "94,29%", "94,27%"],
        ["După un heartbeat", "99,95%", "99,87%", "99,97%"],
        ["Latență p95, normal", "2 ms", "314 ms", "10 ms"],
        ["Mesaje confirmate", "94,3%", "92,4%", "94,2%"],
        ["Buffer maxim (mesaje)", "3989", "3994", "4745"],
        ["Autonomie (carosabil)", "2,8 ani", "2,5 ani", "2,8 ani"],
    ], [3.2, 1.4, 1.5, 1.4]),
    ("fig", "fig3_live.png", "Acuratețea hărții în fiecare fază, pentru cele trei rulări (zonele colorate: defectele injectate)."),
    ("p", "În regim normal, harta are o acuratețe de 99,97%, cu latențe de ordinul milisecundelor, pentru că rețeaua e "
          "locală. La 20% pierderi radio, acuratețea rămâne 99,77%, dar latența p95 urcă la 314 ms, cât durează o retransmisie, "
          "iar autonomia senzorilor din carosabil scade de la 2,8 la 2,5 ani din cauza încercărilor suplimentare."),
    ("p", "Atacul radio nu a trecut: toate cele 150 de cadre invalide au fost respinse fără ACK, iar cele 50 de cadre retrimise "
          "au fost confirmate, dar nepublicate. Cât timp brokerul a fost oprit, acuratețea a scăzut la aproximativ 92%, pentru "
          "că schimbările nu mai ajungeau în backend, dar gateway-ul a păstrat aproape 4000 de mesaje în buffer și niciun mesaj "
          "nu s-a pierdut. După repornire, backlog-ul a fost livrat (p95 de 8,4 s în rularea cu 20% pierderi), iar acuratețea a "
          "revenit la 99,9% în 20 s. Căderea gateway-ului este mai gravă: senzorii nu păstrează local mesajele, așa că "
          "schimbările din cele 10 s se pierd după trei retransmisii, iar harta se repară abia la următorul heartbeat, în "
          "aproximativ 25 s."),
    ("p", "Comparația dintre politicile de buffer a dat un rezultat mai modest decât prezicea simularea: coalescing-ul ține "
          "cu circa 15% mai puține mesaje în buffer, cu aceeași acuratețe după revenire, pentru că pe o rețea locală "
          "backlog-ul se golește în sub o secundă. Avantajul ar conta pe o legătură lentă sau intermitentă. Pentru releul de "
          "tip CubeSat, simularea arată limita cealaltă: cu o trecere la 95 de minute, acuratețea la nivel de loc scade la "
          "84,9%, deci releul satelitar e potrivit pentru agregate (numărul de mașini dintr-o parcare mare), nu pentru starea "
          "live a fiecărui loc."),
    ("p", "Volumul de date rămâne mic: un senzor din carosabil trimite circa 80 de mesaje pe zi (schimbări plus un heartbeat "
          "la 20 de minute), adică sub 2 kB pe zi, față de 1440 de mesaje la raportarea periodică la 60 s."),

    ("h1", "Aplicația și locurile private"),
    ("p", "Aplicația mobilă (React Native, Expo) afișează parcările publice live, caută destinații în inventarul OpenStreetMap "
          "și recomandă opțiuni după un cost generalizat: timp de mers, preț și probabilitatea de a găsi loc. Peste parcările "
          "publice am adăugat o piață de locuri private: gazdele își închiriază locul pe intervalele în care nu îl folosesc. "
          "Fiecare loc privat are propriul senzor ultrasonic, înrolat dinamic prin topicul reținut parksync/v1/enroll/{id}, iar "
          "sosirea și plecarea șoferului sunt detectate prin același lanț radio–gateway–MQTT, în aproximativ 4 s de la mișcarea "
          "mașinii."),
    ("p", "Riscul gazdei este să își găsească locul ocupat la întoarcere. De aceea, fiecare șofer trebuie să plece cu o marjă "
          "calculată din punctualitatea lui dovedită:"),
    ("eq", [("B", ""), (" = ", "r"), ("m", ""), (" · ln(", "r"), ("p", ""), (" / ", "r"), ("ε", ""), (")", "r")], 2),
    ("p", "unde p este probabilitatea estimată de întârziere (Beta-Binomial), m întârzierea medie, iar ε riscul acceptat (3%). "
          "Într-o simulare cu 900 de șoferi, 350 de gazde și 8864 de cereri în 21 de zile, marja adaptivă a redus conflictele "
          "de la 2,5 la 1,5 la 1000 de rezervări față de o marjă fixă de 30 de minute (Fig. 4). Numerele absolute sunt mici "
          "(8 față de 13 conflicte), deci diferența are zgomot statistic. Prețurile sunt plafonate sub tariful public din zonă, "
          "de exemplu 8 lei/oră în zona I [10]; în Cluj există deja o aplicație comercială cu același model [11], așa că "
          "diferențiatorul nostru este verificarea prin senzor."),
    ("fig", "fig4_marja.png", "Conflicte la 1000 de rezervări pentru diferite politici de marjă (simulare, 21 de zile)."),

    ("h1", "Lecții învățate"),
    ("p", "Experimentul live a scos la iveală defecte care nu apăreau în simulare:"),
    ("bullets", [
        "Socket UDP „surd” pe Windows: după atac, ACK-urile trimise spre portul închis al atacatorului produc erori "
        "WSAECONNRESET, iar bucla asyncio implicită nu mai citește. Soluția: SelectorEventLoop pentru procesele UDP.",
        "Heartbeat-uri sincronizate: senzorii porniți simultan trimiteau rafale de 4000 de mesaje. Soluția: decalaj aleator "
        "și jitter de ±10%.",
        "Colaps de congestie: retrimiterea pe timer a mesajelor QoS 1 a îngropat backend-ul în duplicate după pana de broker "
        "(acuratețe 59%). Soluția: retrimitere doar la reconectare, cum cere specificația MQTT [6].",
        "Buclă infinită după miezul nopții simulat, din cauza unei erori de rotunjire în virgulă mobilă. Soluția: toleranță "
        "de 1 ms și un test de regresie.",
        "O eroare de fișier blocat de OneDrive a oprit toți cei 4000 de senzori. Soluția: buclele auxiliare tolerează erorile "
        "de I/O, iar lansatorul raportează procesele oprite.",
    ]),

    ("h1", "Limitări"),
    ("bullets", [
        "Ocuparea locurilor este simulată din profiluri orare pe zone, nu din date reale.",
        "Energia per ping și erorile de ecou sunt ipoteze; trebuie măsurate pe un prototip ESP32 cu JSN-SR04T.",
        "Rețeaua rulează pe un singur calculator: latențele măsoară stiva software, nu propagarea radio.",
        "Brokerul nu are TLS, QoS 2 sau persistență pe disc, iar cheia principală a senzorilor este una de demonstrație.",
        "Senzorul vede că un loc e ocupat, nu și ce mașină îl ocupă; recunoașterea numărului de înmatriculare ar închide "
        "această breșă în piața de locuri private.",
    ]),

    ("h1", "Concluzii"),
    ("p", "Răspunsul la întrebarea experimentală are două părți. Traficul radio poate fi redus de aproximativ 18 ori față de "
          "raportarea periodică (80 de mesaje pe zi, de câte 22 B), cu acuratețe de peste 99%, prin raportare la eveniment, "
          "heartbeat rar și un cadru binar. La ultrasonic însă, consumul e dominat de măsurare: pe baterie, în carosabil, un "
          "senzor ține aproximativ 3 ani, față de cel puțin 10 la magnetometru. Recomandarea noastră este montajul pe stâlp sau "
          "tavan, cu alimentare, unde ultrasonicul e ieftin și precis. Lanțul de comunicație rezistă la 20% pierderi, la atacuri "
          "radio și la căderea brokerului fără pierderi de date; punctul slab rămâne căderea gateway-ului, pe care un buffer "
          "local în senzor l-ar elimina."),
    ("p", "Pașii următori sunt un prototip real cu ESP32 și JSN-SR04T, pentru măsurarea energiei per ping, înlocuirea UDP cu "
          "LoRaWAN, TLS între gateway și broker și un model realist al legăturii cu un CubeSat. Codul sursă, datele și "
          "rapoartele experimentelor sunt publice: github.com/cibu-eduard-30122/parksync."),
]

REFERENCES = [
    "D. C. Shoup, „Cruising for parking,” Transport Policy, vol. 13, nr. 6, pp. 479–486, 2006.",
    "Primăria Cluj-Napoca, „CityParking Cluj – aplicație în premieră în România pentru identificarea locurilor de parcare "
    "cu senzori,” comunicat de presă, 13 nov. 2020. [Online]. Disponibil: primariaclujnapoca.ro",
    "OpenStreetMap contributors, date extrase prin Overpass API pentru Cluj-Napoca, nov. 2026. [Online]. Disponibil: "
    "openstreetmap.org",
    "T. Lin, H. Rivano și F. Le Mouël, „A survey of smart parking solutions,” IEEE Transactions on Intelligent "
    "Transportation Systems, vol. 18, nr. 12, pp. 3229–3253, dec. 2017.",
    "F. Al-Turjman și A. Malekloo, „Smart parking in IoT-enabled cities: A survey,” Sustainable Cities and Society, "
    "vol. 49, art. 101608, 2019.",
    "A. Banks și R. Gupta (ed.), „MQTT Version 3.1.1,” OASIS Standard, oct. 2014.",
    "H. Krawczyk, M. Bellare și R. Canetti, „HMAC: Keyed-hashing for message authentication,” RFC 2104, IETF, feb. 1997.",
    "R. Elz și R. Bush, „Serial number arithmetic,” RFC 1982, IETF, aug. 1996.",
    "California Polytechnic State University, „CubeSat Design Specification,” rev. 14.1, 2022.",
    "Primăria Cluj-Napoca, „Parcare cu tarifare orară în parkinguri,” 2026. [Online]. Disponibil: primariaclujnapoca.ro",
    "Cluj24.ro, „Doi tineri din Cluj vor să rezolve criza parcărilor cu o aplicație,” 4 aug. 2026. [Online]. "
    "Disponibil: cluj24.ro",
]

LANG = dict(abstract="Rezumat—", keywords="Cuvinte cheie—", references="Referințe", word_lang=1048, fig="fig",
            out="ParkSync_articol_IEEE")
