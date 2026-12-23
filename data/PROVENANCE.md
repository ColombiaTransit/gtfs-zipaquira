# Where the data comes from

| Source | What | Rights |
|---|---|---|
| [Decreto 027](https://zipaquiracundinamarca.micolombiadigital.gov.co/sites/zipaquiracundinamarca/content/files/002310/115464_decreto-027-del-16-de-febrero-de-2026-copy.pdf), 16 February 2026, article 2 | Streets and companies of all routes | public document |
| [Decreto 045](https://extrategiamedios.com/wp-content/uploads/2026/04/115463_decreto-045-de-2026-cambio-recorrido-rutas-carrera-4-copy.pdf), 27 March 2026 | Diagonal 4 and Calle 4 instead of Carrera 4 | public document |
| [Decreto 017](https://zipaquiracundinamarca.micolombiadigital.gov.co/sites/zipaquiracundinamarca/content/files/002168/108393_decreto-017-de-2026-tarifas-de-transporte-colectivo.pdf), 29 January 2026 | Fares | public document |
| [Decreto 032 of 24 February 2026, in the news](https://noticiasdiaadia.com/zipaquira/zipaquira-carrera-movilidad) | Carrera 36 is two-way | facts from the news |
| [Cootranszipa](https://cootranszipa-ac.com/nuestras-rutas) | Hours of routes 10, 20, 60, 70 and 130 | facts from the site of the company |
| [Transportes Esmeralda](https://www.transesmeralda.com/servicios/) | Number of buses and routes of the company | facts from the site of the company |
| [OpenStreetMap](https://www.openstreetmap.org/copyright), 23 December 2026, in `sources/osm/` | Streets, one-way streets, names, places | ODbL |

## Tables

- `routes.csv`: names, companies, destinations and hours of `sources/routes.csv`, with the estimated headway. `hours_source` is `Cootranszipa` or `estimated`.
- `shapes.csv`: made by `scripts/build_lines.py` from `sources/itineraries.txt`.
- `patterns.csv`, `stops.csv`: made by `scripts/make_tables.py`. All stops are estimated.
- `fares.csv`: prices in COP, read from the scan of the decree. The hours of the higher price are in `scripts/build_gtfs.py`.

## How the lines were drawn

For each run the script looks for the shortest way over the road network that uses the streets of the decree in the given order. Driving on another street counts double, leaving out a street counts as 1,500 m, turning round as 500 m. One-way streets are respected, except on Carrera 36, which is two-way since 2026.

- Avenida 15 of the decree is Avenida Carrera 15 or 16 on the map; Diagonal 6 is Diagonal 5.
- Carrera 4 is closed to southbound buses between Diagonal 4 and Calle 4 (Decreto 045).
- Transversal 21 (route 170) is not on the map; the line follows the old railway there.
- The decree calls the north end of route 10 Calle 33; the feed ends it at the north end of Carrera 17.
- Route 170 reaches the PTAR road over the roundabout at Calle 8, because the map has no crossing in the Variante.
- `sources/places.csv` says for each place whether it is on the map or an estimate.

## How the headways were calculated

Transportes Esmeralda has 60 buses for ten routes: six per route, less one in reserve is five. Most routes are shared with other companies, so this is a rough guess. Headway = (travel times of all runs of the route + a break of a fifth of that, between 10 and 20 minutes) / 5 buses, rounded up to 5 minutes, at least 10. A route with two loops gives each loop this headway.
