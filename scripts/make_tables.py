"""Freeze the lines of build/work/lines.json as the tables in data/. Run build_lines.py first.

No list of stops is published, so all stops are estimated: about every 300 m in the town and every 800 m outside it,
at a crossing if possible. Lines that use the same street in the same direction share their stops.
Travel times and headways are calculated here too, see PROVENANCE.md.
"""
import csv
import json
import math
import re
from collections import defaultdict
from pathlib import Path

from roadnet import RoadNet, haversine, norm

ROOT = Path(__file__).resolve().parents[1]
GAP, FAR, MIN = 300, 800, 150  # m between stops: city, outside, least
CITY, ROAD = 16.0, 30.0  # km/h, stops included
RUNNING = 5  # buses at work on a route, a guess: Transportes Esmeralda has 60 buses for ten routes, less a sixth in reserve
KEEP = ("amenity=school", "amenity=university", "amenity=college", "amenity=hospital", "amenity=clinic", "shop=mall", "shop=supermarket",
        "amenity=place_of_worship", "leisure=park", "amenity=marketplace", "amenity=police", "leisure=stadium", "tourism=hotel", "tourism=zoo")
WORDS = [("PASOANCHO", "Pasoancho"), ("Avenida Carrera 15", "Avenida 15"), ("Avenida Carrera 16", "Avenida 15"), ("Avenida Carrera", "Carrera"), ("Avenida Calle", "Calle"), ("Carerra", "Carrera"), ("Calle a4", "Calle 4a"),
         ("Vía Cajicá - Zipaquirá", "Vía a Cajicá"), ("Vía Zipaquirá-Nemocón", "Vía a Nemocón"), ("Vía Cogua-Nemocón", "Vía Cogua - Nemocón"), ("Vía Zipaquirá-Cogua", "Vía a Cogua"), ("Vía Briceño - Zipaquirá", "Vía a Briceño"), ("Vía Zipaquirá - Pacho", "Vía a Pacho")]


def read(path):
    with (ROOT / path).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write(name, rows):
    with (ROOT / "data" / f"{name}.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def clean(name):
    for a, b in WORDS:
        name = name.replace(a, b)
    name = " ".join(name.split())
    return re.sub(r"(\d+) ?([a-zA-Z])\b", lambda m: m[1] + m[2].upper(), name[:1].upper() + name[1:])


def bearing(p, q):
    return math.degrees(math.atan2((q[0] - p[0]) * math.cos(math.radians(p[1])), q[1] - p[1])) % 360


def turn(a, b):
    return abs((a - b + 180) % 360 - 180)


def outside(at):
    """On the open road: to Barandillas, San Miguel and Nemocón, to Pasoancho, to Portachuelo or north of the town."""
    lon, lat = at
    return lon > -73.9825 or lat < 5.0105 or lat > 5.0385


class Line:
    def __init__(self, points):
        self.p, self.d = points, [0.0]
        for a, b in zip(points, points[1:]):
            self.d.append(self.d[-1] + haversine(a, b))

    def at(self, dist):
        i = max(0, min(len(self.p) - 2, next((k for k, d in enumerate(self.d) if d > dist), len(self.p) - 1) - 1))
        f = min(1, max(0, (dist - self.d[i]) / (self.d[i + 1] - self.d[i])))
        a, b = self.p[i], self.p[i + 1]
        return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)

    def heading(self, dist):
        return bearing(self.at(max(0, dist - 15)), self.at(min(self.d[-1], dist + 15)))

    def passes(self, at, limit):
        """[(distance along the line, metres beside it)], one for each time the line passes."""
        kx, ky, hits = 111320 * math.cos(math.radians(at[1])), 110540, []
        for i, (a, b) in enumerate(zip(self.p, self.p[1:])):
            ax, ay, bx, by = (a[0] - at[0]) * kx, (a[1] - at[1]) * ky, (b[0] - at[0]) * kx, (b[1] - at[1]) * ky
            if min(abs(ax), abs(bx)) > 300 or min(abs(ay), abs(by)) > 300:
                continue
            dx, dy = bx - ax, by - ay
            f = max(0, min(1, -(ax * dx + ay * dy) / (dx * dx + dy * dy)))
            off = math.hypot(ax + f * dx, ay + f * dy)
            if off <= limit:
                hits.append((self.d[i] + f * (self.d[i + 1] - self.d[i]), off))
        out = []
        for h in sorted(hits):
            if out and h[0] - out[-1][0] < 120:
                if h[1] < out[-1][1]:
                    out[-1] = h
            else:
                out.append(h)
        return out


