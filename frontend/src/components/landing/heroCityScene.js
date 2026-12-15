import * as THREE from 'three'
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js'
import { THERMAL_STEPS, nightMix, smoothstep } from './stageMath'

/**
 * Illustrative architectural massing model for the landing page.
 *
 * Everything here is procedural and seeded: street hierarchy, a river, a
 * dense core grading to low-rise edges, parks and street trees. It is NOT
 * derived from satellite data and shows no measured temperatures. The
 * "thermal" reading is an illustrative field computed from the model's own
 * built-up, paved, canopy and water cover.
 *
 * Stages (progress 0..1):
 *   0    Massing   plaster model in daylight
 *   1/3  Surface   night reading, illustrative surface-heat raster and roofs
 *   2/3  Signals   built-up versus canopy cover
 *   1    Cooling   illustrative interventions placed on the hottest cells
 */

const BOARD_W = 40
const BOARD_D = 28
const HALF_W = BOARD_W / 2
const HALF_D = BOARD_D / 2
const CELL = 0.625
const COLS = Math.round(BOARD_W / CELL)
const ROWS = Math.round(BOARD_D / CELL)

const THERMAL_RAMP = THERMAL_STEPS

const COLORS = {
  plaster: '#EEF0EE',
  plasterShade: '#E3E7E5',
  board: '#D7DCDA',
  road: '#C3CAC8',
  avenue: '#BAC2C0',
  park: '#C9D3C4',
  water: '#A7BABB',
  slabSide: '#2A3235',
  treeModel: '#C6D1C1',
  treeLive: '#3E7247',
  nightWall: '#1A2226',
  coolRoof: '#FAFCFB',
  greenRoof: '#6F9A62',
}

const clamp01 = (v) => Math.min(1, Math.max(0, v))
const lerp = (a, b, t) => a + (b - a) * t

