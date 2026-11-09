"""Descarcă toate parcările din Cluj-Napoca din OpenStreetMap (Overpass API)."""
import json, sys, urllib.request, urllib.parse, pathlib

OUT = pathlib.Path(__file__).resolve().parent.parent / "data" / "osm_parking_raw.json"
QUERY = """
[out:json][timeout:120];
area["name"="Cluj-Napoca"]["admin_level"="4"]->.a;
area["name"="Cluj-Napoca"]["boundary"="administrative"]->.city;
(
  nwr["amenity"="parking"](area.city);
  nwr["amenity"="parking_space"](area.city);
  nwr["amenity"="parking_entrance"](area.city);
  way["highway"]["parking:both"](area.city);
  way["highway"]["parking:left"](area.city);
  way["highway"]["parking:right"](area.city);
  way["highway"]["parking:lane:both"](area.city);
  way["highway"]["parking:lane:left"](area.city);
  way["highway"]["parking:lane:right"](area.city);
);
out center tags geom;
"""
for url in ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]:
    try:
        req = urllib.request.Request(url, data=urllib.parse.urlencode({"data": QUERY}).encode(),
                                     headers={"User-Agent": "ParkSync-student-project/0.1"})
        data = json.load(urllib.request.urlopen(req, timeout=180))
        OUT.write_text(json.dumps(data), encoding="utf-8")
        print("ok", url, len(data["elements"]), "elements ->", OUT)
        break
    except Exception as e:
        print("fail", url, e, file=sys.stderr)
