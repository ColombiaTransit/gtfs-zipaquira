"""
Road network of Zipaquirá from sources/osm/roads.geojson.gz (OSM, ODbL):
a directed graph on OSM node ids that respects oneway and roundabouts,
plus lookups by street name for the itinerary resolver.
"""

from __future__ import annotations

import gzip
import json
import math
import re
import unicodedata
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROADS = ROOT / "sources" / "osm" / "roads.geojson.gz"

# slower roads cost a bit more, so the router prefers what a bus would take
FACTOR = {"motorway": 1.0, "trunk": 1.0, "primary": 1.0, "secondary": 1.05, "tertiary": 1.1,
          "unclassified": 1.25, "residential": 1.3, "living_street": 2.0, "service": 3.0,
          "road": 1.5, "busway": 0.9}


def norm(text: str) -> str:
    """'Avenida Calle 22' -> 'calle 22', 'Cra. 5' -> 'carrera 5', accents dropped."""
    t = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()
    t = re.sub(r"[.,]", " ", t)
    t = re.sub(r"\b(cra|cr|kra|kr|carerra|carrea)\b", "carrera", t)
    t = re.sub(r"\b(cll|cl)\b", "calle", t)
    t = re.sub(r"\b(av|avda)\b", "avenida", t)
    t = re.sub(r"\bavenida (calle|carrera)\b", r"\1", t)
    t = re.sub(r"\b(calle|carrera|diagonal|transversal) (\d+) ([a-z])\b", r"\1 \2\3", t)
    return re.sub(r"\s+", " ", t).strip()


def haversine(a, b) -> float:
    (lon1, lat1), (lon2, lat2) = a, b
    p1, p2 = math.radians(lat1), math.radians(lat2)
    h = (math.sin((p2 - p1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 2 * 6371000 * math.asin(math.sqrt(h))


class RoadNet:
    def __init__(self, path: Path = ROADS):
        data = json.load(gzip.open(path))
        self.coord: dict[int, tuple[float, float]] = {}
        self.adj: dict[int, list[tuple[int, float, int]]] = defaultdict(list)   # node -> (next, cost, way)
        self.ways: dict[int, dict] = {}
        self.by_name: dict[str, set[int]] = defaultdict(set)                     # norm name -> way ids
        self.node_ways: dict[int, set[int]] = defaultdict(set)
        for f in data["features"]:
            p, wid = f["properties"], f["id"]
            nodes, coords = p["nodes"], f["geometry"]["coordinates"]
            if len(nodes) != len(coords):
                continue
            self.ways[wid] = p
            for n, c in zip(nodes, coords):
                self.coord[n] = tuple(c)
                self.node_ways[n].add(wid)
            for key in ("name", "ref"):
                if p.get(key):
                    for part in p[key].split(";"):
                        self.by_name[norm(part)].add(wid)
                        self.by_name["=" + part.lower().strip()].add(wid)  # full name: "avenida carrera 15" is not "carrera 15"
            hw = p.get("highway", "").replace("_link", "")
            if p.get("access") in ("no", "private") and p.get("bus") not in ("yes", "designated") \
                    and p.get("psv") not in ("yes", "designated"):
                continue
            ow = p.get("oneway")
            if norm(p.get("name")) == "carrera 36" and p.get("junction") is None:
                ow = None  # two-way again since Decreto 032 of 24 February 2026; not yet on the map
            fwd = ow != "-1"
            bwd = ow in (None, "no", "-1") and p.get("junction") not in ("roundabout", "circular")
            if ow == "yes":
                bwd = False
            fac = FACTOR.get(hw, 1.5)
            for a, b in zip(nodes, nodes[1:]):
                d = haversine(self.coord[a], self.coord[b])
                if fwd:
                    self.adj[a].append((b, d * fac, wid))
                if bwd:
                    self.adj[b].append((a, d * fac, wid))

    # ---------- lookups ----------
    def names(self) -> list[str]:
        return sorted(n for n in self.by_name if n[0] != "=")

    def street_nodes(self, name: str) -> set[int]:
        out = set()
        for w in self.by_name.get(norm(name), ()):
            out.update(self.ways[w]["nodes"])
        return out

    def intersection(self, a: str, b: str, near=None) -> int | None:
        """Shared node of two streets; the one nearest to `near` (lon, lat) if several."""
        common = self.street_nodes(a) & self.street_nodes(b)
        common = [n for n in common if n in self.adj or any(n == m for m, *_ in self.adj.get(n, ()))]
        if not common:
            return None
        if near is None:
            return sorted(common)[0]
        return min(common, key=lambda n: haversine(self.coord[n], near))

    def nearest(self, lonlat, routable=True, name: str | None = None) -> int:
        """name '@roundabout': only nodes on a roundabout (not on a bridge above it)."""
        if name == "@roundabout":
            cand = {n for w, p in self.ways.items() if p.get("junction") in ("roundabout", "circular")
                    for n in p["nodes"]}
        else:
            cand = self.street_nodes(name) if name else self.coord.keys()
        best, bd = None, 1e18
        for n in cand:
            if routable and n not in self.adj:
                continue
            d = haversine(self.coord[n], lonlat)
            if d < bd:
                best, bd = n, d
        return best
