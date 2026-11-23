"""Construiește indexul de căutare al Clujului din OpenStreetMap: străzi, adrese (număr pe stradă) și tot ce are nume
(facultăți, cămine, magazine, clinici, firme, stații, cartiere...). Căutarea rulează apoi local, fără servicii externe.

Ieșire: data/search_index.json  {"places": [...], "streets": [...], "addresses": {stradă normalizată: [[nr, lat, lon], ...]}}
Rulare: python scripts/fetch_search_index.py   (durează 1-3 minute; Overpass poate cere câteva reîncercări)
        python scripts/fetch_search_index.py --offline   (reface indexul din ultima descărcare)
"""
import json, pathlib, sys, time, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from parksync_live.search import norm  # noqa: E402

OUT = ROOT / "data" / "search_index.json"
QUERY = """
[out:json][timeout:240];
area["name"="Cluj-Napoca"]["boundary"="administrative"]->.c;
(
  way["highway"]["name"](area.c);
  nwr["name"]["amenity"](area.c);
  nwr["name"]["shop"](area.c);
  nwr["name"]["tourism"](area.c);
  nwr["name"]["leisure"](area.c);
  nwr["name"]["office"](area.c);
  nwr["name"]["building"](area.c);
  nwr["name"]["healthcare"](area.c);
  nwr["name"]["craft"](area.c);
  nwr["name"]["historic"](area.c);
  nwr["name"]["railway"~"station|halt|tram_stop"](area.c);
  node["name"]["highway"="bus_stop"](area.c);
  nwr["name"]["place"~"suburb|neighbourhood|quarter|square|locality"](area.c);
  nwr["name"]["landuse"](area.c);
  nwr["addr:housenumber"]["addr:street"](area.c);
);
out center tags;
"""
MIRRORS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter",
           "https://overpass.private.coffee/api/interpreter"]

# (cheie, valoare sau None) -> (eticheta afișată, importanța 0..1). Prima potrivire câștigă.
KINDS = [
    ("place", None, "cartier", 0.95), ("amenity", "university", "universitate", 0.9), ("amenity", "college", "facultate", 0.85),
    ("building", "university", "clădire universitară", 0.8), ("building", "dormitory", "cămin studențesc", 0.8),
    ("amenity", "hospital", "spital", 0.9), ("shop", "mall", "mall", 0.95), ("railway", "station", "gară", 0.9),
    ("railway", "halt", "haltă", 0.6), ("railway", "tram_stop", "stație de tramvai", 0.5),
    ("amenity", "bus_station", "autogară", 0.85), ("aeroway", None, "aeroport", 0.9), ("leisure", "stadium", "stadion", 0.85),
    ("amenity", "townhall", "primărie", 0.85), ("amenity", "courthouse", "tribunal", 0.8), ("amenity", "police", "poliție", 0.7),
    ("amenity", "theatre", "teatru", 0.8), ("amenity", "cinema", "cinema", 0.75), ("tourism", "museum", "muzeu", 0.75),
    ("leisure", "park", "parc", 0.8), ("amenity", "marketplace", "piață", 0.8), ("amenity", "school", "școală", 0.65),
    ("amenity", "kindergarten", "grădiniță", 0.55), ("amenity", "clinic", "clinică", 0.65), ("amenity", "doctors", "cabinet medical", 0.55),
    ("amenity", "dentist", "stomatologie", 0.5), ("amenity", "pharmacy", "farmacie", 0.55), ("healthcare", None, "sănătate", 0.55),
    ("amenity", "place_of_worship", "biserică", 0.6), ("tourism", "hotel", "hotel", 0.65), ("tourism", "guest_house", "pensiune", 0.5),
    ("tourism", "hostel", "hostel", 0.5), ("tourism", "attraction", "atracție", 0.7), ("historic", None, "monument", 0.6),
    ("amenity", "restaurant", "restaurant", 0.55), ("amenity", "cafe", "cafenea", 0.55), ("amenity", "fast_food", "fast-food", 0.5),
    ("amenity", "bar", "bar", 0.5), ("amenity", "pub", "pub", 0.5), ("amenity", "bank", "bancă", 0.55), ("amenity", "fuel", "benzinărie", 0.6),
    ("amenity", "post_office", "poștă", 0.6), ("amenity", "library", "bibliotecă", 0.65), ("amenity", "parking", "parcare", 0.5),
    ("shop", "supermarket", "supermarket", 0.65), ("shop", None, "magazin", 0.45), ("leisure", "sports_centre", "sport", 0.6),
    ("leisure", "fitness_centre", "sală de fitness", 0.55), ("leisure", None, "agrement", 0.45), ("office", None, "birouri", 0.55),
    ("highway", "bus_stop", "stație de autobuz", 0.5), ("craft", None, "atelier", 0.4), ("tourism", None, "turism", 0.45),
    ("amenity", None, "loc public", 0.45), ("landuse", None, "zonă", 0.5), ("building", None, "clădire", 0.5),
]


