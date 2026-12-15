# Phase 2.1 handoff (2026-12-15)

State: `recovery/geospatial-phase2` contains the Phase 2.0 recovery commit on
top of `main` (`ba7e9cf`). Frontend is byte-identical to `ba7e9cf`.
Geospatial 31 passed, ml-ai 14 passed, frontend 11/11. Live satellite mode is
code-complete but returns an explicit 501 until a provider is configured;
real acquisition has not been verified against STAC.

## Next steps (Phase 2.1)

1. Verify real satellite acquisition with controlled data: configure a
   Planetary Computer provider via `geospatial/.env.example` (no credentials
   in git), pick one small city/date window, run live analyze, and record
   scene IDs, acquisition dates, cloud coverage and asset provenance.
   Keep downloads small; record failures honestly (no synthetic substitution).
2. Metadata pass: confirm `acquisition_date`, source, data quality and LST
   limitations flow from geospatial → ml-ai narratives → API response on a
   real live run, exactly as the demo path already does.
3. Error-propagation checks: provider unreachable, no scenes in window,
   malformed raster; each must surface as an explicit error, never demo data.

## Deferred to Phase 2.3 (frontend live integration, not started)

- `AnalysisProvider` currently requests `data_mode: "demo"` only; add an
  explicit user/system choice with the same honest labelling.
- `DataProvenance` labels and dashboard copy are hardcoded synthetic; make
  them reflect the actual `data_mode`/metadata returned by the API.
- Live-mode loading/empty/error states in the UI; keep the demo disclosure
  intact whenever synthetic data is shown.

## Deferred indefinitely until data exists (ML)

- No XGBoost or any model training in Phase 2.x. Priority scores remain the
  transparent rule-based heuristic and must stay labelled as such until a
  validated dataset and training pipeline exist.

## Environment notes

- Tests were run in throwaway venvs under
  `%TEMP%\opencode\phase2geo` and `%TEMP%\opencode\phase2ml`
  (system Python 3.14.10). Services for smoke tests were stopped afterwards;
  ports 8000/8001 are free.
- Canonical repo: `E:\Heatmap-AI-main\Heatmap-AI-main`. The nested
  `Heatmap-AI-main\thermal-atlas` copy is not the work tree.
