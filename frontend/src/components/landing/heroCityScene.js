import * as THREE from 'three'

/**
 * Illustrative isometric city for the landing hero.
 * Procedural, seeded geometry; no satellite data is represented.
 */

const STOPS = {
  heat: ['#1b2733', '#8c3f24', '#ff693d', '#ffd2b0'],
  built: ['#232a32', '#7c8794'],
  cool: '#9fd8cd',
  canopy: ['#4f7d5c', '#3c4a44', '#57a06a', '#3fb79c'],
  ground: '#0d1014',
  block: '#171c22',
  curb: '#242b33',
  water: '#0f2427',
  trunk: '#2c241f',
}

const clamp01 = (value) => Math.min(1, Math.max(0, value))
const smooth = (t) => t * t * (3 - 2 * t)

function mulberry32(seed) {
  let a = seed
  return function random() {
    a |= 0
    a = (a + 0x6d2b79f5) | 0
    let t = Math.imul(a ^ (a >>> 15), 1 | a)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

function ramp(stops, t) {
  const x = clamp01(t) * (stops.length - 1)
  const i = Math.min(stops.length - 2, Math.floor(x))
  return new THREE.Color(stops[i]).lerp(new THREE.Color(stops[i + 1]), x - i)
}

export function createHeroCity({ canvas, container, reducedMotion = false }) {
  const random = mulberry32(20261215)

  const renderer = new THREE.WebGLRenderer({
    canvas,
    antialias: true,
    alpha: true,
    powerPreference: 'high-performance',
  })
  renderer.setClearColor(0x000000, 0)
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75))
  renderer.toneMapping = THREE.ACESFilmicToneMapping
  renderer.toneMappingExposure = 1.05

  const scene = new THREE.Scene()
  scene.fog = new THREE.Fog('#080a0d', 38, 78)

  const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 160)
  const lookAt = new THREE.Vector3(0, 0.8, 0)
  const disposables = []

  const track = (resource) => {
    disposables.push(resource)
    return resource
  }

  scene.add(new THREE.HemisphereLight('#dfe8ee', '#0b0e12', 1.15))
  const key = new THREE.DirectionalLight('#fff2e8', 2.1)
  key.position.set(14, 22, 9)
  scene.add(key)
  const rim = new THREE.DirectionalLight('#8fe3d3', 0.55)
  rim.position.set(-16, 9, -14)
  scene.add(rim)

  const city = new THREE.Group()
  scene.add(city)

  const isSmall = container.clientWidth < 640
  const grid = isSmall ? 5 : 7
  const pitch = 3
  const groundSize = grid * pitch + 3
  const half = groundSize / 2

  // ---------- ground texture ----------
  const groundCanvas = document.createElement('canvas')
  groundCanvas.width = groundCanvas.height = 1024
  const gtx = groundCanvas.getContext('2d')
  const px = (world) => ((world + half) / groundSize) * 1024

  gtx.fillStyle = STOPS.ground
  gtx.fillRect(0, 0, 1024, 1024)

  const parkKeys = new Set([`1-${grid - 2}`, `${grid - 3}-1`])
  const blockSize = pitch - 0.8
  const blockPx = (blockSize / groundSize) * 1024

  for (let i = 0; i < grid; i += 1) {
    for (let j = 0; j < grid; j += 1) {
      const x = (i - (grid - 1) / 2) * pitch
      const z = (j - (grid - 1) / 2) * pitch
      const isPark = parkKeys.has(`${i}-${j}`)
      gtx.fillStyle = isPark ? '#131d17' : STOPS.block
      gtx.fillRect(px(x) - blockPx / 2, px(z) - blockPx / 2, blockPx, blockPx)
      gtx.strokeStyle = isPark ? '#1c2b22' : STOPS.curb
      gtx.lineWidth = 2
      gtx.strokeRect(px(x) - blockPx / 2, px(z) - blockPx / 2, blockPx, blockPx)
    }
  }

  gtx.setLineDash([10, 16])
  gtx.strokeStyle = 'rgba(120,130,140,0.16)'
  gtx.lineWidth = 2
  for (let k = 0; k <= grid; k += 1) {
    const at = px((k - grid / 2) * pitch)
    gtx.beginPath()
    gtx.moveTo(at, 0)
    gtx.lineTo(at, 1024)
    gtx.stroke()
    gtx.beginPath()
    gtx.moveTo(0, at)
    gtx.lineTo(1024, at)
    gtx.stroke()
  }
  gtx.setLineDash([])

  const groundTexture = track(new THREE.CanvasTexture(groundCanvas))
  groundTexture.colorSpace = THREE.SRGBColorSpace
  groundTexture.anisotropy = renderer.capabilities?.getMaxAnisotropy?.() ?? 1

  const groundGeometry = track(new THREE.PlaneGeometry(groundSize, groundSize))
  const groundMaterial = track(new THREE.MeshStandardMaterial({ map: groundTexture, roughness: 0.95, metalness: 0.02 }))
  const ground = new THREE.Mesh(groundGeometry, groundMaterial)
  ground.rotation.x = -Math.PI / 2
  city.add(ground)

  const plinthGeometry = track(new THREE.BoxGeometry(groundSize + 0.8, 0.5, groundSize + 0.8))
  const plinthMaterial = track(new THREE.MeshStandardMaterial({ color: '#0b0d10', roughness: 0.85 }))
  const plinth = new THREE.Mesh(plinthGeometry, plinthMaterial)
  plinth.position.y = -0.27
  city.add(plinth)

  const waterGeometry = track(new THREE.PlaneGeometry(groundSize, 1.6))
  const waterMaterial = track(new THREE.MeshStandardMaterial({ color: STOPS.water, roughness: 0.25, metalness: 0.35 }))
  const water = new THREE.Mesh(waterGeometry, waterMaterial)
  water.rotation.x = -Math.PI / 2
  water.position.set(0, 0.01, -half + 0.9)
  city.add(water)

  // ---------- buildings ----------
  const buildings = []
  const maxHeight = 3.4

  for (let i = 0; i < grid; i += 1) {
    for (let j = 0; j < grid; j += 1) {
      if (parkKeys.has(`${i}-${j}`)) continue
      const bx = (i - (grid - 1) / 2) * pitch
      const bz = (j - (grid - 1) / 2) * pitch
      const count = 1 + Math.floor(random() * 2)
      for (let k = 0; k < count; k += 1) {
        const w = 0.8 + random() * 1.05
        const d = 0.8 + random() * 1.05
        const x = bx + (random() - 0.5) * (blockSize - w)
        const z = bz + (random() - 0.5) * (blockSize - d)
        const centrality = 1 - Math.min(1, Math.hypot(x, z) / (groundSize * 0.55))
        const h = clamp01(0.22 + random() * 0.5 + centrality * 0.42) * maxHeight
        let parkDistance = Infinity
        parkKeys.forEach((entry) => {
          const [pi, pj] = entry.split('-').map(Number)
          const dx = x - (pi - (grid - 1) / 2) * pitch
          const dz = z - (pj - (grid - 1) / 2) * pitch
          parkDistance = Math.min(parkDistance, Math.hypot(dx, dz))
        })
        const shade = 0.3 + random() * 0.7
        buildings.push({
          x,
          z,
          w,
          d,
          h,
          heat: clamp01(0.3 + (h / maxHeight) * 0.42 + (1 - Math.min(1, parkDistance / 8)) * 0.2 + random() * 0.08),
          built: clamp01(0.35 + (h / maxHeight) * 0.45 + random() * 0.15),
          neutral: new THREE.Color('#8f959c').lerp(new THREE.Color('#5b626a'), shade * 0.7),
          cap: random() > 0.55,
        })
      }
    }
  }

  const boxGeometry = track(new THREE.BoxGeometry(1, 1, 1))
  boxGeometry.translate(0, 0.5, 0)
  const buildingMaterial = track(new THREE.MeshStandardMaterial({ color: '#ffffff', roughness: 0.72, metalness: 0.05 }))
  const buildingMesh = new THREE.InstancedMesh(boxGeometry, buildingMaterial, buildings.length)
  buildingMesh.instanceMatrix.setUsage(THREE.StaticDrawUsage)
  city.add(buildingMesh)

  const capData = buildings.filter((building) => building.cap)
  const capMesh = new THREE.InstancedMesh(boxGeometry, track(new THREE.MeshStandardMaterial({ color: '#ffffff', roughness: 0.4, metalness: 0.1 })), capData.length)
  city.add(capMesh)

  const dummy = new THREE.Object3D()
  buildings.forEach((building, index) => {
    dummy.position.set(building.x, 0, building.z)
    dummy.scale.set(building.w, building.h, building.d)
    dummy.rotation.set(0, 0, 0)
    dummy.updateMatrix()
    buildingMesh.setMatrixAt(index, dummy.matrix)
  })
  buildingMesh.instanceMatrix.needsUpdate = true

  // ---------- trees ----------
  const treeSpots = []
  parkKeys.forEach((entry) => {
    const [pi, pj] = entry.split('-').map(Number)
    const cx = (pi - (grid - 1) / 2) * pitch
    const cz = (pj - (grid - 1) / 2) * pitch
    for (let a = -1; a <= 1; a += 1) {
      for (let b = -1; b <= 1; b += 1) {
        treeSpots.push({ x: cx + a * 0.62 + (random() - 0.5) * 0.2, z: cz + b * 0.62 + (random() - 0.5) * 0.2, s: 0.8 + random() * 0.5, extra: false })
      }
    }
  })
  for (let x = -half + 2; x < half - 2; x += 1.7) {
    treeSpots.push({ x: x + (random() - 0.5) * 0.4, z: -half + 1.9, s: 0.75 + random() * 0.4, extra: false })
  }
  const extraStart = treeSpots.length
  for (let n = 0; n < (isSmall ? 6 : 12); n += 1) {
    const angle = random() * Math.PI * 2
    const radius = 3.2 + random() * (half - 5)
    treeSpots.push({ x: Math.cos(angle) * radius, z: Math.sin(angle) * radius, s: 0.8 + random() * 0.5, extra: true })
  }

  const canopyGeometry = track(new THREE.IcosahedronGeometry(0.36, 0))
  const trunkGeometry = track(new THREE.CylinderGeometry(0.05, 0.07, 0.4, 5))
  const canopyMaterial = track(new THREE.MeshStandardMaterial({ color: STOPS.canopy[0], roughness: 0.85, flatShading: true }))
  const trunkMaterial = track(new THREE.MeshStandardMaterial({ color: STOPS.trunk, roughness: 0.9 }))
  const canopyMesh = new THREE.InstancedMesh(canopyGeometry, canopyMaterial, treeSpots.length)
  const trunkMesh = new THREE.InstancedMesh(trunkGeometry, trunkMaterial, treeSpots.length)
  city.add(canopyMesh, trunkMesh)

  const placeTree = (index, spot, growth) => {
    const s = spot.s * growth
    dummy.position.set(spot.x, 0.42 + 0.14 * s, spot.z)
    dummy.scale.set(s, s * 1.1, s)
    dummy.rotation.set(0, index * 1.7, 0)
    dummy.updateMatrix()
    canopyMesh.setMatrixAt(index, dummy.matrix)
    dummy.position.set(spot.x, 0.2, spot.z)
    dummy.scale.set(s, s, s)
    dummy.updateMatrix()
    trunkMesh.setMatrixAt(index, dummy.matrix)
  }

  // ---------- heat overlay ----------
  const heatCanvas = document.createElement('canvas')
  heatCanvas.width = heatCanvas.height = 512
  const htx = heatCanvas.getContext('2d')
  const hpx = (world) => ((world + half) / groundSize) * 512

  buildings.forEach((building) => {
    const cx = hpx(building.x)
    const cy = hpx(building.z)
    const radius = ((1.6 + building.heat * 3.2) / groundSize) * 512
    const gradient = htx.createRadialGradient(cx, cy, 1, cx, cy, radius)
    gradient.addColorStop(0, `rgba(255,105,61,${0.3 + building.heat * 0.42})`)
    gradient.addColorStop(0.55, `rgba(229,70,43,${0.1 + building.heat * 0.2})`)
    gradient.addColorStop(1, 'rgba(0,0,0,0)')
    htx.fillStyle = gradient
    htx.beginPath()
    htx.arc(cx, cy, radius, 0, Math.PI * 2)
    htx.fill()
  })

  const heatTexture = track(new THREE.CanvasTexture(heatCanvas))
  heatTexture.colorSpace = THREE.SRGBColorSpace
  const heatMaterial = track(
    new THREE.MeshBasicMaterial({
      map: heatTexture,
      transparent: true,
      opacity: 0,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    }),
  )
  const heatPlane = new THREE.Mesh(track(new THREE.PlaneGeometry(groundSize, groundSize)), heatMaterial)
  heatPlane.rotation.x = -Math.PI / 2
  heatPlane.position.y = 0.02
  city.add(heatPlane)

  // ---------- stage painting ----------
  const stageWeights = [0, 0, 0, 0]
  let progress = 0

  const colorForStage = (building, stage) => {
    if (stage === 0) return building.neutral
    if (stage === 1) return ramp(STOPS.heat, building.heat)
    if (stage === 2) return ramp(STOPS.built, building.built)
    return ramp(STOPS.built, building.built).lerp(new THREE.Color(STOPS.cool), 0.82)
  }

  const paint = () => {
    const scaled = Math.min(3, progress * 3)
    const from = Math.floor(scaled)
    const t = smooth(scaled - from)
    const to = Math.min(3, from + 1)

    stageWeights.fill(0)
    stageWeights[from] += 1 - t
    stageWeights[to] += t

    const temp = new THREE.Color()
    buildings.forEach((building, index) => {
      temp.copy(colorForStage(building, from)).lerp(colorForStage(building, to), t)
      buildingMesh.setColorAt(index, temp)
    })
    buildingMesh.instanceColor.needsUpdate = true

    const canopy = new THREE.Color(STOPS.canopy[from]).lerp(new THREE.Color(STOPS.canopy[to]), t)
    canopyMaterial.color.copy(canopy)

    heatMaterial.opacity = stageWeights[1] * 0.95 + stageWeights[2] * 0.4

    const capGrowth = stageWeights[3]
    capData.forEach((building, index) => {
      dummy.position.set(building.x, building.h, building.z)
      dummy.scale.set(building.w * 0.92, 0.02 + capGrowth * 0.09, building.d * 0.92)
      dummy.rotation.set(0, 0, 0)
      dummy.updateMatrix()
      capMesh.setMatrixAt(index, dummy.matrix)
      capMesh.setColorAt(index, new THREE.Color(STOPS.cool))
    })
    capMesh.instanceMatrix.needsUpdate = true
    if (capMesh.instanceColor) capMesh.instanceColor.needsUpdate = true

    treeSpots.forEach((spot, index) => {
      const growth = spot.extra ? stageWeights[3] : 1
      placeTree(index, spot, Math.max(0.001, growth))
    })
    canopyMesh.instanceMatrix.needsUpdate = true
    trunkMesh.instanceMatrix.needsUpdate = true
  }

  // ---------- camera & sizing ----------
  const resize = () => {
    const width = container.clientWidth
    const height = container.clientHeight
    if (!width || !height) return
    renderer.setSize(width, height, false)
    const aspect = width / height
    const frustum = 25 - progress * 2.5
    camera.left = -(frustum * aspect) / 2
    camera.right = (frustum * aspect) / 2
    camera.top = frustum / 2
    camera.bottom = -frustum / 2
    camera.updateProjectionMatrix()
    render()
  }

  const positionCamera = () => {
    const angle = Math.PI * 0.25 + progress * 0.08
    const radius = 36 - progress * 4
    const height = 20 + progress * 8
    camera.position.set(Math.cos(angle) * radius, height, Math.sin(angle) * radius)
    camera.lookAt(lookAt.x, lookAt.y + progress * 0.5, lookAt.z)
  }

  const render = () => {
    positionCamera()
    renderer.render(scene, camera)
  }

  const setProgress = (value) => {
    progress = clamp01(value)
    paint()
    if (reducedMotion) render()
  }

  // ---------- pointer parallax ----------
  const pointer = { x: 0, y: 0 }
  const pointerTarget = { x: 0, y: 0 }
  const onPointerMove = (event) => {
    const rect = container.getBoundingClientRect()
    pointerTarget.x = ((event.clientX - rect.left) / rect.width - 0.5) * 0.9
    pointerTarget.y = ((event.clientY - rect.top) / rect.height - 0.5) * 0.6
  }
  const onPointerLeave = () => {
    pointerTarget.x = 0
    pointerTarget.y = 0
  }
  if (!reducedMotion) {
    container.addEventListener('pointermove', onPointerMove)
    container.addEventListener('pointerleave', onPointerLeave)
  }

  // ---------- loop ----------
  const timer = new THREE.Timer()
  timer.connect(document)
  let visible = true
  let running = false

  const frame = () => {
    timer.update()
    pointer.x += (pointerTarget.x - pointer.x) * 0.05
    pointer.y += (pointerTarget.y - pointer.y) * 0.05
    positionCamera()
    camera.position.x += pointer.x * 1.6
    camera.position.y -= pointer.y * 1.1
    city.rotation.y = Math.sin(timer.getElapsed() * 0.06) * 0.015 + progress * 0.05
    renderer.render(scene, camera)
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

  const observer = new IntersectionObserver(
    ([entry]) => {
      visible = entry.isIntersecting
      if (visible && !document.hidden) start()
      else stop()
    },
    { rootMargin: '120px' },
  )
  observer.observe(container)

  const onVisibility = () => {
    if (document.hidden) stop()
    else if (visible) start()
  }
  document.addEventListener('visibilitychange', onVisibility)

  const resizeObserver = new ResizeObserver(resize)
  resizeObserver.observe(container)

  paint()
  resize()
  start()

  return {
    setProgress,
    dispose() {
      observer.disconnect()
      resizeObserver.disconnect()
      document.removeEventListener('visibilitychange', onVisibility)
      container.removeEventListener('pointermove', onPointerMove)
      container.removeEventListener('pointerleave', onPointerLeave)
      stop()
      timer.dispose()
      disposables.forEach((resource) => resource.dispose?.())
      renderer.dispose()
      renderer.forceContextLoss()
    },
  }
}