def kind_of(t):
    for key, val, label, imp in KINDS:
        if key in t and (val is None or t[key] == val):
            return label, imp
    return "loc", 0.4


def fetch():
    for attempt in range(3):
        for url in MIRRORS:
            try:
                req = urllib.request.Request(url, data=urllib.parse.urlencode({"data": QUERY}).encode(),
                                             headers={"User-Agent": "ParkSync-student-project/0.3"})
                return json.load(urllib.request.urlopen(req, timeout=300))["elements"]
            except Exception as e:
                print("fail", url, e, file=sys.stderr)
        time.sleep(15)
    sys.exit("Overpass indisponibil; încearcă din nou mai târziu.")


def main():
    raw = ROOT / "data" / "osm_search_raw.json"       # păstrat local, ca indexul să poată fi refăcut fără internet
    if "--offline" in sys.argv and raw.exists():
        els = json.loads(raw.read_text(encoding="utf-8"))
    else:
        els = fetch()
        raw.write_text(json.dumps(els, ensure_ascii=False), encoding="utf-8")
    places, streets, addresses, seen = [], {}, {}, set()
    for e in els:
        t = e.get("tags", {})
        lat, lon = (e.get("lat"), e.get("lon")) if e["type"] == "node" else (e.get("center", {}).get("lat"), e.get("center", {}).get("lon"))
        if lat is None:
            continue
        lat, lon = round(lat, 6), round(lon, 6)
        if "addr:housenumber" in t and "addr:street" in t:
            addresses.setdefault(norm(t["addr:street"]), []).append([t["addr:housenumber"].strip(), lat, lon])
        name = t.get("name", "").strip()
        if not name:
            continue
        if "highway" in t and t["highway"] != "bus_stop":
            streets.setdefault(name, []).append((lat, lon))          # o stradă e făcută din mai multe segmente
            continue
        label, imp = kind_of(t)
        key = (norm(name), round(lat, 3), round(lon, 3))
        if key in seen:
            continue
        seen.add(key)
        alt = [t[k].strip() for k in ("alt_name", "short_name", "official_name", "old_name", "name:ro", "name:en", "loc_name") if t.get(k)]
        p = {"n": name, "k": label, "i": imp, "lat": lat, "lon": lon}
        if alt:
            p["a"] = sorted({a for x in alt for a in x.split(";") if a.strip() and a.strip() != name})
        if t.get("addr:street"):
            p["s"] = (t["addr:street"] + " " + t.get("addr:housenumber", "")).strip()
        places.append(p)
    street_list = []
    for name, pts in streets.items():
        clat, clon = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
        lat, lon = min(pts, key=lambda p: (p[0] - clat) ** 2 + (p[1] - clon) ** 2)     # un punct chiar de pe stradă
        street_list.append({"n": name, "lat": lat, "lon": lon, "seg": len(pts)})
    OUT.write_text(json.dumps({"places": places, "streets": street_list, "addresses": addresses}, ensure_ascii=False,
                              separators=(",", ":")), encoding="utf-8")
    print(f"{len(places)} locuri, {len(street_list)} străzi, {sum(len(v) for v in addresses.values())} adrese pe "
          f"{len(addresses)} străzi -> {OUT} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
