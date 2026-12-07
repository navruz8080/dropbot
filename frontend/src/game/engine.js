import { COLS, ROWS, TILE, T, createMap } from './map.js'
import {
  drawFloor, drawTile, drawFluff, drawBomb, drawBlast, drawItem,
} from './sprites.js'
import { applyRun } from './achievements.js'

const DIRS = [
  { x: 0, y: -1 },
  { x: 0, y: 1 },
  { x: -1, y: 0 },
  { x: 1, y: 0 },
]

function cellCenter(cx, cy) {
  return { x: cx * TILE + TILE / 2, y: cy * TILE + TILE / 2 }
}

export class DropGame {
  constructor(canvas, input) {
    this.canvas = canvas
    this.ctx = canvas.getContext('2d')
    this.input = input
    this.status = 'ready'
    this.time = 0
    this.raf = 0
    this.last = 0
    this.scale = 1
    this.offX = 0
    this.offY = 0
    this.onUi = null
    this.ui = { status: 'ready' }
    this.resetWorld()
  }

  resetWorld() {
    this.map = createMap()
    const s = cellCenter(this.map.spawn.x, this.map.spawn.y)
    this.player = {
      x: s.x, y: s.y, r: TILE * 0.34, vx: 0, vy: 0, moving: false,
      speed: 96, bombs: 1, range: 2, invuln: 0, dead: false,
    }
    this.enemies = this.map.enemies.map((e) => {
      const p = cellCenter(e.x, e.y)
      const dir = DIRS[Math.floor(Math.random() * 4)]
      return { x: p.x, y: p.y, r: TILE * 0.32, dir, speed: 52, moving: true, dead: false }
    })
    this.bombs = []
    this.blasts = []
    this.items = []
    this.packages = 0
    this.pkgTotal = this.map.pkgTotal
    this.kills = 0
    this.hurt = 0
    this.exitOpen = false
    this.runTime = 0
    this.settled = false
    this.result = null
    this.status = 'ready'
    this.emit()
  }

  emit() {
    this.ui = {
      status: this.status,
      packages: this.packages,
      pkgTotal: this.pkgTotal,
      bombs: this.player.bombs,
      range: this.player.range,
      runTime: this.runTime,
      result: this.result,
      exitOpen: this.exitOpen,
    }
    this.onUi?.(this.ui)
  }

  setStatus(s) {
    if (this.status === s) return
    this.status = s
    this.emit()
  }

  start() {
    this.stop()
    this.last = performance.now()
    const loop = (now) => {
      this.raf = requestAnimationFrame(loop)
      const dt = Math.min(0.033, (now - this.last) / 1000)
      this.last = now
      this.update(dt)
      this.draw()
    }
    this.raf = requestAnimationFrame(loop)
    this.ro = new ResizeObserver(() => this.resize())
    this.ro.observe(this.canvas.parentElement || this.canvas)
    this.resize()
  }

  stop() {
    cancelAnimationFrame(this.raf)
    this.ro?.disconnect()
  }

  restart() {
    this.resetWorld()
    this.setStatus('play')
  }

  resize() {
    const parent = this.canvas.parentElement
    if (!parent) return
    const dpr = Math.min(window.devicePixelRatio || 1, 2)
    const cssW = Math.max(1, parent.clientWidth)
    const cssH = Math.max(1, parent.clientHeight)
    this.canvas.width = Math.floor(cssW * dpr)
    this.canvas.height = Math.floor(cssH * dpr)
    this.canvas.style.width = `${cssW}px`
    this.canvas.style.height = `${cssH}px`
    const mapW = COLS * TILE
    const mapH = ROWS * TILE
    this.scale = Math.min(cssW / mapW, cssH / mapH) * dpr
    this.offX = (this.canvas.width - mapW * this.scale) / 2
    this.offY = (this.canvas.height - mapH * this.scale) / 2
  }

  tileAt(px, py) {
    const cx = Math.floor(px / TILE)
    const cy = Math.floor(py / TILE)
    if (cy < 0 || cx < 0 || cy >= ROWS || cx >= COLS) return T.SOLID
    return this.map.tiles[cy][cx]
  }

  solidAt(cx, cy, ignoreBombPass) {
    if (cy < 0 || cx < 0 || cy >= ROWS || cx >= COLS) return true
    const t = this.map.tiles[cy][cx]
    if (t === T.SOLID || t === T.CRATE) return true
    return this.bombs.some((b) => b.cx === cx && b.cy === cy && !ignoreBombPass)
  }

