export const COLS = 13
export const ROWS = 11
export const TILE = 32

export const T = {
  EMPTY: 0,
  SOLID: 1,
  CRATE: 2,
  EXIT: 3,
}

export function createMap() {
  const tiles = Array.from({ length: ROWS }, () => Array(COLS).fill(T.EMPTY))
  const crateCells = []

  for (let y = 0; y < ROWS; y++) {
    for (let x = 0; x < COLS; x++) {
      const edge = x === 0 || y === 0 || x === COLS - 1 || y === ROWS - 1
      const pillar = x % 2 === 0 && y % 2 === 0
      if (edge || pillar) {
        tiles[y][x] = T.SOLID
        continue
      }
      const spawnSafe = x + y <= 4 || (x >= COLS - 4 && y >= ROWS - 4)
      if (!spawnSafe && Math.random() < 0.62) {
        tiles[y][x] = T.CRATE
        crateCells.push({ x, y })
      }
    }
  }

  const pkgSpots = crateCells.filter((_, i) => i % Math.max(1, Math.floor(crateCells.length / 5)) === 0).slice(0, 5)
  const pkgSet = new Set(pkgSpots.map((c) => `${c.x},${c.y}`))

  const enemies = [
    { x: COLS - 2, y: 1 },
    { x: 1, y: ROWS - 2 },
    { x: COLS - 2, y: ROWS - 2 },
  ]

  return {
    tiles,
    pkgSet,
    enemies,
    spawn: { x: 1, y: 1 },
    exit: { x: COLS - 2, y: ROWS - 2 },
    pkgTotal: pkgSpots.length,
  }
}
