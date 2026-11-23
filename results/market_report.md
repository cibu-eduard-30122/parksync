# ParkSync Market - simulare cu conturi de utilizatori

350 gazde, 900 șoferi, 8864 cereri de parcare în 21 zile, în Cluj-Napoca.
Aceeași lume pentru toate politicile. Un *conflict* = proprietarul se întoarce și își găsește locul ocupat.
Rulat în 126 s cu exact codul din backend (`market.py`, `matching.py`, `trust.py`).

## Marjă fixă sau adaptivă?

| Politica de marjă | Rezervări | Cereri potrivite | Conflicte | Conflicte / 1000 rezervări | Marjă medie (min) | Ore împrumutate | Mers pe jos (min) |
|---|---|---|---|---|---|---|---|
| fixă 0 min | 5412 | 61.1% | 57 | 10.5 | 0 | 10434 | 4.9 |
| fixă 15 min | 5334 | 60.2% | 24 | 4.5 | 15 | 10252 | 4.9 |
| fixă 30 min | 5266 | 59.4% | 13 | 2.5 | 30 | 10054 | 5.0 |
| fixă 60 min | 5112 | 57.7% | 2 | 0.4 | 60 | 9665 | 5.0 |
| adaptivă, risc 3% | 5246 | 59.2% | 8 | 1.5 | 36 | 9999 | 5.0 |
| adaptivă, risc 1% | 5124 | 57.8% | 2 | 0.4 | 58 | 9705 | 5.0 |

## Ce a învățat sistemul despre șoferi (politica adaptivă, risc 3%)

Punctualitatea reală a fiecărui șofer e ascunsă; sistemul vede doar plecările. Șoferi cu cel puțin 3 rezervări:

| Clasa ascunsă | Șoferi | Scor mediu la final | Marjă medie la final | Marja medie pe săptămâni (min) |
|---|---|---|---|---|
| punctual | 613 | 73 | 28 min | 37.3 → 33.0 → 29.6 |
| mediu | 181 | 68 | 40 min | 39.0 → 39.5 → 38.0 |
| cronic | 61 | 50 | 87 min | 47.7 → 65.5 → 76.8 |

## Concluzii

- Față de marja fixă de 30 min, cea adaptivă (risc 3%) are 1.5 conflicte la 1000 de rezervări
  față de 2.5, cu 5246 rezervări față de 5266.
- Marja se mută de la cine nu are nevoie de ea la cine are: scade săptămânal pentru șoferii punctuali și crește
  pentru cei care întârzie des, fără ca cineva să le eticheteze manual.
- Limite: punctualitatea șoferilor, întoarcerile gazdelor și cererea sunt ipoteze; nu există date reale de utilizare.