class Names:
    def __init__(self, R):
        self.grid, self.streets = defaultdict(list), defaultdict(list)
        rank = lambda s: (0 if s.startswith("Calle") else 1 if s.startswith(("Carrera", "Transversal", "Diagonal")) else -1, s)
        for n, c in R.coord.items():
            names = {}
            for w in R.node_ways[n]:
                name = clean(R.ways[w].get("name") or "")
                if name and R.ways[w].get("highway") != "service" and not name.lower().startswith(("salida", "entrada", "acceso", "retorno", "puente")):
                    names.setdefault(norm(name), name)
            cell = int(c[0] // 0.001), int(c[1] // 0.001)
            if len(names) > 1:
                self.grid[cell].append((c, sorted(names.values(), key=rank)))
            for name in names.values():
                self.streets[cell].append((c, name))
        rows = read("sources/osm/pois.csv")
        point = lambda r: (float(r["lon"]), float(r["lat"]))
        fine = lambda n: 3 < len(n) < 34 and not n.isupper() and not any(x in n for x in (";", "|", "."))
        self.pois = [(point(r), clean(r["name"])) for r in rows if r["kind"].startswith(KEEP) and fine(r["name"])]
        self.places = [(point(r), clean(r["name"])) for r in rows if r["kind"] in ("place=neighbourhood", "place=suburb", "place=quarter", "place=hamlet", "place=locality") and fine(r["name"])]

    def near(self, grid, at, limit):
        x, y = int(at[0] // 0.001), int(at[1] // 0.001)
        found = [(haversine(c, at), v) for i in (-1, 0, 1) for j in (-1, 0, 1) for c, v in grid[x + i, y + j]]
        return min((f for f in found if f[0] <= limit), default=None, key=lambda f: f[0])

    def crossing(self, at, limit=45):
        found = self.near(self.grid, at, limit)
        return found and f"{found[1][0]} con {found[1][1]}"

    def closest(self, points, at, limit):
        found = min(((haversine(c, at), n) for c, n in points), default=None)
        return found[1] if found and found[0] <= limit else None

    def __call__(self, at):
        name = self.crossing(at)
        if name:
            return name
        street = self.near(self.streets, at, 40)
        street = street and street[1]
        place = self.closest(self.pois, at, 130) or self.closest(self.places, at, 700) or self.closest(self.places, at, 5000)
        if street and place and place not in street:
            return f"{street} - {place}"
        return street or place


def main():
    lines = {p: Line([tuple(x) for x in v["line"]]) for p, v in json.loads((ROOT / "build/work/lines.json").read_text()).items()}
    names = Names(RoadNet())
    ends = [((float(r["lon"]), float(r["lat"])), r["name"]) for r in read("sources/places.csv")]
    stops, made, count = {}, [], 0  # made: (position, id, bearing)

    def new(line, dist, end=False):
        nonlocal count
        at, head = line.at(dist), line.heading(dist)
        side = math.radians(head + 90)  # on the right-hand side of the road
        spot = (round(at[0] + 7 * math.sin(side) / 111030, 6), round(at[1] + 7 * math.cos(side) / 110600, 6))
        beside = [(haversine(spot, p), sid) for p, sid, h in made if haversine(spot, p) < 25 and turn(head, h) < 80] if not end else []
        if beside:  # the same corner, already used by another route
            return min(beside)[1]
        count += 1
        sid = f"Z{count:03d}"
        stops[sid] = dict(stop_id=sid, stop_name=(end and names.closest(ends, at, 300)) or names(at), lat=spot[1], lon=spot[0])
        made.append((spot, sid, round(head)))
        return sid

    chosen = {}
    for pid in sorted(lines, key=lambda p: (-lines[p].d[-1], p)):
        line = lines[pid]
        total = line.d[-1]
        result = []
        for d in (0.0, total):
            old = [(haversine(line.at(d), p), sid) for p, sid, h in made if haversine(line.at(d), p) < 60 and (sid in terminal or turn(line.heading(d), h) < 60)] if made else []
            sid = min(old)[1] if old else new(line, d, True)
            if not made or not old:
                terminal.add(sid)
            result.append((d, sid))
        pool = sorted((d, off, sid) for at, sid, h in made for d, off in line.passes(at, 14) if turn(line.heading(d), h) < 40)
        last, end = result
        row = [last]
        while end[0] - last[0] > GAP + 200:
            gap = FAR if outside(line.at(min(total, last[0] + GAP))) else GAP
            if end[0] - last[0] < gap * 1.5:
                break
            lo, hi = last[0] + gap * 0.62, min(last[0] + gap * 1.45, end[0] - MIN)
            old = [(abs(d - last[0] - gap) + 4 * off, d, sid) for d, off, sid in pool if lo <= d <= hi and sid not in (last[1], end[1])]
            if old:
                _, d, sid = min(old)
            else:
                goal = last[0] + gap
                options = [lo + 15 * k for k in range(int((hi - lo) // 15) + 1)]
                d = min(options, key=lambda o: abs(o - goal) - (150 if names.crossing(line.at(o), 18) else 0))
                sid = new(line, d)
            last = d, sid
            if sid != row[-1][1]:
                row.append(last)
        chosen[pid] = row + [end]

    seconds = {}
    for pid, line in lines.items():
        t = [0.0]
        for a, b in zip(line.p, line.p[1:]):
            t.append(t[-1] + haversine(a, b) / 1000 / (ROAD if outside(b) else CITY) * 3600)
        seconds[pid] = t

    def when(pid, d):
        D, T = lines[pid].d, seconds[pid]
        i = next((k for k in range(1, len(D)) if D[k] >= d - 1e-6), len(D) - 1)
        return T[i - 1] + (T[i] - T[i - 1]) * (d - D[i - 1]) / (D[i] - D[i - 1])

    order = [f"{r['route']}_{w}" for r in read("sources/routes.csv") for w in "01" if r["headsign_" + w]]
    patterns, shapes = [], []
    for pid in order:
        for i, (d, sid) in enumerate(chosen[pid], 1):
            patterns.append(dict(pattern_id=pid, sequence=i, stop_id=sid, shape_dist_traveled=round(d, 1), run_seconds=round(when(pid, d))))
        for i, (p, d) in enumerate(zip(lines[pid].p, lines[pid].d), 1):
            shapes.append(dict(pattern_id=pid, sequence=i, lat=p[1], lon=p[0], shape_dist_traveled=round(d, 1)))
    routes = []
    for r in read("sources/routes.csv"):
        runs = [f"{r['route']}_{w}" for w in "01" if r["headsign_" + w]]
        run = [seconds[p][-1] / 60 for p in runs]
        rest = min(20, max(10, sum(run) / 5))
        headway = max(10, math.ceil(round((sum(run) + rest) / RUNNING) / 5) * 5)
        routes.append(dict(route_id=r["route"], name=r["name"], companies=r["companies"], headsign_0=r["headsign_0"], headsign_1=r["headsign_1"], start=r["start"], end=r["end"], hours_source=r["hours_source"], headway_min=headway))
        print(r["route"], r["name"], [round(lines[p].d[-1] / 1000, 1) for p in runs], "km", [round(x) for x in run], f"min, every {headway} min")
    used = {p["stop_id"] for p in patterns}
    rows = [s for sid, s in sorted(stops.items()) if sid in used]
    (ROOT / "data").mkdir(exist_ok=True)
    write("patterns", patterns), write("shapes", shapes), write("stops", rows), write("routes", routes)
    print(len(rows), "stops")


terminal = set()

if __name__ == "__main__":
    main()
