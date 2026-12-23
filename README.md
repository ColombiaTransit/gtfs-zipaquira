# GTFS Zipaquirá

GTFS feed for the local buses (*transporte público colectivo*) of Zipaquirá, Colombia: 15 routes in the town and to Barandillas, San Miguel, Pasoancho, Portachuelo and Nazaret.

**Download:** https://github.com/ColombiaTransit/gtfs-zipaquira/releases/latest/download/gtfs-zipaquira.zip

This feed is unofficial. The routes and their streets are from a municipal decree of February 2026. Stops, passing times and headways are estimates, and so are the hours of ten routes. The [release notes](https://github.com/ColombiaTransit/gtfs-zipaquira/releases/latest) list all routes and assumptions.

## Building and releasing

```sh
pip install 'holidays>=0.60,<1'
python scripts/build_gtfs.py
```

This writes `build/gtfs-zipaquira.zip` from the tables in `data/`. The calendar covers three months from the build date; use `--start` for another date. [PROVENANCE.md](data/PROVENANCE.md) describes every table and how it was made.

*Build and validate GTFS* does the same with tests and the MobilityData validator. *Release GTFS* publishes the feed when the data or scripts change on `main`, and every month to extend the calendar. The download address stays the same.

## Changing a route

1. Change the streets in `sources/itineraries.txt`, or the names and hours in `sources/routes.csv`. A place that a line must pass goes in `sources/places.csv`.
2. Run `python scripts/build_lines.py` (needs gcc) and `python scripts/make_tables.py`. The numbers of the stops can change.

## Next steps

- Ask the Secretaría de Transporte y Movilidad for the list of official stops, and the number of buses or the headway of each route.
- Get the departure times of the rural routes 90, 100, 110, 120 and 190. Their streets are in the decree.
- Check the hours of the ten routes that Cootranszipa does not list.
