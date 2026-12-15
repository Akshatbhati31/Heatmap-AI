import { Building2, Droplets, Footprints, Leaf, Route, CircleDot, Sun, TreePine, Trees } from 'lucide-react'

export const ACTION_ICONS = {
  tree_plantation: TreePine,
  urban_parks: Trees,
  green_roofs: Building2,
  cool_roofs: Sun,
  reflective_roads: Route,
  shaded_corridors: Footprints,
  permeable_surfaces: Droplets,
  preserve_canopy: Leaf,
}

export function actionIcon(id) {
  return ACTION_ICONS[id] ?? CircleDot
}
