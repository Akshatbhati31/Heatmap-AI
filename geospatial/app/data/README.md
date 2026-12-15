# Demo data

`demo_zones.json` defines a configurable synthetic test area. It contains:

- six clearly labelled sample zones,
- polygon grid geometry parameters,
- illustrative LST, NDVI, NDBI, vegetation and built-up values.

The data is **synthetic**. It is not satellite-observed and does not describe real
neighbourhoods. The grid is centred near Delhi only to provide land context on the
map. The configured centre can be changed with `DEMO_CENTER_LAT` and
`DEMO_CENTER_LON`.

A future real-data provider must implement `SatelliteDataProvider` in
`app/services/satellite.py` and return the same `SatelliteDataset` shape. It should
also record the actual acquisition date, provider, and quality flags.