  blocked(x, y, r, ent) {
    const pts = [
      [x - r, y - r], [x + r, y - r], [x - r, y + r], [x + r, y + r],
      [x, y - r], [x, y + r], [x - r, y], [x + r, y],
    ]
    return pts.some(([px, py]) => {
      const kind = this.tileAt(px, py)
      if (kind === T.SOLID || kind === T.CRATE) return true
      const cx = Math.floor(px / TILE)
      const cy = Math.floor(py / TILE)
      return this.bombs.some((b) => b.cx === cx && b.cy === cy && !(ent && b.pass.has(ent)))
    })
  }

  tryMove(ent, dx, dy, dt) {
    const sp = ent.speed * dt
    const nx = ent.x + dx * sp
    const ny = ent.y + dy * sp
    const r = ent.r
    if (!this.blocked(nx, ent.y, r, ent)) ent.x = nx
    if (!this.blocked(ent.x, ny, r, ent)) ent.y = ny
  }

  playerCell() {
    return {
      cx: Math.floor(this.player.x / TILE),
      cy: Math.floor(this.player.y / TILE),
    }
  }

  update(dt) {
    this.time += dt
    const inp = this.input
    if (this.status === 'ready') {
      if (inp.left || inp.right || inp.up || inp.down || inp.bombOnce) this.setStatus('play')
      else return
    }
    if (this.status === 'win' || this.status === 'dead') {
      if (inp.bombOnce) {
        inp.bombOnce = false
        this.restart()
      }
      return
    }

    this.runTime += dt
    const p = this.player
    p.invuln = Math.max(0, p.invuln - dt)
    let dx = 0
    let dy = 0
    if (inp.left) dx -= 1
    if (inp.right) dx += 1
    if (inp.up) dy -= 1
    if (inp.down) dy += 1
    p.moving = dx !== 0 || dy !== 0
    if (dx && dy) { dx *= 0.72; dy *= 0.72 }
    this.tryMove(p, dx, dy, dt)

    this.bombs.forEach((b) => {
      const on = Math.floor(p.x / TILE) === b.cx && Math.floor(p.y / TILE) === b.cy
      if (!on) b.pass.delete(p)
    })

    if (inp.bombOnce) {
      inp.bombOnce = false
      this.placeBomb()
    }

    this.updateBombs(dt)
    this.updateEnemies(dt)
    this.updateItems()
    this.checkHits()
    this.checkExit()
  }

  placeBomb() {
    if (this.player.dead) return
    if (this.bombs.length >= this.player.bombs) return
    const { cx, cy } = this.playerCell()
    if (this.map.tiles[cy][cx] !== T.EMPTY && this.map.tiles[cy][cx] !== T.EXIT) return
    if (this.bombs.some((b) => b.cx === cx && b.cy === cy)) return
    const c = cellCenter(cx, cy)
    this.bombs.push({
      cx, cy, x: c.x, y: c.y, t: 2.15, range: this.player.range,
      pass: new Set([this.player]),
    })
  }

  updateBombs(dt) {
    for (const b of this.bombs) b.t -= dt
    const ready = this.bombs.filter((b) => b.t <= 0)
    this.bombs = this.bombs.filter((b) => b.t > 0)
    for (const b of ready) this.explode(b)
    this.blasts = this.blasts.filter((bl) => {
      bl.t -= dt
      return bl.t > 0
    })
  }

  explode(bomb) {
    const cells = [{ x: bomb.cx, y: bomb.cy }]
    for (const d of DIRS) {
      for (let i = 1; i <= bomb.range; i++) {
        const cx = bomb.cx + d.x * i
        const cy = bomb.cy + d.y * i
        if (cx < 0 || cy < 0 || cx >= COLS || cy >= ROWS) break
        const t = this.map.tiles[cy][cx]
        if (t === T.SOLID) break
        cells.push({ x: cx, y: cy })
        if (t === T.CRATE) {
          this.breakCrate(cx, cy)
          break
        }
        const other = this.bombs.find((b) => b.cx === cx && b.cy === cy)
        if (other) other.t = 0
      }
    }
    for (const c of cells) this.blasts.push({ x: c.x, y: c.y, t: 0.38 })
  }

  breakCrate(cx, cy) {
    this.map.tiles[cy][cx] = T.EMPTY
    const key = `${cx},${cy}`
    const c = cellCenter(cx, cy)
    if (this.map.pkgSet.has(key)) {
      this.items.push({ x: c.x, y: c.y, kind: 'pkg', cx, cy })
      this.map.pkgSet.delete(key)
    } else if (Math.random() < 0.28) {
      const kinds = ['bomb', 'range', 'speed']
      this.items.push({ x: c.x, y: c.y, kind: kinds[Math.floor(Math.random() * 3)], cx, cy })
    }
  }

