"""English text of the ParkSync paper (IEEE conference format, 5-6 pages). Block structure: see articol.py.

Numbers come from results/ (live_report_*.md, ultrasonic_report.md, market_experiments.csv) and from the code in
parksync_live/ (frame.py, gateway.py, sensors.py, market.py). LoRa airtime: Semtech formula [12], EU868 limits [13].
"""

TITLE = ("ParkSync: An Ultrasonic IoT Sensor Network for Parking Monitoring, "
         "Tolerant to Packet Loss, Infrastructure Failures and Radio Attacks")
AUTHORS = "Eduard-George Cibu, Alex Goga, Vlad Botanel, Mihnea Dobocan"
AFFIL = ["Faculty of Automation and Computer Science", "Technical University of Cluj-Napoca", "Cluj-Napoca, Romania"]

ABSTRACT = (
    "Searching for a free parking space in city centres generates extra traffic and wasted time. This paper presents "
    "ParkSync, a complete IoT system for Cluj-Napoca built around a single experimental question: how much can the radio "
    "traffic and the energy consumption of an ultrasonic parking sensor be reduced without making the map of free spaces "
    "less accurate, and how does the system behave under packet loss, infrastructure failures and radio attacks? The system "
    "comprises 4000 simulated ultrasonic sensors placed on the real parking lots from OpenStreetMap, an authenticated 22-byte "
    "binary radio frame with CRC-16 and HMAC, a gateway with acknowledgements, deduplication, replay protection and "
    "store-and-forward, an MQTT 3.1.1 broker written from scratch, a backend with REST and WebSocket APIs and a mobile "
    "application. Optimising the sensor shows that, for ultrasonic sensing, the measurement itself consumes 67–92% of the "
    "energy, not the radio; a fast confirmation of state changes cuts the p95 detection latency from 211 s to 87 s at "
    "almost no energy cost, and battery life reaches 3.0 years. In the live network, the map is 99.97% accurate in normal "
    "operation and 99.77% accurate at 20% radio loss, all 150 invalid frames are rejected, and after a broker or gateway "
    "failure the accuracy returns above 99.9% within 25 s. An airtime analysis shows that the event-driven traffic would fit "
    "the EU868 LoRaWAN duty cycle, while acknowledging every frame would not.")
KEYWORDS = ("Internet of Things, ultrasonic sensors, MQTT, store-and-forward, smart parking, fault tolerance, "
            "LoRaWAN, CubeSat")

