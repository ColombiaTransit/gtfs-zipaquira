"""Build the GTFS feed for the local buses of Zipaquirá from the tables in data/.

The streets of the routes are official (2026). Stops, passing times, headways and part of the hours are estimates. See README.md.
"""
import argparse
import calendar
import csv
import io
import json
import math
import zipfile
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import holidays

ROOT = Path(__file__).resolve().parents[1]
MONTHS = 3
SUNDAY = 1.5  # estimate: longer headways on Sundays and public holidays
URL = "https://www.zipaquira-cundinamarca.gov.co/"
NOTE = "Recorrido según el Decreto 027 de 2026. Los paraderos, las horas de paso y la frecuencia son estimados."
DAY_NAMES = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
SERVICES = {"weekday": (1, 1, 1, 1, 1, 0, 0), "saturday": (0, 0, 0, 0, 0, 1, 0), "sunday": (0, 0, 0, 0, 0, 0, 1)}


def read(name):
    with (ROOT / "data" / f"{name}.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def clock(seconds):
    s = int(seconds)
    return f"{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}"


def end_date(start, months):
    year, month = divmod(start.year * 12 + start.month - 1 + months, 12)
    return date(year, month + 1, min(start.day, calendar.monthrange(year, month + 1)[1])) - timedelta(days=1)


def fares(t):
    """Decreto 017 of 2026: one price in the town, and a higher one at night (20:01 to 4:59), on Sundays and on public holidays."""
    t["fare_media"].append(dict(fare_media_id="cash", fare_media_name="Efectivo", fare_media_type=0))
    for day in ("weekday", "saturday"):
        for group, begin, end in (("recargo", "00:00:00", "05:00:00"), ("normal", "05:00:00", "20:01:00"), ("recargo", "20:01:00", "24:00:00")):
            t["timeframes"].append(dict(timeframe_group_id=group, start_time=begin, end_time=end, service_id=day))
    t["timeframes"].append(dict(timeframe_group_id="recargo", start_time="00:00:00", end_time="24:00:00", service_id="sunday"))
    for r in read("fares"):
        t["fare_products"].append(dict(fare_product_id=r["fare"], fare_product_name=r["name"], fare_media_id="cash", amount=f"{r['amount_cop']}.00", currency="COP"))
        t["fare_leg_rules"].append(dict(from_timeframe_group_id=r["fare"], fare_product_id=r["fare"]))


def build(start):
    end = end_date(start, MONTHS)
    code = lambda d: d.strftime("%Y%m%d")
    patterns = defaultdict(list)
    for r in read("patterns"):
        patterns[r["pattern_id"]].append(r)

    t = defaultdict(list)
    t["agency"].append(dict(agency_id="TPC", agency_name="Transporte Público Colectivo de Zipaquirá", agency_url=URL, agency_timezone="America/Bogota", agency_lang="es"))
    for r in read("stops"):
        t["stops"].append(dict(stop_id=r["stop_id"], stop_name=r["stop_name"], stop_lat=r["lat"], stop_lon=r["lon"]))
    for r in read("shapes"):
        t["shapes"].append(dict(shape_id=r["pattern_id"], shape_pt_lat=r["lat"], shape_pt_lon=r["lon"], shape_pt_sequence=r["sequence"],
                                shape_dist_traveled=r["shape_dist_traveled"]))
    for name, days in SERVICES.items():
        t["calendar"].append(dict(service_id=name, **dict(zip(DAY_NAMES, days)), start_date=code(start), end_date=code(end)))
    for day in sorted(holidays.country_holidays("CO", years=range(start.year, end.year + 1))):
        if start <= day <= end and day.weekday() != 6:
            t["calendar_dates"].append(dict(service_id="saturday" if day.weekday() == 5 else "weekday", date=code(day), exception_type=2))
            t["calendar_dates"].append(dict(service_id="sunday", date=code(day), exception_type=1))

    for r in read("routes"):
        rid = r["route_id"]
        t["routes"].append(dict(route_id=rid, agency_id="TPC", route_short_name=rid, route_long_name=r["name"], route_desc=f"{NOTE} Empresas: {r['companies']}.", route_type=3))
        for way in "01":
            pid = f"{rid}_{way}"
            if pid not in patterns:  # many routes are one loop
                continue
            for day in SERVICES:
                trip = f"{pid}-{day}"
                t["trips"].append(dict(route_id=rid, service_id=day, trip_id=trip, trip_headsign=r["headsign_" + way], direction_id=way, shape_id=pid))
                for s in patterns[pid]:
                    time = clock(s["run_seconds"])
                    t["stop_times"].append(dict(trip_id=trip, arrival_time=time, departure_time=time, stop_id=s["stop_id"], stop_sequence=s["sequence"],
                                                shape_dist_traveled=s["shape_dist_traveled"], timepoint=0))
                minutes = math.ceil(int(r["headway_min"]) * (SUNDAY if day == "sunday" else 1))
                t["frequencies"].append(dict(trip_id=trip, start_time=r["start"] + ":00", end_time=r["end"] + ":00", headway_secs=minutes * 60, exact_times=0))

    fares(t)
    t["feed_info"].append(dict(feed_publisher_name="ColombiaTransit", feed_publisher_url="https://colombiatransit.co", feed_lang="es",
                               feed_start_date=code(start), feed_end_date=code(end), feed_version=code(start),
                               feed_contact_url="https://github.com/ColombiaTransit/gtfs-zipaquira/issues"))
    t["attributions"].append(dict(attribution_id="osm", organization_name="OpenStreetMap contributors (ODbL)", is_producer=1, attribution_url="https://www.openstreetmap.org/copyright"))
    return t


def write(tables, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, rows in sorted(tables.items()):
            f = io.StringIO(newline="")
            writer = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for r in rows for k in r)), restval="", lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
            z.writestr(f"{name}.txt", f.getvalue())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=date.fromisoformat, default=datetime.now(ZoneInfo("America/Bogota")).date())
    parser.add_argument("--output", type=Path, default=ROOT / "build/gtfs-zipaquira.zip")
    args = parser.parse_args()
    tables = build(args.start)
    write(tables, args.output)
    print(json.dumps({k: len(v) for k, v in tables.items()}))


if __name__ == "__main__":
    main()