function mulberry32(seed) {
  let a = seed
  return () => {
    a |= 0
    a = (a + 0x6d2b79f5) | 0
    let t = Math.imul(a ^ (a >>> 15), 1 | a)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

function rampColor(stops, t, target = new THREE.Color()) {
  const x = clamp01(t) * (stops.length - 1)
  const i = Math.min(stops.length - 2, Math.floor(x))
  return target.set(stops[i]).lerp(new THREE.Color(stops[i + 1]), x - i)
}


const riverZ = (x) => 7.6 + 2.1 * Math.sin(x * 0.15 + 0.7)
const RIVER_HALF = 1.25

// ---------------------------------------------------------------------------
// City plan
// ---------------------------------------------------------------------------

function intervals(start, end, block, street, avenue, every) {
  const out = []
  let pos = start
  let i = 0
  while (pos + block * 0.6 < end) {
    const size = Math.min(block, end - pos)
    out.push({ a: pos, b: pos + size, i })
    pos += size + ((i + 1) % every === 0 ? avenue : street)
    i += 1
  }
  return out
}

function buildPlan(random, compact) {
  const xs = intervals(-HALF_W + 0.9, HALF_W - 0.9, 3.3, 0.85, 1.7, 3)
  const zs = intervals(-HALF_D + 0.9, HALF_D - 0.9, 3.0, 0.85, 1.7, 3)
  const core = { x: -3.5, z: -1.5 }

  const blocks = []
  const parks = []
  xs.forEach((ix) => {
    zs.forEach((iz) => {
      const cx = (ix.a + ix.b) / 2
      const cz = (iz.a + iz.b) / 2
      let touchesRiver = false
      for (let s = 0; s <= 6; s += 1) {
        const x = lerp(ix.a, ix.b, s / 6)
        const rz = riverZ(x)
        if (iz.b > rz - RIVER_HALF - 0.7 && iz.a < rz + RIVER_HALF + 0.7) touchesRiver = true
      }
      if (touchesRiver) return
      const rect = { x0: ix.a, x1: ix.b, z0: iz.a, z1: iz.b, cx, cz }
      const isPark =
        (Math.abs(cx - 7.8) < 2.6 && Math.abs(cz + 4.2) < 2.2) ||
        (Math.abs(cx + 14.5) < 2 && Math.abs(cz + 9.6) < 2) ||
        (Math.abs(cx - 15.2) < 2 && Math.abs(cz - 0.6) < 1.8)
      if (isPark) parks.push(rect)
      else blocks.push(rect)
    })
  })

  // Subdivide blocks into lots with setbacks.
  const lots = []
  const split = (r, depth) => {
    const w = r.x1 - r.x0
    const d = r.z1 - r.z0
    if (depth === 0 || (w < 1.4 && d < 1.4)) {
      lots.push(r)
      return
    }
    const alongX = w > d ? random() < 0.85 : random() < 0.15
    const t = 0.38 + random() * 0.24
    if (alongX && w > 1.4) {
      const m = lerp(r.x0, r.x1, t)
      split({ ...r, x1: m }, depth - 1)
      split({ ...r, x0: m }, depth - 1)
    } else if (d > 1.4) {
      const m = lerp(r.z0, r.z1, t)
      split({ ...r, z1: m }, depth - 1)
      split({ ...r, z0: m }, depth - 1)
    } else lots.push(r)
  }

  blocks.forEach((b) => {
    const dist = Math.hypot(b.cx - core.x, (b.cz - core.z) * 1.15)
    b.dist = dist
    split({ x0: b.x0, x1: b.x1, z0: b.z0, z1: b.z1 }, dist < 7 ? 1 : random() < 0.5 ? 2 : 3)
  })

  const buildings = []
  lots.forEach((lot) => {
    const set = 0.14
    const x0 = lot.x0 + set
    const x1 = lot.x1 - set
    const z0 = lot.z0 + set
    const z1 = lot.z1 - set
    const w = x1 - x0
    const d = z1 - z0
    if (w < 0.35 || d < 0.35) return
    if (compact && random() < 0.18) return
    const cx = (x0 + x1) / 2
    const cz = (z0 + z1) / 2
    const dist = Math.hypot(cx - core.x, (cz - core.z) * 1.15)
    let h
    if (dist < 6.5) h = 3.4 + random() * 5.6
    else if (dist < 12) h = 1.2 + random() * 2.3
    else h = 0.45 + random() * 1.05
    if (random() < 0.06) h *= 1.5

    if (dist < 7.5 && h > 4 && w > 1 && d > 1) {
      // Podium + tower.
      buildings.push({ x: cx, z: cz, w, d, h: 0.7 + random() * 0.4, podium: true })
      const tw = w * (0.5 + random() * 0.15)
      const td = d * (0.5 + random() * 0.15)
      buildings.push({ x: cx + (random() - 0.5) * (w - tw) * 0.6, z: cz + (random() - 0.5) * (d - td) * 0.6, w: tw, d: td, h })
    } else {
      buildings.push({ x: cx, z: cz, w, d, h })
    }
  })

  return { xs, zs, blocks, parks, buildings }
}

// ---------------------------------------------------------------------------
// Cover grid and illustrative heat field
// ---------------------------------------------------------------------------

function cellOf(x, z) {
  return {
    c: Math.min(COLS - 1, Math.max(0, Math.floor((x + HALF_W) / CELL))),
    r: Math.min(ROWS - 1, Math.max(0, Math.floor((z + HALF_D) / CELL))),
  }
}

function buildCover(plan, trees) {
  const n = COLS * ROWS
  const built = new Float32Array(n)
  const water = new Float32Array(n)
  const canopy = new Float32Array(n)
  const paved = new Float32Array(n)

  for (let r = 0; r < ROWS; r += 1) {
    for (let c = 0; c < COLS; c += 1) {
      const x = -HALF_W + (c + 0.5) * CELL
      const z = -HALF_D + (r + 0.5) * CELL
      const i = r * COLS + c
      const dr = Math.abs(z - riverZ(x))
      water[i] = dr < RIVER_HALF ? 1 : 0
      const inBlock = plan.blocks.some((b) => x > b.x0 && x < b.x1 && z > b.z0 && z < b.z1)
      const inPark = plan.parks.some((b) => x > b.x0 && x < b.x1 && z > b.z0 && z < b.z1)
      const bank = dr >= RIVER_HALF && dr < RIVER_HALF + 1.4
      paved[i] = water[i] || inPark || bank ? 0 : inBlock ? 0.35 : 1
      if (inPark || bank) canopy[i] = Math.max(canopy[i], 0.45)
    }
  }
  plan.buildings.forEach((b) => {
    const a = cellOf(b.x - b.w / 2, b.z - b.d / 2)
    const z = cellOf(b.x + b.w / 2, b.z + b.d / 2)
    for (let r = a.r; r <= z.r; r += 1) {
      for (let c = a.c; c <= z.c; c += 1) {
        const i = r * COLS + c
        built[i] = Math.min(1, built[i] + 0.55 + Math.min(0.45, b.h / 10))
      }
    }
  })
  trees.forEach((t) => {
    const { c, r } = cellOf(t.x, t.z)
    canopy[r * COLS + c] = Math.min(1, canopy[r * COLS + c] + 0.5 * t.s)
  })

  // Illustrative heat: built and paved surfaces warm, canopy and water cool.
  const raw = new Float32Array(n)
  for (let i = 0; i < n; i += 1) {
    raw[i] = 0.5 * built[i] + 0.4 * paved[i] - 0.55 * canopy[i] - 0.9 * water[i]
  }
  const heat = new Float32Array(n)
  let min = Infinity
  let max = -Infinity
  for (let r = 0; r < ROWS; r += 1) {
    for (let c = 0; c < COLS; c += 1) {
      let sum = 0
      let weight = 0
      for (let dr = -2; dr <= 2; dr += 1) {
        for (let dc = -2; dc <= 2; dc += 1) {
          const rr = r + dr
          const cc = c + dc
          if (rr < 0 || cc < 0 || rr >= ROWS || cc >= COLS) continue
          const w = dr === 0 && dc === 0 ? 3 : 1 / (Math.abs(dr) + Math.abs(dc))
          sum += raw[rr * COLS + cc] * w
          weight += w
        }
      }
      const v = sum / weight
      heat[r * COLS + c] = v
      min = Math.min(min, v)
      max = Math.max(max, v)
    }
  }
  for (let i = 0; i < n; i += 1) heat[i] = (heat[i] - min) / (max - min || 1)
  return { built, water, canopy, paved, heat }
}

function sampleHeat(cover, x, z) {
  const { c, r } = cellOf(x, z)
  return cover.heat[r * COLS + c]
}

// ---------------------------------------------------------------------------
// Textures
// ---------------------------------------------------------------------------

function boardTexture(plan, renderer) {
  const scale = 26
  const canvas = document.createElement('canvas')
  canvas.width = BOARD_W * scale
  canvas.height = BOARD_D * scale
  const ctx = canvas.getContext('2d')
  const px = (x) => (x + HALF_W) * scale
  const pz = (z) => (z + HALF_D) * scale

  ctx.fillStyle = COLORS.avenue
  ctx.fillRect(0, 0, canvas.width, canvas.height)
  ctx.fillStyle = COLORS.road
  plan.xs.forEach((ix) => {
    plan.zs.forEach((iz) => {
      ctx.fillRect(px(ix.a) - 0.42 * scale, pz(iz.a) - 0.42 * scale, (ix.b - ix.a + 0.84) * scale, (iz.b - iz.a + 0.84) * scale)
    })
  })
  ctx.fillStyle = COLORS.board
  plan.blocks.forEach((b) => ctx.fillRect(px(b.x0), pz(b.z0), (b.x1 - b.x0) * scale, (b.z1 - b.z0) * scale))
  ctx.fillStyle = COLORS.park
  plan.parks.forEach((b) => ctx.fillRect(px(b.x0), pz(b.z0), (b.x1 - b.x0) * scale, (b.z1 - b.z0) * scale))

  // River banks (park) and water.
  for (let i = 0; i <= canvas.width; i += 2) {
    const x = i / scale - HALF_W
    const z = riverZ(x)
    ctx.fillStyle = COLORS.park
    ctx.fillRect(i, pz(z - RIVER_HALF - 1.3), 2, (RIVER_HALF + 1.3) * 2 * scale)
    ctx.fillStyle = COLORS.water
    ctx.fillRect(i, pz(z - RIVER_HALF), 2, RIVER_HALF * 2 * scale)
  }

  const texture = new THREE.CanvasTexture(canvas)
  texture.colorSpace = THREE.SRGBColorSpace
  texture.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy?.() ?? 1)
  return texture
}

function rasterTexture(values, colorFor) {
  const canvas = document.createElement('canvas')
  const s = 8
  canvas.width = COLS * s
  canvas.height = ROWS * s
  const ctx = canvas.getContext('2d')
  ctx.fillStyle = '#0E1417'
  ctx.fillRect(0, 0, canvas.width, canvas.height)
  const color = new THREE.Color()
  for (let r = 0; r < ROWS; r += 1) {
    for (let c = 0; c < COLS; c += 1) {
      colorFor(values, r * COLS + c, color)
      ctx.fillStyle = `#${color.getHexString()}`
      ctx.fillRect(c * s, r * s, s - 1, s - 1)
    }
  }
  const texture = new THREE.CanvasTexture(canvas)
  texture.colorSpace = THREE.SRGBColorSpace
  texture.magFilter = THREE.NearestFilter
  texture.minFilter = THREE.LinearMipmapLinearFilter
  return texture
}

// ---------------------------------------------------------------------------
// Scene
// ---------------------------------------------------------------------------

export function createHeroCity({ canvas, container, reducedMotion = false, onFrame }) {
  const compact = container.clientWidth < 700
  const random = mulberry32(20261215)
  const disposables = []
  const track = (r) => {
    disposables.push(r)
    return r
  }

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: 'high-performance' })
  renderer.setClearColor(0x000000, 0)
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, compact ? 1.5 : 1.75))
  renderer.outputColorSpace = THREE.SRGBColorSpace
  renderer.toneMapping = THREE.NeutralToneMapping
  renderer.toneMappingExposure = 1.0
  renderer.shadowMap.enabled = true
  renderer.shadowMap.type = THREE.PCFShadowMap

  const scene = new THREE.Scene()
  // A soft studio environment, baked once into a small PMREM, gives roofs and
  // facades a believable specular edge (the same optics as the glass UI).
  const pmrem = new THREE.PMREMGenerator(renderer)
  const roomEnv = new RoomEnvironment()
  const envMap = pmrem.fromScene(roomEnv, 0.04).texture
  roomEnv.traverse((o) => {
    o.geometry?.dispose()
    o.material?.dispose?.()
  })
  pmrem.dispose()
  scene.environment = envMap
  scene.environmentIntensity = 0.18
  const camera = new THREE.PerspectiveCamera(compact ? 30 : 24, 1, 1, 400)

  // Lights
  const hemi = new THREE.HemisphereLight('#F2F6F5', '#8E9896', 1.5)
  scene.add(hemi)
  const sun = new THREE.DirectionalLight('#FFF3E4', 2.6)
  sun.position.set(-22, 34, 16)
  sun.castShadow = true
  sun.shadow.mapSize.set(compact ? 1024 : 2048, compact ? 1024 : 2048)
  sun.shadow.camera.left = -26
  sun.shadow.camera.right = 26
  sun.shadow.camera.top = 22
  sun.shadow.camera.bottom = -22
  sun.shadow.camera.near = 5
  sun.shadow.camera.far = 90
  sun.shadow.bias = -0.0004
  sun.shadow.normalBias = 0.02
  sun.shadow.radius = 4
  scene.add(sun)

  const model = new THREE.Group()
  scene.add(model)

  // Plan + trees
  const plan = buildPlan(random, compact)
  const trees = []
  plan.parks.forEach((p) => {
    const count = Math.round(((p.x1 - p.x0) * (p.z1 - p.z0)) / 0.9)
    for (let i = 0; i < count; i += 1) {
      trees.push({ x: lerp(p.x0 + 0.3, p.x1 - 0.3, random()), z: lerp(p.z0 + 0.3, p.z1 - 0.3, random()), s: 0.75 + random() * 0.5, added: false })
    }
  })
  for (let x = -HALF_W + 0.8; x < HALF_W - 0.8; x += compact ? 1.2 : 0.8) {
    const z = riverZ(x)
    const side = random() < 0.5 ? -1 : 1
    trees.push({ x, z: z + side * (RIVER_HALF + 0.45 + random() * 0.5), s: 0.7 + random() * 0.4, added: false })
  }
  const cover = buildCover(plan, trees)

  // Street trees planted in the cooling stage along hot avenues.
  const candidates = []
  plan.xs.forEach((ix, n) => {
    if ((n + 1) % 3 !== 0) return
    const x = ix.b + 0.85
    for (let z = -HALF_D + 1; z < HALF_D - 1; z += 0.9) {
      if (Math.abs(z - riverZ(x)) < RIVER_HALF + 1.2) continue
      candidates.push({ x: x - 0.45, z }, { x: x + 0.45, z })
    }
  })
  plan.zs.forEach((iz, n) => {
    if ((n + 1) % 3 !== 0) return
    const z = iz.b + 0.85
    for (let x = -HALF_W + 1; x < HALF_W - 1; x += 0.9) {
      if (Math.abs(z - riverZ(x)) < RIVER_HALF + 1.2) continue
      candidates.push({ x, z: z - 0.45 }, { x, z: z + 0.45 })
    }
  })
  candidates
    .map((c) => ({ ...c, heat: sampleHeat(cover, c.x, c.z) }))
    .filter((c) => c.heat > 0.55)
    .slice(0, compact ? 60 : 140)
    .forEach((c) => trees.push({ x: c.x, z: c.z, s: 0.62 + random() * 0.25, added: true }))

  // Board
  const slab = new THREE.Mesh(
    track(new THREE.BoxGeometry(BOARD_W + 1.2, 1.1, BOARD_D + 1.2)),
    track(new THREE.MeshStandardMaterial({ color: COLORS.slabSide, roughness: 0.85 })),
  )
  slab.position.y = -0.56
  slab.receiveShadow = true
  model.add(slab)

  const boardMat = track(new THREE.MeshStandardMaterial({ map: track(boardTexture(plan, renderer)), roughness: 0.95 }))
  const board = new THREE.Mesh(track(new THREE.PlaneGeometry(BOARD_W, BOARD_D)), boardMat)
  board.rotation.x = -Math.PI / 2
  board.receiveShadow = true
  model.add(board)

  const thermalTex = track(rasterTexture(cover.heat, (v, i, color) => rampColor(THERMAL_RAMP, v[i], color)))
  const signalTex = track(
    rasterTexture(cover, (cv, i, color) => {
      if (cv.water[i]) return color.set('#1F3A40')
      const veg = clamp01(cv.canopy[i])
      const built = clamp01(cv.built[i] * 0.7 + cv.paved[i] * 0.4)
      if (veg > built) return color.set('#2F6B3E').lerp(new THREE.Color('#57A06A'), veg)
      return color.set('#3A4246').lerp(new THREE.Color('#C9C3B4'), built)
    }),
  )
  const rasterGeo = track(new THREE.PlaneGeometry(BOARD_W, BOARD_D))
  const thermalMat = track(new THREE.MeshBasicMaterial({ map: thermalTex, transparent: true, opacity: 0, depthWrite: false }))
  const signalMat = track(new THREE.MeshBasicMaterial({ map: signalTex, transparent: true, opacity: 0, depthWrite: false }))
  const thermal = new THREE.Mesh(rasterGeo, thermalMat)
  thermal.rotation.x = -Math.PI / 2
  thermal.position.y = 0.012
  const signal = new THREE.Mesh(rasterGeo, signalMat)
  signal.rotation.x = -Math.PI / 2
  signal.position.y = 0.014
  model.add(thermal, signal)

  // Buildings (instanced). Instance colour drives an emissive term at night.
  const box = track(new THREE.BoxGeometry(1, 1, 1))
  box.translate(0, 0.5, 0)
  const uniforms = { uGlow: { value: 0 } }
  const buildingMat = track(new THREE.MeshStandardMaterial({ color: '#FFFFFF', roughness: 0.78, metalness: 0 }))
  buildingMat.onBeforeCompile = (shader) => {
    shader.uniforms.uGlow = uniforms.uGlow
    // vUp is the object-space normal's y: 1 on roofs, 0 on walls. Only roofs glow,
    // the way an overhead thermal image reads.
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nvarying float vUp;')
      .replace('#include <beginnormal_vertex>', '#include <beginnormal_vertex>\nvUp = objectNormal.y;')
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform float uGlow;\nvarying float vUp;')
      .replace(
        '#include <emissivemap_fragment>',
        '#include <emissivemap_fragment>\n#ifdef USE_INSTANCING_COLOR\n totalEmissiveRadiance += vColor * uGlow * smoothstep(0.5, 0.95, vUp);\n#endif',
      )
  }
  const buildings = plan.buildings.map((b) => ({ ...b, heat: sampleHeat(cover, b.x, b.z) }))
  const buildingMesh = new THREE.InstancedMesh(box, buildingMat, buildings.length)
  buildingMesh.castShadow = true
  buildingMesh.receiveShadow = true
  const dummy = new THREE.Object3D()
  buildings.forEach((b, i) => {
    dummy.position.set(b.x, 0, b.z)
    dummy.scale.set(b.w, b.h, b.d)
    dummy.updateMatrix()
    buildingMesh.setMatrixAt(i, dummy.matrix)
  })
  model.add(buildingMesh)

  // Rooftop plant (instanced).
  const units = []
  buildings.forEach((b) => {
    if (b.podium || b.w * b.d < 1.1 || b.h < 1) return
    const n = 1 + Math.floor(random() * 2)
    for (let k = 0; k < n; k += 1) {
      units.push({ x: b.x + (random() - 0.5) * b.w * 0.5, z: b.z + (random() - 0.5) * b.d * 0.5, y: b.h, w: 0.22 + random() * 0.2, d: 0.18 + random() * 0.2, h: 0.12 + random() * 0.12 })
    }
  })
  const unitMat = track(new THREE.MeshStandardMaterial({ color: COLORS.plasterShade, roughness: 0.9 }))
  const unitMesh = new THREE.InstancedMesh(box, unitMat, units.length)
  unitMesh.castShadow = true
  units.forEach((u, i) => {
    dummy.position.set(u.x, u.y, u.z)
    dummy.scale.set(u.w, u.h, u.d)
    dummy.updateMatrix()
    unitMesh.setMatrixAt(i, dummy.matrix)
  })
  model.add(unitMesh)

  // Cool roofs and green roofs on the hottest large flat roofs.
  const roofs = buildings
    .filter((b) => !b.podium && b.w * b.d > 0.9 && b.heat > 0.5)
    .sort((a, b) => b.heat - a.heat)
    .slice(0, compact ? 26 : 60)
  const roofMat = track(new THREE.MeshStandardMaterial({ color: '#FFFFFF', roughness: 0.42 }))
  const roofMesh = new THREE.InstancedMesh(box, roofMat, Math.max(1, roofs.length))
  roofMesh.count = roofs.length
  roofs.forEach((b, i) => {
    roofMesh.setColorAt(i, new THREE.Color(i % 3 === 0 ? COLORS.greenRoof : COLORS.coolRoof))
  })
  model.add(roofMesh)

  // Trees: low-poly canopies on short trunks.
  const canopyGeo = track(new THREE.IcosahedronGeometry(0.32, 1))
  const trunkGeo = track(new THREE.CylinderGeometry(0.035, 0.05, 0.36, 5))
  trunkGeo.translate(0, 0.18, 0)
  const canopyMat = track(new THREE.MeshStandardMaterial({ color: COLORS.treeModel, roughness: 0.9, flatShading: true }))
  const trunkMat = track(new THREE.MeshStandardMaterial({ color: '#9AA39F', roughness: 0.9 }))
  const canopyMesh = new THREE.InstancedMesh(canopyGeo, canopyMat, trees.length)
  const trunkMesh = new THREE.InstancedMesh(trunkGeo, trunkMat, trees.length)
  canopyMesh.castShadow = true
  trunkMesh.castShadow = true
  model.add(canopyMesh, trunkMesh)

  // ---------- state ----------
  let progress = 0
  const current = { az: 0, el: 0, dist: 0, offset: 0, lift: 0 }
  const target = { ...current }
  const pointer = { x: 0, y: 0, tx: 0, ty: 0 }
  let lastPaint = -1
  const tmp = new THREE.Color()
  const tmp2 = new THREE.Color()

  // Fit the board into the free area to the right of the page copy. `textW` is the
  // width the copy column needs at that stage; the board is pushed right and pulled
  // back until it clears the copy. Board width on screen is roughly height * 160 / dist (measured at the hero angle).
  const fitBoard = (textW, baseDist) => {
    const width = container.clientWidth
    const height = container.clientHeight
    if (compact || width < 1024 || !height) return { offset: 0, dist: baseDist * (compact ? 0.92 : 1) }
    const textRight = Math.max(0, (width - 1440) / 2) + 40 + textW + 40
    const free = Math.max(240, width - textRight - 32)
    const boardW = (height * 160) / baseDist
    const dist = baseDist * Math.max(1, boardW / free)
    const offset = (textRight + free / 2 - width / 2) / width
    return { offset: Math.max(0, offset), dist }
  }

  const cameraFor = (p) => {
    // Keyframes per stage: azimuth, elevation (deg), distance, copy column width (px).
    const keys = [
      { az: -38, el: 34, dist: 112, textW: 540 },
      { az: -24, el: 58, dist: 108, textW: 380 },
      { az: -10, el: 52, dist: 106, textW: 380 },
      { az: -44, el: 30, dist: 108, textW: 380 },
    ]
    const s = clamp01(p) * 3
    const i = Math.min(2, Math.floor(s))
    const t = smoothstep(0, 1, s - i)
    const a = fitBoard(keys[i].textW, keys[i].dist)
    const b = fitBoard(keys[i + 1].textW, keys[i + 1].dist)
    return {
      az: lerp(keys[i].az, keys[i + 1].az, t),
      el: lerp(keys[i].el, keys[i + 1].el, t),
      dist: lerp(a.dist, b.dist, t),
      offset: lerp(a.offset, b.offset, t),
    }
  }

  const paint = () => {
    const s = progress * 3
    const night = nightMix(progress)
    const thermalW = smoothstep(0.12, 0.3, progress) * (1 - smoothstep(0.42, 0.58, progress))
    const signalW = smoothstep(0.45, 0.6, progress) * (1 - smoothstep(0.76, 0.9, progress))
    const coolW = smoothstep(0.8, 0.96, progress)

    thermalMat.opacity = Math.max(thermalW * 0.96, coolW * 0.16)
    signalMat.opacity = signalW * 0.92
    boardMat.color.set('#FFFFFF').lerp(tmp.set('#5F6A6E'), night)

    hemi.intensity = lerp(1.5, 0.32, night)
    scene.environmentIntensity = lerp(0.18, 0.03, night)
    hemi.color.set('#F2F6F5').lerp(tmp.set('#8FA3AA'), night)
    sun.intensity = lerp(2.6, 0.45, night)
    sun.color.set('#FFF3E4').lerp(tmp.set('#B8C8D2'), night)
    uniforms.uGlow.value = thermalW * 1.25

    buildings.forEach((b, i) => {
      tmp.set(i % 7 === 0 ? COLORS.plasterShade : COLORS.plaster)
      tmp.lerp(tmp2.set(COLORS.nightWall), night * 0.9)
      if (thermalW > 0) tmp.lerp(rampColor(THERMAL_RAMP, b.heat * 0.92 + 0.08, tmp2), thermalW)
      if (signalW > 0) {
        const builtTone = tmp2.set('#4A5357').lerp(new THREE.Color('#BDB7A8'), clamp01(b.h / 7))
        tmp.lerp(builtTone, signalW * 0.85)
      }
      buildingMesh.setColorAt(i, tmp)
    })
    buildingMesh.instanceColor.needsUpdate = true

    canopyMat.color
      .set(COLORS.treeModel)
      .lerp(tmp.set('#244A30'), thermalW)
      .lerp(tmp2.set('#5DB070'), signalW)
      .lerp(tmp2.set(COLORS.treeLive), coolW * 0.85)

    roofs.forEach((b, i) => {
      const grow = coolW
      dummy.position.set(b.x, b.h, b.z)
      dummy.scale.set(b.w * 0.86 * Math.max(0.001, grow), 0.06, b.d * 0.86 * Math.max(0.001, grow))
      dummy.updateMatrix()
      roofMesh.setMatrixAt(i, dummy.matrix)
    })
    roofMesh.instanceMatrix.needsUpdate = true
    roofMesh.visible = coolW > 0.001

    trees.forEach((t, i) => {
      const g = t.added ? Math.max(0.001, coolW) : 1
      const sc = t.s * g
      dummy.position.set(t.x, 0.3 * sc + 0.22 * g, t.z)
      dummy.scale.set(sc, sc * 1.15, sc)
      dummy.rotation.set(0, i * 1.37, 0)
      dummy.updateMatrix()
      canopyMesh.setMatrixAt(i, dummy.matrix)
      dummy.position.set(t.x, 0, t.z)
      dummy.scale.set(g, g, g)
      dummy.updateMatrix()
      trunkMesh.setMatrixAt(i, dummy.matrix)
      dummy.rotation.set(0, 0, 0)
    })
    canopyMesh.instanceMatrix.needsUpdate = true
    trunkMesh.instanceMatrix.needsUpdate = true
  }

  const applyCamera = () => {
    const az = THREE.MathUtils.degToRad(current.az + pointer.x * 4)
    const el = THREE.MathUtils.degToRad(current.el - pointer.y * 3)
    camera.position.set(
      Math.sin(az) * Math.cos(el) * current.dist,
      Math.sin(el) * current.dist,
      Math.cos(az) * Math.cos(el) * current.dist,
    )
    camera.lookAt(0, 0.6, 0)
    const width = container.clientWidth
    const height = container.clientHeight
    if (current.offset > 0.001) camera.setViewOffset(width, height, -width * current.offset, 0, width, height)
    else camera.clearViewOffset()
  }

  const resize = () => {
    const width = container.clientWidth
    const height = container.clientHeight
    if (!width || !height) return
    renderer.setSize(width, height, false)
    camera.aspect = width / height
    // Keep the whole board in frame on narrow viewports.
    camera.fov = width / height < 1 ? 40 : compact ? 30 : 24
    camera.updateProjectionMatrix()
    dirty = true
  }

  let dirty = true
  const settle = (k) => {
    let moving = false
    for (const key of Object.keys(current)) {
      const delta = target[key] - current[key]
      if (Math.abs(delta) > 0.0005) {
        current[key] += delta * k
        moving = true
      } else current[key] = target[key]
    }
    const pdx = pointer.tx - pointer.x
    const pdy = pointer.ty - pointer.y
    if (Math.abs(pdx) > 0.0005 || Math.abs(pdy) > 0.0005) {
      pointer.x += pdx * 0.06
      pointer.y += pdy * 0.06
      moving = true
    }
    return moving
  }

  const renderNow = () => {
    if (progress !== lastPaint) {
      paint()
      lastPaint = progress
    }
    applyCamera()
    renderer.render(scene, camera)
    onFrame?.()
  }

  const setProgress = (value) => {
    progress = clamp01(value)
    Object.assign(target, cameraFor(progress))
    dirty = true
    if (reducedMotion) {
      Object.assign(current, target)
      renderNow()
    }
  }

  // Pointer parallax (subtle; disabled for reduced motion).
  const onPointerMove = (event) => {
    const rect = container.getBoundingClientRect()
    pointer.tx = (event.clientX - rect.left) / rect.width - 0.5
    pointer.ty = (event.clientY - rect.top) / rect.height - 0.5
    dirty = true
  }
  const onPointerLeave = () => {
    pointer.tx = 0
    pointer.ty = 0
    dirty = true
  }
  if (!reducedMotion) {
    window.addEventListener('pointermove', onPointerMove, { passive: true })
    document.addEventListener('pointerleave', onPointerLeave)
  }

  // Render only while visible and while something is still moving.
  let running = false
  let visible = true
  const frame = () => {
    const moving = settle(0.075)
    if (dirty || moving) {
      renderNow()
      dirty = false
    }
  }
  const start = () => {
    if (running || reducedMotion) return
    running = true
    renderer.setAnimationLoop(frame)
  }
  const stop = () => {
    running = false
    renderer.setAnimationLoop(null)
  }
  const io = new IntersectionObserver(
    ([entry]) => {
      visible = entry.isIntersecting
      if (visible && !document.hidden) start()
      else stop()
    },
    { rootMargin: '100px' },
  )
  io.observe(container)
  const onVisibility = () => (document.hidden ? stop() : visible && start())
  document.addEventListener('visibilitychange', onVisibility)
  const ro = new ResizeObserver(() => {
    Object.assign(target, cameraFor(progress))
    resize()
    if (reducedMotion) {
      Object.assign(current, target)
      renderNow()
    }
  })
  ro.observe(container)

  Object.assign(target, cameraFor(0))
  Object.assign(current, target)
  paint()
  lastPaint = 0
  resize()
  renderNow()
  start()

  return {
    setProgress,
    dispose() {
      envMap.dispose()
      io.disconnect()
      ro.disconnect()
      document.removeEventListener('visibilitychange', onVisibility)
      window.removeEventListener('pointermove', onPointerMove)
      document.removeEventListener('pointerleave', onPointerLeave)
      stop()
      disposables.forEach((r) => r.dispose?.())
      buildingMesh.dispose()
      unitMesh.dispose()
      roofMesh.dispose()
      canopyMesh.dispose()
      trunkMesh.dispose()
      // No forceContextLoss: the canvas can be remounted (StrictMode, HMR) and
      // a lost context on the same element cannot be recreated.
      renderer.dispose()
    },
  }
}