BODY = [
    ("h1", "Introduction"),
    ("p", "In congested city centres, a significant share of traffic consists of drivers cruising for a free space, which "
          "means lost time, fuel and additional emissions [1]. Cluj-Napoca already has a precedent: the municipal CityParking "
          "Cluj application, launched in 2020, shows the state of 367 sensor-equipped spaces on 10 central streets [2]. Its "
          "data are not public, so we built a simulated network that nevertheless runs on a real network stack, on top of the "
          "OpenStreetMap parking inventory [3]: 887 parking lots, 577 of them public."),
    ("p", "The project follows the “CubeSat & IoT” theme of the course: data travel from the sensors, through nodes and a "
          "gateway, to a ground station, and some sources (large lots counted from imagery) arrive only during contact "
          "windows, as through a satellite relay. The course required ultrasonic sensors only; they are cheap but active, so "
          "every measurement costs energy. The contributions of this paper are:"),
    ("bullets", [
        "an authenticated 22-byte binary radio frame, almost seven times smaller than its JSON equivalent;",
        "a fault-tolerant gateway: acknowledgements, deduplication, replay protection and store-and-forward with "
        "coalescing;",
        "the optimisation of the ultrasonic sensor parameters for two mountings, with a fast-confirmation strategy;",
        "a live experiment with 4000 sensors and fault injection (loss, radio attack, broker and gateway failures), with "
        "comparable metrics, and an airtime budget for a LoRaWAN deployment;",
        "a mobile application and a marketplace for private spaces in which arrival and departure are detected by the "
        "space's own sensor.",
    ]),

    ("h1", "Related Work"),
    ("p", "Lin et al. [4] classify smart parking solutions by sensing technology (magnetometer, ultrasonic, infrared, "
          "camera), information collection and dissemination to drivers. Al-Turjman and Malekloo [5] analyse the design "
          "issues of parking systems in IoT-enabled cities: sensor technology, communication and energy. Street deployments "
          "often use in-ground magnetometers for their multi-year battery life; ultrasonic sensors are cheaper and precise, "
          "but must transmit a pulse periodically. Compared with these surveys, this paper quantifies the energy–latency–"
          "accuracy trade-off of ultrasonic sensing and tests the whole chain, from the radio frame to the application, under "
          "controlled faults. We use MQTT 3.1.1 [6] for transport, HMAC [7] for integrity, serial number arithmetic [8] for "
          "message ordering and the CubeSat format [9] for the satellite scenario."),

    ("h1", "System Architecture"),
    ("p", "Fig. 1 shows the architecture. Sensors send binary frames over UDP (standing in for the radio link) to a "
          "gateway, which validates, acknowledges and publishes them to the broker. The backend, the equivalent of the ground "
          "station, subscribes to the sensor topics, keeps the state of every space and serves it to the operator dashboard "
          "and to the application over REST and WebSocket. Besides this data plane there is a control plane: the backend "
          "enrols new sensors and sends commands through retained MQTT topics."),
    ("fig", "fig1_arhitectura.png", "ParkSync architecture: data plane (solid arrows) and control plane (dashed line)."),
    ("h2", "Radio Frame"),
    ("p", "Every reading travels in a 22-byte frame (Table I), compared with about 150 bytes for the same content in JSON. "
          "The frame type distinguishes a state change, a heartbeat and a boot message. The key of every node is derived "
          "from the master key and the node identifier, K = HMAC(Kmaster, id), so a compromised node does not expose the "
          "others; the gateway can recompute any node key, and the node receives it at manufacturing time. The gateway "
          "answers with an authenticated 11-byte acknowledgement: a type byte, the sensor identifier, the sequence number "
          "and a 4-byte MAC."),
    ("table", "Fields of the radio frame (22 B)", ["Field", "Bytes", "Type and unit"], [
        ["Version + type", "1", "change / heartbeat / boot"],
        ["sensor_id", "4", "unsigned integer"],
        ["seq", "2", "sequence number, modulo 2¹⁶"],
        ["Flags", "1", "occupied, low battery, obstructed"],
        ["Battery", "2", "voltage, mV"],
        ["Distance", "2", "cm (0xFFFF = no echo)"],
        ["Timestamp", "4", "ms, node clock"],
        ["CRC-16/CCITT", "2", "transmission error detection"],
        ["HMAC-SHA256", "4", "authentication, truncated to 4 B"],
    ], [3, 1.2, 4.5]),
    ("h2", "Gateway"),
    ("p", "The gateway checks a frame in order of cost: length, CRC, presence of the sensor in the registry, then the MAC. "
          "Only valid frames receive an acknowledgement; the sensor retransmits at most three times, with an initial "
          "timeout of 250 ms doubled at every attempt. Duplicates (lost acknowledgement) are acknowledged but not republished, "
          "and old frames replayed by an attacker are blocked by comparing sequence numbers with 16-bit serial number "
          "arithmetic [8]. When the broker does not respond, the gateway keeps the messages in a buffer and deletes a message "
          "only after the broker's PUBACK. We compared two policies: FIFO, which keeps every message, and coalescing, which "
          "keeps only the latest state of each sensor."),
    ("h2", "Broker, Topics and Backend"),
    ("p", "The MQTT 3.1.1 broker is written from scratch on asyncio: QoS 0 and 1, retained messages, wildcards, keep-alive, "
          "Last Will, persistent sessions and authentication. Compatibility was verified with the standard paho-mqtt client, "
          "so it can be replaced by Mosquitto. Table II lists the topic tree. Because space states are retained, a restarted "
          "backend rebuilds the whole map from the broker in one subscription to parksync/v1/#. The backend computes the "
          "latency of every message, detects silent or obstructed sensors and raises alerts on the dashboard. The gateway "
          "announces its state through its Last Will, so a gateway failure appears immediately as an alert."),
    ("table", "MQTT topics (all under parksync/v1/)", ["Topic", "Publisher", "QoS", "Retained"], [
        ["spot/{lot}/{n}", "gateway", "1", "yes"],
        ["lot/{lot}/count", "barriers, CubeSat", "1", "yes"],
        ["gateway/{gw}/status", "gateway (Last Will)", "1", "yes"],
        ["gateway/{gw}/stats", "gateway", "0", "no"],
        ["enroll/{sensor}", "backend", "1", "yes"],
    ], [3.0, 2.6, 0.9, 1.4]),

    ("h1", "The Ultrasonic Sensor"),
    ("p", "Unlike a magnetometer, which wakes up by itself when the field changes, an ultrasonic sensor has to measure "
          "periodically. The daily energy of a node is"),
    ("eq", [("E", ""), (" = ", "r"), ("N", ""), ("ping", "sub"), (" · ", "r"), ("E", ""), ("ping", "sub"), (" + ", "r"),
            ("N", ""), ("tx", "sub"), (" · ", "r"), ("E", ""), ("tx", "sub"), (" + ", "r"), ("E", ""), ("sleep", "sub")], 1),
    ("p", "where Nping and Ntx are the daily numbers of measurements and transmissions. We assumed 15 mJ per measurement, a "
          "sleep energy of 2.9 J/day and echo errors of 1% (false occupied) and 2% (missed car), plus pedestrians and cars "
          "passing over the sensor. The state changes only after K consecutive readings that contradict it. Our variant, "
          "“fast confirmation”, takes the K−1 additional readings at a short interval g instead of waiting for the full "
          "period. We evaluated 63 configurations on 90 spaces over 24 simulated hours, for two mountings: in the road "
          "surface, on battery, and on a pole or ceiling, mains-powered (Table III, Fig. 2)."),
    ("table", "Selected ultrasonic sensor configurations", ["Variant", "Accuracy", "p95", "Energy", "Lifetime"], [
        ["Road: ping 60 s, K=3, g=10 s", "99.08%", "87 s", "34 J/day", "3.0 years"],
        ["Pole: ping 10 s, K=3, g=10 s", "99.53%", "33 s", "141 J/day", "powered"],
        ["No fast confirmation (ping 60 s)", "97.51%", "211 s", "33 J/day", "3.1 years"],
        ["Magnetometer (reference)", "99.64%", "20 s", "10 J/day", "≥ 10 years"],
    ], [2.4, 1.55, 1.1, 1.45, 1.65]),
    ("fig", "fig2_energie_latenta.png", "Battery life versus detection latency for the 63 ultrasonic configurations."),
    ("p", "Two results matter. First, for ultrasonic sensing the measurement consumes 67% of the energy on battery and 92% "
          "in the powered mounting, so reducing radio traffic is no longer the main lever. Second, fast confirmation cuts the "
          "p95 latency from 211 s to 87 s at almost no energy cost, under a condition found by the optimisation: the window "
          "(K−1)·g must be longer than a pedestrian or a car passing over the sensor, about 20 s. With g = 5 s, false "
          "detections increase more than forty-fold. A sensor covered by snow or dirt is recognised after K readings below "
          "5 cm and reported with the “obstructed” flag, and its space is removed from the count."),

    ("h1", "Experimental Methodology"),
    ("p", "All processes run on a single laptop (Windows) and communicate over the local network: 4000 nodes (3571 on poles, "
          "429 in the road surface), one gateway, the broker and the backend, with simulated time accelerated 60 times. "
          "Heartbeats are sent every 20 minutes with ±10% jitter. Every run goes through the same phases: (1) normal "
          "operation; (2) a radio attack with 200 frames: 50 with a forged MAC, 50 from unenrolled nodes, 50 corrupted and "
          "50 replayed; (3) the broker is stopped for 15 s; (4) the gateway is stopped for 10 s. We repeated the experiment "
          "with 2% and 20% loss on the radio link and with both buffer policies."),
    ("p", "Map accuracy is the fraction of sensors for which the backend shows the same state as the sensor, measured "
          "instantaneously (it includes messages still in transit, so 100% is not reached even in normal operation). "
          "Latency is the time from measurement to reception in the backend. We also report the acknowledgement rate, the "
          "maximum gateway buffer size and the estimated lifetime of the road-surface sensors."),

    ("h1", "Results"),
    ("h2", "Accuracy and Recovery"),
    ("table", "Map accuracy in the live experiment", ["Phase", "Coal. 2%", "Coal. 20%", "FIFO 2%"], [
        ["Normal", "99.97%", "99.77%", "99.92%"],
        ["Radio attack", "100.00%", "99.82%", "99.80%"],
        ["Broker down (15 s)", "91.95%", "91.67%", "91.82%"],
        ["Broker restarted (20 s)", "99.95%", "99.92%", "99.90%"],
        ["Gateway down (10 s)", "94.12%", "94.29%", "94.27%"],
        ["After one heartbeat", "99.95%", "99.87%", "99.97%"],
        ["p95 latency, normal", "2 ms", "314 ms", "10 ms"],
        ["Acknowledged messages", "94.3%", "92.4%", "94.2%"],
        ["Max. buffer (messages)", "3989", "3994", "4745"],
        ["Lifetime (road surface)", "2.8 years", "2.5 years", "2.8 years"],
    ], [3.2, 1.4, 1.5, 1.4]),
    ("fig", "fig3_live.png", "Map accuracy in every phase for the three runs (shaded areas: injected faults)."),
    ("p", "In normal operation the map is 99.97% accurate, with latencies of a few milliseconds because the network is local "
          "(Table IV, Fig. 3). At 20% radio loss the accuracy stays at 99.77%, but the p95 latency rises to 314 ms, the "
          "duration of one retransmission, and the lifetime of the road-surface sensors drops from 2.8 to 2.5 years because "
          "of the extra attempts."),
    ("p", "While the broker was stopped, the accuracy fell to about 92% because changes no longer reached the backend, but "
          "the gateway kept almost 4000 messages in its buffer and no message was lost. After the restart the backlog was "
          "delivered (p95 of 8.4 s in the run with 20% loss) and the accuracy returned to 99.9% within 20 s. A gateway "
          "failure is more serious: the sensors do not store messages locally, so changes made during the 10 s are lost after "
          "three retransmissions, and the map is repaired only at the next heartbeat, after about 25 s."),
    ("p", "The comparison of buffer policies gave a smaller effect than the simulation predicted: coalescing keeps about 15% "
          "fewer messages in the buffer, with the same accuracy after recovery, because on a local network the backlog drains "
          "in under a second. The advantage would matter on a slow or intermittent link. For the CubeSat-like relay, the "
          "simulation shows the other limit: with one pass every 95 minutes, per-space accuracy falls to 84.9%, so the "
          "satellite relay suits aggregates (the number of cars in a large lot), not the live state of every space."),
    ("h2", "Security"),
    ("p", "The radio attack did not get through (Table V). Every invalid frame was rejected before any acknowledgement, and the "
          "replayed frames were acknowledged, which "
          "stops honest retransmissions, but never republished. With a 4-byte MAC, a blind forgery succeeds with probability "
          "2⁻³² per attempt; the sequence number prevents the reuse of a captured authentic frame."),
    ("table", "Radio attack: 200 injected frames", ["Attack", "Frames", "Stopped at", "Outcome"], [
        ["Corrupted", "50", "CRC", "rejected, no ACK"],
        ["Unenrolled node", "50", "registry", "rejected, no ACK"],
        ["Forged MAC", "50", "HMAC", "rejected, no ACK"],
        ["Replayed frames", "50", "seq. number", "ACK, not published"],
    ], [2.4, 1.35, 1.6, 2.5]),
    ("h2", "Traffic and a LoRaWAN Airtime Budget"),
    ("p", "Data volume remains small: a road-surface sensor sends about 80 messages per day (changes plus a heartbeat every "
          "20 minutes), less than 2 kB per day, compared with 1440 messages for periodic reporting every 60 s, an 18-fold "
          "reduction. Since the next step is to replace UDP with LoRaWAN, we computed the time on air of our frames with "
          "the Semtech formula [12] (125 kHz, coding rate 4/5, 13 bytes of LoRaWAN overhead) and compared it with the EU868 "
          "duty-cycle limits [13] (Table VI)."),
    ("table", "LoRa time on air and daily duty cycle per node", ["", "SF7", "SF9", "SF12"], [
        ["Uplink, 22 B frame", "77 ms", "247 ms", "1.81 s"],
        ["Same content as JSON", "267 ms", "841 ms", "too large"],
        ["Event-driven, 80/day", "0.007%", "0.023%", "0.17%"],
        ["Periodic, 1440/day", "0.13%", "0.41%", "3.0%"],
        ["ACK of every frame, gateway", "22.9%", "76%", ">100%"],
    ], [3.3, 1.3, 1.3, 1.3]),
    ("p", "The binary frame matters more here than on IP: a 150-byte JSON message does not fit at all in the 51-byte "
          "maximum payload of the slowest EU868 data rates [13]. Event-driven reporting stays far below the 1% uplink limit "
          "even at SF12, whereas periodic reporting would break it at SF12. The real constraint is the downlink: acknowledging "
          "every frame of 4000 sensors would occupy a single gateway for 22.9% of the day at SF7, more than the 10% allowed "
          "even on the most permissive sub-band. A LoRaWAN version of ParkSync should therefore acknowledge only state "
          "changes, rely on heartbeats for the rest, and use several gateways."),

    ("h1", "Application and Private Spaces"),
    ("p", "The mobile application (React Native, Expo) shows the public lots live on a map, searches destinations in the "
          "OpenStreetMap inventory and recommends options by a generalised cost: walking time, price and the probability of "
          "finding a space (Fig. 4). On top of the public lots we added a marketplace for private spaces: hosts rent out their "
          "space during the hours they do not use it. Every private space has its own ultrasonic sensor, enrolled dynamically "
          "through the retained topic parksync/v1/enroll/{id}, and the driver's arrival and departure are detected through "
          "the same radio–gateway–MQTT chain, about 4 s after the car moves."),
    ("fig", "fig5_app.png", "The application (Romanian interface): live map with free spaces, a private space with its own "
                            "sensor, and booking once or by subscription."),
    ("p", "Hosts can add up to eight photos of their space. The phone resizes each photo to at most 1600 px and re-encodes "
          "it as JPEG before upload; the server accepts only JPEG, rejects images whose shorter side is under 320 px or that exceed 2.5 MB, and rewrites "
          "the file segment by segment, keeping the image data and dropping the metadata segments (EXIF, comments), so the "
          "GPS position and the device model of the host never reach other users. Photos are served with immutable cache "
          "headers, since a changed photo receives a new key."),
    ("p", "The host's risk is to find the space occupied on returning. Every driver must therefore leave with a margin "
          "computed from their proven punctuality:"),
    ("eq", [("B", ""), (" = ", "r"), ("m", ""), (" · ln(", "r"), ("p", ""), (" / ", "r"), ("ε", ""), (")", "r")], 2),
    ("p", "where p is the estimated probability of being late (Beta-Binomial), m the mean delay and ε the accepted risk "
          "(3%). In a simulation with 900 drivers, 350 hosts and 8864 requests over 21 days (Fig. 5), the adaptive margin "
          "reduced conflicts from 2.5 to 1.5 per 1000 bookings compared with a fixed 30-minute margin, but it also kept "
          "drivers away for 36 minutes on average instead of 30. Fixed and adaptive margins lie on almost the same trade-off "
          "curve: at a 1% risk, the adaptive margin matches a fixed 60-minute margin (0.39 conflicts per 1000 bookings) with "
          "a two-minute shorter average. Its benefit is fairness, since punctual drivers get short margins, rather than fewer "
          "conflicts; the absolute numbers are also small (8 versus 13 conflicts). Prices are capped below the public tariff "
          "in the area, for example 8 lei/hour in zone I [10]; a commercial application with the same model already exists in "
          "Cluj [11], so our differentiator is sensor verification."),
    ("fig", "fig4_marja.png", "Conflicts per 1000 bookings for different margin policies (simulation, 21 days)."),

    ("h1", "Lessons Learned"),
    ("p", "The live experiment revealed defects that did not appear in simulation:"),
    ("bullets", [
        "A “deaf” UDP socket on Windows: after the attack, acknowledgements sent to the attacker's closed port produce "
        "WSAECONNRESET errors and the default asyncio event loop stops reading. Fix: SelectorEventLoop for the UDP processes.",
        "Synchronised heartbeats: sensors started together sent bursts of 4000 messages. Fix: random offset and ±10% jitter.",
        "Congestion collapse: timer-based retransmission of QoS 1 messages buried the backend in duplicates after the broker "
        "outage (59% accuracy). Fix: retransmit only on reconnection, as the MQTT specification requires [6].",
        "An infinite loop after simulated midnight, caused by a floating-point rounding error. Fix: a 1 ms tolerance and a "
        "regression test.",
        "A file locked by OneDrive stopped all 4000 sensors. Fix: auxiliary loops tolerate I/O errors and the launcher "
        "reports stopped processes.",
    ]),

    ("h1", "Limitations"),
    ("bullets", [
        "Space occupancy is simulated from hourly profiles per area, not taken from real data.",
        "The energy per ping and the echo errors are assumptions; they must be measured on an ESP32 prototype with a "
        "JSN-SR04T sensor.",
        "The network runs on a single computer: latencies measure the software stack, not radio propagation, and the "
        "LoRaWAN figures are computed, not measured.",
        "The broker has no TLS, QoS 2 or disk persistence, and the master key of the sensors is a demonstration key.",
        "The sensor sees that a space is occupied, not which car occupies it; licence plate recognition would close this "
        "gap in the private marketplace.",
    ]),

    ("h1", "Conclusions"),
    ("p", "The answer to the experimental question has two parts. Radio traffic can be reduced about 18 times compared with "
          "periodic reporting (80 messages of 22 bytes per day), with accuracy above 99%, through event-driven reporting, "
          "rare heartbeats and a binary frame; the same choices keep a future LoRaWAN uplink far below its duty-cycle limit. "
          "For ultrasonic sensing, however, consumption is dominated by the measurement: on battery, in the road surface, a "
          "sensor lasts about 3 years, compared with at least 10 for a magnetometer. We therefore recommend pole or ceiling "
          "mounting with mains power, where ultrasonic sensing is cheap and precise. The communication chain withstands 20% "
          "loss, radio attacks and a broker failure without data loss; its weak point is a gateway failure, which a local "
          "buffer in the sensor would remove."),
    ("p", "Next steps are a real prototype with an ESP32 and a JSN-SR04T to measure the energy per ping, LoRaWAN instead of "
          "UDP with acknowledgements limited to state changes, TLS between the gateway and the broker, and a realistic model "
          "of the CubeSat link. The source code, data and experiment reports are public: "
          "github.com/cibu-eduard-30122/parksync."),
]