  updateEnemies(dt) {
    for (const e of this.enemies) {
      if (e.dead) continue
      const nx = e.x + e.dir.x * e.speed * dt
      const ny = e.y + e.dir.y * e.speed * dt
      if (this.blocked(nx, ny, e.r, e)) {
        e.dir = DIRS[Math.floor(Math.random() * 4)]
      } else {
        e.x = nx
        e.y = ny
      }
      if (Math.random() < 0.004) e.dir = DIRS[Math.floor(Math.random() * 4)]
    }
  }

  updateItems() {
    const p = this.player
    for (const it of this.items) {
      if (Math.hypot(p.x - it.x, p.y - it.y) > 14) continue
      if (it.kind === 'pkg') this.packages += 1
      if (it.kind === 'bomb') this.player.bombs = Math.min(5, this.player.bombs + 1)
      if (it.kind === 'range') this.player.range = Math.min(6, this.player.range + 1)
      if (it.kind === 'speed') this.player.speed = Math.min(150, this.player.speed + 18)
      it.dead = true
      this.emit()
    }
    this.items = this.items.filter((it) => !it.dead)
    if (!this.exitOpen && this.packages >= this.pkgTotal && this.pkgTotal > 0) {
      this.exitOpen = true
      const ex = this.map.exit
      if (this.map.tiles[ex.y][ex.x] === T.EMPTY) this.map.tiles[ex.y][ex.x] = T.EXIT
      else {
        for (let y = ROWS - 2; y >= 1; y--) {
          for (let x = COLS - 2; x >= 1; x--) {
            if (this.map.tiles[y][x] === T.EMPTY && !(x % 2 === 0 && y % 2 === 0)) {
              this.map.tiles[y][x] = T.EXIT
              this.map.exit = { x, y }
              y = 0
              break
            }
          }
        }
      }
      this.emit()
    }
  }

  inBlast(x, y) {
    const cx = Math.floor(x / TILE)
    const cy = Math.floor(y / TILE)
    return this.blasts.some((b) => b.x === cx && b.y === cy)
  }

  checkHits() {
    const p = this.player
    if (this.inBlast(p.x, p.y) && p.invuln <= 0) {
      this.finish(false)
      return
    }
    for (const e of this.enemies) {
      if (e.dead) continue
      if (this.inBlast(e.x, e.y)) {
        e.dead = true
        this.kills += 1
        continue
      }
      if (p.invuln <= 0 && Math.hypot(p.x - e.x, p.y - e.y) < p.r + e.r - 2) {
        this.hurt += 1
        this.finish(false)
        return
      }
    }
    this.enemies = this.enemies.filter((e) => !e.dead)
  }

  checkExit() {
    if (!this.exitOpen) return
    const { cx, cy } = this.playerCell()
    if (this.map.tiles[cy]?.[cx] === T.EXIT) this.finish(true)
  }

  finish(won) {
    if (this.settled) return
    this.settled = true
    this.player.dead = !won
    this.result = applyRun({
      won,
      packages: this.packages,
      pkgTotal: this.pkgTotal,
      time: this.runTime,
      hurt: this.hurt,
      kills: this.kills,
    })
    this.setStatus(won ? 'win' : 'dead')
  }

  draw() {
    const ctx = this.ctx
    ctx.setTransform(1, 0, 0, 1, 0, 0)
    ctx.fillStyle = '#9ec7ff'
    ctx.fillRect(0, 0, this.canvas.width, this.canvas.height)
    ctx.setTransform(this.scale, 0, 0, this.scale, this.offX, this.offY)
    ctx.imageSmoothingEnabled = true
    ctx.imageSmoothingQuality = 'high'
    drawFloor(ctx, COLS, ROWS)
    for (let y = 0; y < ROWS; y++) {
      for (let x = 0; x < COLS; x++) {
        const k = this.map.tiles[y][x]
        if (k !== T.EMPTY) drawTile(ctx, k, x, y, this.time)
      }
    }
    for (const bl of this.blasts) drawBlast(ctx, bl, this.time)
    for (const b of this.bombs) drawBomb(ctx, b, this.time)
    for (const it of this.items) drawItem(ctx, it, this.time)
    for (const e of this.enemies) drawFluff(ctx, e, this.time, 'enemy')
    if (!this.player.dead || this.status !== 'dead') drawFluff(ctx, this.player, this.time, 'hero')
  }
}
