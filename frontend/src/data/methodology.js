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
  { level: 'critical', min: 75, className: 'text-rose-300' },
  { level: 'high', min: 60, className: 'text-orange-300' },
  { level: 'moderate', min: 40, className: 'text-amber-200' },
  { level: 'low', min: 0, className: 'text-emerald-300' },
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
      'Higher values generally indicate more vegetation. The demo treats values below 0.20–0.30 as limited vegetation signal.',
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
    title: 'ML & AI',
    port: '8000',
    description:
      'Scores heat priority, identifies drivers, ranks interventions and optionally adds grounded Gemini explanations.',
  },
  {
    number: '03',
    title: 'Command console',
    port: '5173',
    description:
      'Visualises hotspots, zone evidence and a cooling action planner. The browser only calls the ML & AI API.',
  },
]