REFERENCES = [
    "D. C. Shoup, “Cruising for parking,” Transport Policy, vol. 13, no. 6, pp. 479–486, 2006.",
    "Cluj-Napoca City Hall, “CityParking Cluj – a first application in Romania for finding parking spaces with sensors,” "
    "press release, Nov. 13, 2020. [Online]. Available: primariaclujnapoca.ro",
    "OpenStreetMap contributors, data extracted with the Overpass API for Cluj-Napoca, Nov. 2026. [Online]. Available: "
    "openstreetmap.org",
    "T. Lin, H. Rivano, and F. Le Mouël, “A survey of smart parking solutions,” IEEE Transactions on Intelligent "
    "Transportation Systems, vol. 18, no. 12, pp. 3229–3253, Dec. 2017.",
    "F. Al-Turjman and A. Malekloo, “Smart parking in IoT-enabled cities: A survey,” Sustainable Cities and Society, "
    "vol. 49, art. 101608, 2019.",
    "A. Banks and R. Gupta, Eds., “MQTT Version 3.1.1,” OASIS Standard, Oct. 2014.",
    "H. Krawczyk, M. Bellare, and R. Canetti, “HMAC: Keyed-hashing for message authentication,” RFC 2104, IETF, Feb. 1997.",
    "R. Elz and R. Bush, “Serial number arithmetic,” RFC 1982, IETF, Aug. 1996.",
    "California Polytechnic State University, “CubeSat Design Specification,” rev. 14.1, 2022.",
    "Cluj-Napoca City Hall, “Hourly parking fees in car parks,” 2026. [Online]. Available: primariaclujnapoca.ro",
    "Cluj24.ro, “Two young people from Cluj want to solve the parking crisis with an app,” Aug. 4, 2026. [Online]. "
    "Available: cluj24.ro",
    "Semtech Corporation, “SX1272/3/6/7/8: LoRa modem designer's guide,” Application Note AN1200.13, rev. 1, Jul. 2013.",
    "LoRa Alliance, “RP002-1.0.4 LoRaWAN Regional Parameters,” Technical Committee, 2022.",
]

LANG = dict(abstract="Abstract—", keywords="Keywords—", references="References", word_lang=1033, fig="fig/en",
            out="ParkSync_article_IEEE_en")
