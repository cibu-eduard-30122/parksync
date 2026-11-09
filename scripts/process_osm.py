"""Transformă datele brute OSM în inventarul ParkSync al parcărilor din Cluj-Napoca.

Ieșiri:
  data/parking_lots.geojson   - câte un Feature per parcare, cu capacitate (reală sau estimată)
  data/parking_spaces.geojson - locurile individuale desenate în OSM (candidate pentru senzori per loc)
  data/inventory_summary.json - statistici pentru documentație/articol

Capacitatea: tag-ul OSM `capacity` dacă există; altfel estimare din suprafață
(22 m²/loc la parcări de suprafață, inclusiv alei; 16.5 m²/loc la parcări pe marginea străzii),
sau numărul de locuri desenate în interior dacă e mai mare. Sursa e marcată în `capacity_source`.
Fără dependențe externe (doar biblioteca standard).
"""
import json, math, pathlib, collections

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "osm_parking_raw.json"

# Calibrat pe cele 76 de parcări din Cluj care au `capacity` în OSM (mediana m²/loc):
# surface 22.2, street_side 16.7. Eroare per parcare tipică ~30%, deci cifrele sunt orientative.
M2_PER_SPACE = {"surface": 22.0, "street_side": 16.5, "lane": 16.5, "multi-storey": 26.0,
                "underground": 26.0, "rooftop": 22.0}
DEFAULT_NODE_CAPACITY = 15          # parcare cartografiată doar ca punct, fără capacitate
CENTER = (46.7700, 23.5895)         # Piața Unirii, pentru clasificarea pe zone


def area_m2(ring):
    """Aria unui poligon lat/lon (proiecție echirectangulară locală, suficient la scara unei parcări)."""
    if len(ring) < 3:
        return 0.0
    lat0 = math.radians(sum(p[1] for p in ring) / len(ring))
    kx, ky = 111_320 * math.cos(lat0), 110_540
    pts = [(p[0] * kx, p[1] * ky) for p in ring]
    return abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]))) / 2


def point_in_ring(x, y, ring):
    inside = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def dist_km(lat, lon):
    return math.hypot((lat - CENTER[0]) * 110.54, (lon - CENTER[1]) * 111.32 * math.cos(math.radians(lat)))


def zone_of(lat, lon, tags):
    d = dist_km(lat, lon)
    if d < 1.0:
        return "centru"
    if tags.get("access") == "customers" or any(k in tags.get("name", "").lower()
                                                for k in ("mall", "lidl", "kaufland", "auchan", "carrefour",
                                                          "brico", "dedeman", "profi", "mega", "penny")):
        return "comercial"
    return "rezidential" if d < 4.5 else "periferie"


def geom_of(e):
    """Întoarce (geometry GeoJSON, ring exterior [(lon,lat)] sau None, centru (lat,lon))."""
    if e["type"] == "node":
        return {"type": "Point", "coordinates": [e["lon"], e["lat"]]}, None, (e["lat"], e["lon"])
    if e["type"] == "way" and e.get("geometry"):
        ring = [(p["lon"], p["lat"]) for p in e["geometry"]]
        c = e.get("center") or {"lat": sum(p[1] for p in ring) / len(ring), "lon": sum(p[0] for p in ring) / len(ring)}
        if len(ring) >= 4 and ring[0] == ring[-1]:
            return {"type": "Polygon", "coordinates": [[list(p) for p in ring]]}, ring[:-1], (c["lat"], c["lon"])
        return {"type": "LineString", "coordinates": [list(p) for p in ring]}, None, (c["lat"], c["lon"])
    if e["type"] == "relation":
        outers = [m for m in e.get("members", []) if m.get("role") == "outer" and m.get("geometry")]
        if outers:
            ring = [(p["lon"], p["lat"]) for p in outers[0]["geometry"]]
            c = e.get("center") or {"lat": ring[0][1], "lon": ring[0][0]}
            return {"type": "Polygon", "coordinates": [[list(p) for p in ring]]}, ring[:-1] if ring[0] == ring[-1] else ring, (c["lat"], c["lon"])
        c = e.get("center", {"lat": 0, "lon": 0})
        return {"type": "Point", "coordinates": [c["lon"], c["lat"]]}, None, (c["lat"], c["lon"])
    return None, None, None


