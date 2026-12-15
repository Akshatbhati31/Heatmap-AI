# Weather data policy (Phase 2.5)

## Provider and model

Open-Meteo Historical Weather API
(`https://archive-api.open-meteo.com/v1/archive`, free non-commercial
tier, no key required for this volume), explicit `models=era5`.
ERA5-Land was probed first and rejected with evidence: only
temperature/dew-point/RH were non-null (72/72 hourly rows) while
precipitation, shortwave radiation, wind, pressure and cloud cover were
null (0/72) even midday. ERA5 returned all 9 variables non-null (72/72).
Attribution: Open-Meteo / Copernicus ERA5 reanalysis via Open-Meteo.

## Variables (originals retained alongside normalized forms)

| Feature | Provider field | Units (provider -> normalized) | Meaning |
|---|---|---|---|
| air_temp_2m_c | temperature_2m | degC -> degC | 2 m air temperature (NOT land-surface temp) |
| dew_point_2m_c | dew_point_2m | degC -> degC | 2 m dew point |
| relative_humidity_2m_pct | relative_humidity_2m | % -> % | 2 m relative humidity |
| wind_speed_10m_ms | wind_speed_10m | km/h -> m/s (÷3.6) | 10 m wind speed |
| shortwave_radiation_wm2 | shortwave_radiation | W/m2 | mean downwelling shortwave flux over the hour (not accumulated energy) |
| precipitation_mm | precipitation | mm | accumulation over the preceding hour (not a rate beyond that hour) |
| wind_direction_10m_deg | wind_direction_10m | degrees | direction FROM which wind blows; circular — use sin/cos downstream |
| surface_pressure_hpa | surface_pressure | hPa | mean sea-level pressure |
| cloud_cover_pct | cloud_cover | % | total cloud cover |

RH is taken from the provider. If RH were missing, the documented
fallback is the Magnus formula (a=17.27, b=237.7 °C) from T/Td —
implemented and tested but not needed for this archive. ERA5 grid is
~0.25° (~31 km), hourly. Returned coordinates (e.g. 28.5/77.25) and
provider elevation (~232 m) are recorded per query; no undocumented
elevation adjustment is applied. Coarse weather is NOT street-level
measurement; many 100 m cells will share one grid value in Phase 2.6.

## Temporal matching (no future leakage)

Method `most_recent_hourly_floor`: matched weather hour is the latest
hourly timestamp <= the exact Landsat acquisition timestamp (UTC).
Signed difference (weather - satellite, minutes) is always <= 0 and
recorded per row with `future_info_used=false`. Antecedent features use
only preceding windows ending at the matched hour: precipitation sums
24 h/72 h, mean 2 m temperature 24 h, mean shortwave 24 h. Insufficient
or null-containing windows yield `null` (never filled). ERA5 is a
retrospective reanalysis: available for retrospective LST estimation
and spatial prediction, not as a real-time operational forecast input.

## Coverage (measured)

48 matched rows (16 scenes × 3 unique ERA5 cells), 26.4 s elapsed
(first scene cached from the 1-scene probe). Manifest:
`auxiliary-weather-20261215T144326Z.json`.
