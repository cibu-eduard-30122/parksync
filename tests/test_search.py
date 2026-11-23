"""Teste pentru căutarea de destinații: nume parțiale, prescurtări, greșeli de tastare, adrese cu număr."""
from parksync_live.search import PlaceSearch, edit_distance, norm, tokens

PLACES = [
    {"n": "Cămin 1F", "k": "cămin studențesc", "i": 0.8, "lat": 46.7570, "lon": 23.5930, "s": "Strada Observatorului 34"},
    {"n": "Căminul 2F", "k": "cămin studențesc", "i": 0.8, "lat": 46.7572, "lon": 23.5935},
    {"n": "Facultatea de Științe Economice și Gestiunea Afacerilor", "k": "universitate", "i": 0.9, "lat": 46.7735, "lon": 23.6206,
     "a": ["FSEGA"]},
    {"n": "Spitalul Clinic de Urgență pentru Copii", "k": "spital", "i": 0.9, "lat": 46.7650, "lon": 23.5800},
    {"n": "Piața Unirii", "k": "piață", "i": 0.8, "lat": 46.7694, "lon": 23.5899},
    {"n": "Iulius Mall", "k": "mall", "i": 0.95, "lat": 46.7716, "lon": 23.6258},
    {"n": "Farmacia Unirii", "k": "farmacie", "i": 0.55, "lat": 46.7700, "lon": 23.5905},
    {"n": "Lidl", "k": "supermarket", "i": 0.65, "lat": 46.7560, "lon": 23.5500},      # Mănăștur
    {"n": "Lidl", "k": "supermarket", "i": 0.65, "lat": 46.7800, "lon": 23.6150},      # Mărăști
    {"n": "3G", "k": "cămin studențesc", "i": 0.8, "lat": 46.7575, "lon": 23.5940, "a": ["Cămin 3G"]},   # nume scurt, ca în OSM
    {"n": "T4", "k": "cămin studențesc", "i": 0.8, "lat": 46.7800, "lon": 23.6160},
    {"n": "BTarena", "k": "sport", "i": 0.6, "lat": 46.7680, "lon": 23.5720},
    {"n": "Cluj Napoca", "k": "gară", "i": 0.9, "lat": 46.7850, "lon": 23.5860},
    {"n": "Gara Mică", "k": "stație de autobuz", "i": 0.5, "lat": 46.7845, "lon": 23.5880},
]
STREETS = [
    {"n": "Strada Observatorului", "lat": 46.7560, "lon": 23.5900, "seg": 9},
    {"n": "Calea Dorobanților", "lat": 46.7720, "lon": 23.6050, "seg": 12},
    {"n": "Bulevardul 21 Decembrie 1989", "lat": 46.7730, "lon": 23.6000, "seg": 10},
    {"n": "Strada Memorandumului", "lat": 46.7690, "lon": 23.5860, "seg": 4},
]
ADDR = {"strada observatorului": [["32", 46.7566, 23.5921], ["34", 46.7570, 23.5930], ["36A", 46.7574, 23.5938]],
        "calea dorobantilor": [["14", 46.7712, 23.5990]]}
S = PlaceSearch(PLACES, STREETS, ADDR)


def top(q, **kw):
    r = S.search(q, **kw)
    return r[0]["name"] if r else None


def test_normalization_and_abbreviations():
    assert norm("Piața Mărăști — Știință") == "piata marasti stiinta"
    assert tokens("str. Observatorului nr. 34") == ["strada", "observatorului", "34"]
    assert tokens("B-dul 21 Decembrie") == ["bulevardul", "dul", "21", "decembrie"] or tokens("bd 21 decembrie") == ["bulevardul", "21", "decembrie"]
    assert edit_distance("obsevatorului", "observatorului", 2) == 1 and edit_distance("abc", "xyz", 1) == 2


def test_partial_names_without_diacritics_any_order():
    assert top("camin 1f") == "Cămin 1F"                      # cazul raportat
    assert top("caminul 1f") == "Cămin 1F"                    # articulat în interogare, nearticulat în nume
    assert top("camin 2f") == "Căminul 2F"                    # și invers
    assert top("unirii piata") == "Piața Unirii"
    assert top("spital copii") == "Spitalul Clinic de Urgență pentru Copii"
    assert top("fsega") == "Facultatea de Științe Economice și Gestiunea Afacerilor"     # nume alternativ
    assert top("iul") == "Iulius Mall"                        # în curs de tastare


def test_typos_are_tolerated():
    assert top("obsevatorului") == "Strada Observatorului"
    assert top("dorobantlor") == "Calea Dorobanților"
    assert top("memorandmului") == "Strada Memorandumului"
    assert S.search("xyzqw") == []


def test_streets_and_house_numbers():
    assert top("str observatorului") == "Strada Observatorului"
    r = S.search("observatorului 34")[0]
    assert r["name"] == "Strada Observatorului 34" and r["type"] == "address" and (r["lat"], r["lon"]) == (46.7570, 23.5930)
    assert S.search("str. Observatorului nr. 36a")[0]["name"] == "Strada Observatorului 36A"
    near = S.search("observatorului 33")[0]                     # numărul lipsește: cel mai apropiat, marcat ca atare
    assert near["type"] == "address" and "cel mai apropiat" in near["sub"]
    far = S.search("observatorului 200")[0]                     # prea departe de orice număr cunoscut: rămâne strada
    assert far["type"] == "street" and far["name"] == "Strada Observatorului"
    assert top("bd 21 decembrie") == "Bulevardul 21 Decembrie 1989"


def test_ranking_prefers_important_and_nearby():
    assert top("unirii") == "Piața Unirii"                      # piața înaintea farmaciei cu același cuvânt
    names = [x["name"] for x in S.search("unirii")]
    assert names[:2] == ["Piața Unirii", "Farmacia Unirii"]
    west = S.search("lidl", lat=46.7560, lon=23.5510)             # același nume în două cartiere: întâi cel de lângă tine
    east = S.search("lidl", lat=46.7800, lon=23.6140)
    assert west[0]["sub"].endswith("Mănăștur") and east[0]["sub"].endswith("Mărăști") and west[0]["dist_m"] < 200
    assert len(west) == 2


def test_kind_neighbourhood_and_street_are_searchable():
    assert top("camin 3g") == "Cămin 3G"                       # în OSM se numește doar „3G”: felul locului completează
    assert top("camin t4") == "Cămin studențesc T4"            # fără nume alternativ: afișăm felul + numele
    assert top("gara") == "Cluj Napoca"                        # gara adevărată înaintea stației „Gara Mică”
    assert top("lidl marasti").startswith("Lidl") and S.search("lidl marasti")[0]["sub"].endswith("Mărăști")
    assert top("camin observatorului") == "Cămin 1F"           # după strada din adresă
    assert top("bt arena") == "BTarena" and top("btarena") == "BTarena"


def test_empty_query_suggests_known_places_nearby():
    r = S.search("", lat=46.7694, lon=23.5899)
    assert r and r[0]["name"] == "Piața Unirii" and all("dist_m" in x for x in r)
    assert S.search("   ") == S.search("")