def main():
    elements = json.loads(RAW.read_text(encoding="utf-8"))["elements"]
    lots, spaces = [], []
    for e in elements:
        t = e.get("tags", {})
        if t.get("amenity") not in ("parking", "parking_space"):
            continue
        g, ring, c = geom_of(e)
        if g is None:
            continue
        rec = {"osm": f"{e['type']}/{e['id']}", "g": g, "ring": ring, "lat": c[0], "lon": c[1], "tags": t,
               "area": area_m2(ring) if ring else 0.0}
        (lots if t["amenity"] == "parking" else spaces).append(rec)

    # Locurile individuale desenate: le atribuim parcării care le conține.
    for s in spaces:
        s["lot"] = None
        for L in lots:
            if L["ring"] and point_in_ring(s["lon"], s["lat"], L["ring"]):
                s["lot"] = L["osm"]
                break
    inside = collections.Counter(s["lot"] for s in spaces if s["lot"])

    feats, src_count, zones = [], collections.Counter(), collections.Counter()
    for i, L in enumerate(lots):
        t = L["tags"]
        kind = t.get("parking", "surface").split(";")[0]
        cap_tag = t.get("capacity", "").strip()
        if cap_tag.isdigit() and int(cap_tag) > 0:
            cap, src = int(cap_tag), "osm"
        elif L["area"] > 0:
            levels = int(t["building:levels"]) if t.get("building:levels", "").isdigit() else 1
            cap, src = max(1, round(L["area"] * levels / M2_PER_SPACE.get(kind, 25.0))), "estimat_arie"
        else:
            cap, src = DEFAULT_NODE_CAPACITY, "implicit"
        drawn = inside.get(L["osm"], 0)
        if drawn > cap:
            cap, src = drawn, "locuri_desenate"
        access = t.get("access", "yes").lower()
        public = access not in ("private", "no", "permit", "delivery")
        zone = zone_of(L["lat"], L["lon"], t)
        src_count[src] += 1
        zones[zone] += cap if public else 0
        feats.append({"type": "Feature", "geometry": L["g"], "properties": {
            "id": f"P{i:04d}", "osm": L["osm"], "name": t.get("name") or t.get("operator") or "",
            "kind": kind, "access": access, "public": public, "fee": t.get("fee", ""),
            "capacity": cap, "capacity_source": src, "drawn_spaces": drawn,
            "area_m2": round(L["area"]), "zone": zone, "lat": round(L["lat"], 6), "lon": round(L["lon"], 6)}})

    (ROOT / "data" / "parking_lots.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": feats}, ensure_ascii=False), encoding="utf-8")
    (ROOT / "data" / "parking_spaces.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": s["g"], "properties": {"osm": s["osm"], "lot": s["lot"]}} for s in spaces]}),
        encoding="utf-8")

    pub = [f["properties"] for f in feats if f["properties"]["public"]]
    summary = {
        "lots_total": len(feats), "lots_public": len(pub),
        "capacity_total": sum(f["properties"]["capacity"] for f in feats),
        "capacity_public": sum(p["capacity"] for p in pub),
        "capacity_public_from_osm_tag": sum(p["capacity"] for p in pub if p["capacity_source"] == "osm"),
        "capacity_source_counts": dict(src_count),
        "public_capacity_by_zone": dict(zones),
        "individual_spaces_drawn": len(spaces),
        "individual_spaces_inside_lots": sum(inside.values()),
    }
    (ROOT / "data" / "inventory_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
