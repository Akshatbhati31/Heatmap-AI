export const SCORING_WEIGHTS = [
  {
    key: 'land_surface_temp_c',
    label: 'Land-surface temperature',
    weight: 35,
    normalization: '28–45°C · higher is hotter',
    icon: 'thermometer',
  },
  {
    key: 'ndvi',
    label: 'NDVI deficit',
    weight: 20,
    normalization: '0–0.60 · lower is hotter',
    icon: 'leaf',
  },
  {
    key: 'ndbi',
    label: 'NDBI',
    weight: 15,
    normalization: '−0.20–0.60 · higher is hotter',
    icon: 'building',
  },
  {
    key: 'vegetation_pct',
    label: 'Vegetation deficit',
    weight: 15,
    normalization: '0–100% · lower is hotter',
    icon: 'trees',
  },
  {
    key: 'built_up_pct',
    label: 'Built-up cover',
    weight: 15,
    normalization: '0–100% · higher is hotter',
    icon: 'layers',
  },
]

export const PRIORITY_LEVELS = [
  { level: 'critical', min: 75, max: 100 },
  { level: 'high', min: 60, max: 74 },
  { level: 'moderate', min: 40, max: 59 },
  { level: 'low', min: 0, max: 39 },
]

export const METRIC_DEFINITIONS = [
  {
    key: 'lst',
    symbol: 'LST',
    label: 'Land-surface temperature',
    unit: '°C',
    description:
      'The temperature of the land surface as estimated from thermal remote sensing. In this demo the value is illustrative. It is not human-level air temperature and should not be presented as such.',
    interpretation:
      'Higher values indicate hotter surfaces. The demo threshold flags screening candidates at 37°C and 40°C.',
  },
  {
    key: 'ndvi',
    symbol: 'NDVI',
    label: 'Normalized Difference Vegetation Index',
    unit: '',
    description:
      '(NIR − Red) / (NIR + Red). A normalized remote-sensing index associated with green vegetation presence and condition.',
    interpretation:
      'Higher values generally indicate more vegetation. The demo flags NDVI below 0.30 as a vegetation driver and rates values below 0.20 as high severity.',
  },
  {
    key: 'ndbi',
    symbol: 'NDBI',
    label: 'Normalized Difference Built-up Index',
    unit: '',
    description:
      '(SWIR − NIR) / (SWIR + NIR). A normalized index used as a proxy for built-up and impervious surfaces.',
    interpretation:
      'Higher values suggest more built-up surfaces. It is a spectral proxy, not a building-footprint map.',
  },
  {
    key: 'vegetation_pct',
    symbol: 'VEG',
    label: 'Vegetation coverage',
    unit: '%',
    description:
      'Estimated share of a zone covered by vegetation. In the demo dataset this is illustrative and not derived from a real classified raster.',
    interpretation:
      'Lower coverage can mean less shade and evapotranspiration. Land availability is not implied.',
  },
  {
    key: 'built_up_pct',
    symbol: 'BUILT',
    label: 'Built-up coverage',
    unit: '%',
    description:
      'Estimated share of a zone covered by buildings, roads and other impervious surfaces. In the demo dataset this is illustrative.',
    interpretation:
      'Higher coverage can increase heat storage and reduce evaporative cooling, but the relationship is context-dependent.',
  },
]

export const INTERVENTION_TYPES = {
  tree_plantation: {
    label: 'Tree planting',
    summary: 'Add canopy and shade where planting space, water and maintenance exist.',
  },
  urban_parks: {
    label: 'Urban parks',
    summary: 'Create or expand green refuge areas, subject to land availability.',
  },
  green_roofs: {
    label: 'Green roofs',
    summary: 'Add vegetated roof area without using ground-level land.',
  },
  cool_roofs: {
    label: 'Cool roofs',
    summary: 'Increase roof reflectivity on suitable buildings.',
  },
  reflective_roads: {
    label: 'Reflective roads',
    summary: 'Use high-albedo paving on selected roads and test glare and durability.',
  },
  shaded_corridors: {
    label: 'Shaded corridors',
    summary: 'Improve thermal comfort along priority walking routes.',
  },
  permeable_surfaces: {
    label: 'Permeable surfaces',
    summary: 'Replace selected paving; heat co-benefits should not be overstated.',
  },
  preserve_canopy: {
    label: 'Protect canopy',
    summary: 'Maintain existing vegetation that is already providing cooling benefits.',
  },
}

export const LIMITATIONS = [
  'The default dataset is synthetic and illustrative. It is not satellite-observed and does not describe real neighbourhoods.',
  'Land-surface temperature is not air temperature, thermal comfort or human heat exposure.',
  'The score is a transparent screening heuristic, not a trained model or a causal estimate.',
  'A single snapshot does not capture day/night differences, seasons or heatwave conditions.',
  'Land availability, tenure, water supply, structural suitability and implementation costs are not assessed.',
  'Gemini is optional. Explanations fall back to deterministic text when it is unavailable.',
  'Results are not decision-grade. Field validation and local expertise are required before implementation.',
]

export const PIPELINE_STEPS = [
  {
    number: '01',
    title: 'Geospatial',
    port: '8001',
    description:
      'Builds demo polygons and environmental measurements behind a provider interface ready for real satellite data.',
  },
  {
    number: '02',
    title: 'Analysis API',
    port: '8000',
    description:
      'Scores heat priority, identifies drivers, ranks interventions and optionally adds grounded Gemini explanations.',
  },
  {
    number: '03',
    title: 'Web console',
    port: '5173',
    description:
      'Visualises hotspots, zone evidence and a cooling action planner. The browser only calls the analysis API.',
  },
]

// Trigger rules published by the analysis service (scoring v1.0.0).
export const INTERVENTION_TRIGGERS = [
  { id: 'tree_plantation', trigger: 'NDVI < 0.30 or vegetation cover < 35%' },
  { id: 'urban_parks', trigger: 'Vegetation < 35% and built-up < 85%' },
  { id: 'green_roofs', trigger: 'Built-up ≥ 45% and NDBI ≥ 0.10' },
  { id: 'cool_roofs', trigger: 'Built-up ≥ 45% and LST ≥ 35°C' },
  { id: 'reflective_roads', trigger: 'Built-up ≥ 50% and LST ≥ 36°C' },
  { id: 'shaded_corridors', trigger: 'Built-up ≥ 55% and LST ≥ 36°C' },
  { id: 'permeable_surfaces', trigger: 'Built-up ≥ 50%' },
  { id: 'preserve_canopy', trigger: 'Vegetation cover ≥ 40%' },
]

// Normalisation ranges from API_CONTRACT.md §5, used for scale bars.
export const METRIC_RANGES = {
  land_surface_temp_c: { min: 28, max: 45, direction: 'higher_is_hotter' },
  ndvi: { min: 0, max: 0.6, direction: 'lower_is_hotter' },
  ndbi: { min: -0.2, max: 0.6, direction: 'higher_is_hotter' },
  vegetation_pct: { min: 0, max: 100, direction: 'lower_is_hotter' },
  built_up_pct: { min: 0, max: 100, direction: 'higher_is_hotter' },
}
