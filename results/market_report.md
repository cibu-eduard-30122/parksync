# ParkSync Market - simulare cu conturi de utilizatori

350 gazde, 900 șoferi, 8864 cereri de parcare în 21 zile, în Cluj-Napoca.
Aceeași lume pentru toate politicile. Un *conflict* = proprietarul se întoarce și își găsește locul ocupat.
Rulat în 100 s cu exact codul din backend (`market.py`, `matching.py`, `trust.py`).

## Marjă fixă sau adaptivă?

| Politica de marjă | Rezervări | Cereri potrivite | Conflicte | Conflicte / 1000 rezervări | Marjă medie (min) | Ore împrumutate | Mers pe jos (min) |
|---|---|---|---|---|---|---|---|
| fixă 0 min | 5380 | 60.7% | 62 | 11.5 | 0 | 10417 | 4.8 |
| fixă 15 min | 5298 | 59.8% | 24 | 4.5 | 15 | 10197 | 4.8 |
| fixă 30 min | 5239 | 59.1% | 12 | 2.3 | 30 | 9992 | 4.8 |
| fixă 60 min | 5089 | 57.4% | 1 | 0.2 | 60 | 9642 | 4.9 |
| adaptivă, risc 3% | 5211 | 58.8% | 4 | 0.8 | 36 | 9927 | 4.9 |
| adaptivă, risc 1% | 5104 | 57.6% | 1 | 0.2 | 58 | 9691 | 4.9 |

## Ce a învățat sistemul despre șoferi (politica adaptivă, risc 3%)

Punctualitatea reală a fiecărui șofer e ascunsă; sistemul vede doar plecările. Șoferi cu cel puțin 3 rezervări:

| Clasa ascunsă | Șoferi | Scor mediu la final | Marjă medie la final | Marja medie pe săptămâni (min) |
|---|---|---|---|---|
| punctual | 608 | 73 | 28 min | 37.3 → 33.1 → 29.6 |
| mediu | 180 | 68 | 40 min | 39.0 → 38.9 → 38.3 |
| cronic | 59 | 51 | 86 min | 47.6 → 64.7 → 74.0 |

## Concluzii

- Față de marja fixă de 30 min, cea adaptivă (risc 3%) are 0.8 conflicte la 1000 de rezervări
  față de 2.3, cu 5211 rezervări față de 5239.
- Marja se mută de la cine nu are nevoie de ea la cine are: scade săptămânal pentru șoferii punctuali și crește
  pentru cei care întârzie des, fără ca cineva să le eticheteze manual.
- Limite: punctualitatea șoferilor, întoarcerile gazdelor și cererea sunt ipoteze; nu există date reale de utilizare.
