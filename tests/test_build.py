import csv
import math
import sys
import unittest
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_gtfs as b


def dist(a, c):
    return math.hypot((a[0] - c[0]) * 110600, (a[1] - c[1]) * 111030)


class FeedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = b.build(date(2026, 12, 23))
        cls.stops = {s["stop_id"]: (float(s["stop_lat"]), float(s["stop_lon"])) for s in cls.t["stops"]}
        cls.lines, cls.patterns = defaultdict(list), defaultdict(list)
        for p in cls.t["shapes"]:
            cls.lines[p["shape_id"]].append((float(p["shape_dist_traveled"]), float(p["shape_pt_lat"]), float(p["shape_pt_lon"])))
        for r in b.read("patterns"):
            cls.patterns[r["pattern_id"]].append(r)
        with (ROOT / "sources/places.csv").open(encoding="utf-8", newline="") as f:
            cls.places = {r["key"]: r for r in csv.DictReader(f)}

    def test_routes(self):
        self.assertEqual([r["route_short_name"] for r in self.t["routes"]], ["10", "20", "30", "40", "50", "60", "70", "80", "130", "140", "150", "160", "170", "180", "200"])
        self.assertEqual(sorted(p for p in self.lines if p.endswith("_1")), ["10_1", "130_1", "140_1", "160_1", "170_1", "20_1", "30_1"])
        self.assertTrue(all("Empresas: " in r["route_desc"] for r in self.t["routes"]))

    def test_carrera_4_is_closed_to_the_south(self):
        """Decreto 045: southbound buses use Diagonal 4 and Calle 4."""
        for pid, line in self.lines.items():
            for (_, a, x), (_, b, y) in zip(line, line[1:]):
                on_street = max(dist((k, m), (5.0246, -74.0066)) for k, m in ((a, x), (b, y))) < 40
                self.assertFalse(on_street and a - b > abs(x - y) and a - b > 0.0003, pid)

    def test_lines_pass_their_places(self):
        with (ROOT / "sources/itineraries.txt").open(encoding="utf-8") as f:
            rows = [x.split() for x in f if x.strip() and x[0] != "#"]
        self.assertEqual({f"{r[0]}_{r[1]}" for r in rows}, set(self.lines))
        for route, way, *items in rows:
            line, start = self.lines[f"{route}_{way}"], 0
            for key in (i[1:] for i in items if i[0] == "@"):
                p = self.places[key]
                at, radius = (float(p["lat"]), float(p["lon"])), float(p["radius_m"]) + 15
                start = next((k for k in range(start, len(line)) if dist(line[k][1:], at) <= radius), None)
                self.assertIsNotNone(start, (route, way, key))

    def test_distances(self):
        for pid, line in self.lines.items():
            for p, q in zip(line, line[1:]):
                self.assertLess(abs(dist(p[1:], q[1:]) - (q[0] - p[0])), 6, pid)
            stops = [float(s["shape_dist_traveled"]) for s in self.patterns[pid]]
            self.assertEqual((stops[0], stops[-1]), (0, line[-1][0]), pid)
            for x, y in zip(stops, stops[1:]):
                self.assertTrue(90 < y - x < 1400, (pid, y - x))

    def test_stops_lie_beside_their_line(self):
        for pid, stops in self.patterns.items():
            line = self.lines[pid]
            for s in stops:
                d = float(s["shape_dist_traveled"])
                i = next((k for k, p in enumerate(line) if p[0] >= d), len(line) - 1)
                p, q = line[max(0, i - 1)], line[i]
                f = (d - p[0]) / (q[0] - p[0]) if q[0] > p[0] else 0
                at = (p[1] + (q[1] - p[1]) * f, p[2] + (q[2] - p[2]) * f)
                self.assertLess(dist(at, self.stops[s["stop_id"]]), 65 if s in (stops[0], stops[-1]) else 35, (pid, s["stop_id"]))

    def test_loops_are_closed(self):
        for pid, line in self.lines.items():
            if pid == "30_0":
                self.assertLess(dist(line[-1][1:], self.lines["30_1"][0][1:]), 100)
                self.assertLess(dist(line[0][1:], self.lines["30_1"][-1][1:]), 200)
            elif pid != "30_1":
                self.assertLess(dist(line[0][1:], line[-1][1:]), 700 if pid == "70_0" else 150, pid)

    def test_speeds_are_plausible(self):
        for pid, stops in self.patterns.items():
            speed = self.lines[pid][-1][0] / int(stops[-1]["run_seconds"]) * 3.6
            self.assertTrue(15.5 < speed < 26, (pid, speed))
            times = [int(s["run_seconds"]) for s in stops]
            self.assertEqual(times, sorted(set(times)), pid)

    def test_names(self):
        for s in self.t["stops"]:
            self.assertNotRegex(s["stop_name"], r"(?i)^\s*$|\s{2}|[-,]$|(?-i:[A-ZÑ]{9,})")
        self.assertTrue(all(t["trip_headsign"] for t in self.t["trips"]))

    def test_calendar_and_headways(self):
        self.assertEqual(Counter(f["trip_id"] for f in self.t["frequencies"]), Counter(t["trip_id"] for t in self.t["trips"]))
        for f in self.t["frequencies"]:
            self.assertTrue(10 * 60 <= f["headway_secs"] <= 60 * 60, f)
        self.assertEqual({r["date"] for r in self.t["calendar_dates"] if r["exception_type"] == 1}, {"20261225", "20270101", "20270111", "20270322"})
        self.assertEqual({s["stop_id"] for s in self.t["stop_times"]}, set(self.stops))

    def test_fares(self):
        self.assertEqual({p["fare_product_id"]: p["amount"] for p in self.t["fare_products"]}, {"normal": "2700.00", "recargo": "2750.00"})
        self.assertEqual([x["timeframe_group_id"] for x in self.t["timeframes"]], ["recargo", "normal", "recargo"] * 2 + ["recargo"])


if __name__ == "__main__":
    unittest.main()
