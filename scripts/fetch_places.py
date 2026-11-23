"""Descarcă din OpenStreetMap destinațiile cunoscute din Cluj-Napoca (pentru căutarea „Unde mergi?”)."""
import json, pathlib, sys, urllib.parse, urllib.request

OUT = pathlib.Path(__file__).resolve().parent.parent / "data" / "places.json"
QUERY = """
[out:json][timeout:90];
area["name"="Cluj-Napoca"]["boundary"="administrative"]->.c;
(
  nwr["amenity"~"^(university|college|hospital|clinic|theatre|cinema|townhall|courthouse|bus_station|library|marketplace|arts_centre)$"]["name"](area.c);
  nwr["shop"="mall"]["name"](area.c);
  nwr["railway"="station"]["name"](area.c);
  nwr["aeroway"="terminal"]["name"](area.c);
  nwr["leisure"~"^(stadium|sports_centre|park)$"]["name"](area.c);
  nwr["tourism"~"^(museum|attraction)$"]["name"](area.c);
  nwr["place"="square"]["name"](area.c);
  nwr["office"="company"]["name"](area.c);
  nwr["building"="office"]["name"](area.c);
);
out center tags;
"""
KIND = [("shop", "mall", "mall"), ("railway", "station", "gară"), ("aeroway", "terminal", "aeroport"),
        ("place", "square", "piață")]
RO = {"university": "universitate", "college": "facultate", "hospital": "spital", "clinic": "clinică",
      "theatre": "teatru", "cinema": "cinema", "townhall": "primărie", "courthouse": "tribunal",
      "bus_station": "autogară", "library": "bibliotecă", "marketplace": "piață", "arts_centre": "cultură",
      "stadium": "stadion", "sports_centre": "sport", "park": "parc", "museum": "muzeu", "attraction": "atracție"}
for url in ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]:
    try:
        req = urllib.request.Request(url, data=urllib.parse.urlencode({"data": QUERY}).encode(),
                                     headers={"User-Agent": "ParkSync-student-project/0.2"})
        els = json.load(urllib.request.urlopen(req, timeout=150))["elements"]
        break
    except Exception as e:
        print("fail", url, e, file=sys.stderr)
else:
    sys.exit(1)
seen, out = set(), []
for e in els:
    t = e.get("tags", {})
    lat, lon = (e.get("lat"), e.get("lon")) if e["type"] == "node" else (e.get("center", {}).get("lat"), e.get("center", {}).get("lon"))
    name = t.get("name", "").strip()
    if not name or lat is None or name.lower() in seen:
        continue
    seen.add(name.lower())
    kind = next((k for key, val, k in KIND if t.get(key) == val), None) or RO.get(t.get("amenity") or t.get("leisure") or t.get("tourism"), "birouri")
    out.append({"name": name, "kind": kind, "lat": round(lat, 6), "lon": round(lon, 6)})
out.sort(key=lambda p: p["name"])
OUT.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
print(len(out), "locuri ->", OUT)
