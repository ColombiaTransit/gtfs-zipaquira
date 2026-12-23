"""Check the built feed and print the release notes in Markdown."""
import csv
import io
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/ColombiaTransit/gtfs-zipaquira"
D27 = "https://zipaquiracundinamarca.micolombiadigital.gov.co/sites/zipaquiracundinamarca/content/files/002310/115464_decreto-027-del-16-de-febrero-de-2026-copy.pdf"
D45 = "https://extrategiamedios.com/wp-content/uploads/2026/04/115463_decreto-045-de-2026-cambio-recorrido-rutas-carrera-4-copy.pdf"
D17 = "https://zipaquiracundinamarca.micolombiadigital.gov.co/sites/zipaquiracundinamarca/content/files/002168/108393_decreto-017-de-2026-tarifas-de-transporte-colectivo.pdf"


def main(directory):
    notices = json.loads((directory / "validation/report.json").read_text())["notices"]
    count = lambda level: sum(n.get("totalNotices", 0) for n in notices if n.get("severity") == level)
    if count("ERROR"):
        raise SystemExit("Validator errors; refusing release")
    with zipfile.ZipFile(directory / "gtfs-zipaquira.zip") as z:
        rows = lambda name: list(csv.DictReader(io.StringIO(z.read(name + ".txt").decode())))
        routes, stops, info = rows("routes"), rows("stops"), rows("feed_info")[0]
    with (ROOT / "data/routes.csv").open(encoding="utf-8", newline="") as f:
        known = {r["route_id"]: r for r in csv.DictReader(f)}
    day = lambda d: f"{d[:4]}-{d[4:6]}-{d[6:]}"
    hours = lambda r: f"{r['start']}-{r['end']}" + ("\\*" if r["hours_source"] == "estimated" else "")
    table = "\n".join(f"| {r['route_short_name']} | {r['route_long_name']} | {k['companies']} | {hours(k)} | {k['headway_min']} |" for r in routes for k in [known[r["route_id"]]])
    print(f"""GTFS feed for the local buses (*transporte público colectivo*) of Zipaquirá. Unofficial: made by ColombiaTransit, not by the municipality or the companies.

**The routes and their streets are from a municipal decree of February 2026. Stops, passing times and headways are estimates, and so are the hours of ten of the fifteen routes.**

**Download:** {REPO}/releases/latest/download/gtfs-zipaquira.zip

Valid from {day(info['feed_start_date'])} to {day(info['feed_end_date'])}. {len(routes)} routes, {len(stops)} stops. MobilityData validator: errors 0, warnings {count('WARNING')}.

## Assumptions

- **Lines:** the streets of [Decreto 027 of 16 February 2026]({D27}), drawn over OpenStreetMap, with the later change of [Decreto 045]({D45}): buses to the south use Diagonal 4 and Calle 4 instead of Carrera 4. A few street names do not fit the map and are left out. The end points in Pasoancho, Nazaret, Aposentos Altos, El Rudal and Las Villas are approximate.
- **Two runs:** routes 10, 20, 130, 140, 160 and 170 have two different loops, and the feed has both under the same number. Look at the destination to tell them apart. Route 30 has two directions. The other routes are one loop.
- **Route 170** should turn from the Variante into the PTAR road. The map has no crossing there, so in this feed it turns at the Calle 8 roundabout.
- **Headways:** nothing is published. Transportes Esmeralda [says it has 60 buses](https://www.transesmeralda.com/servicios/) for its ten routes. The feed takes five buses at work on every route and calculates how often they can come by, rounded up to 5 minutes and never less than 10. The real waiting time can be quite different, most of all on routes 80, 140 and 200.
- **Hours:** as [published by Cootranszipa](https://cootranszipa-ac.com/nuestras-rutas) for routes 10, 20, 60, 70 and 130. The other routes have 6:00-19:30, the hours of routes 10 and 20, as a guess.
- **Sundays and public holidays:** 1.5 times the headway, as a guess. Saturdays are the same as working days.
- **Travel times:** 16 km/h in the town, stops included, and 30 km/h on the roads outside it.
- **Stops:** the decree says that buses stop at official stops only, but no list is published. Stops in the feed are placed about every 300 m, and every 800 m outside the town. Look for the real sign on the street.
- **Fares:** [Decreto 017 of 2026]({D17}): COP 2,700, and COP 2,750 from 20:01 to 4:59 and on Sundays and public holidays. Students pay 1,900 and people with a disability 1,700; these two are not in the feed.

## Not in the feed

- The rural routes 90 San Jorge, 100 Río Frío, 110 Páramo de Guerrero, 120 and 190 El Tunal: their departure times are not published.
- Buses to Bogotá, Chía, Cogua, Nemocón and other towns.

## Routes

The headway is for working days.

| Route | Name | Companies | Hours | Every (min) |
|---|---|---|---|---|
{table}

\\* estimated hours

Corrections are welcome as an [issue]({REPO}/issues), in Spanish or English. [PROVENANCE.md]({REPO}/blob/main/data/PROVENANCE.md) describes the sources.

Contains data © OpenStreetMap contributors, available under the [ODbL](https://www.openstreetmap.org/copyright).

> **En español:** feed no oficial de los buses urbanos de Zipaquirá. Las rutas y sus calles son las del Decreto 027 de 2026, con el cambio del Decreto 045. Los paraderos, las horas de paso y las frecuencias son estimados, igual que el horario de diez de las quince rutas.""")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
