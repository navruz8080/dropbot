import { TILE, T } from './map.js'

function rr(ctx, x, y, w, h, rad, color) {
  ctx.fillStyle = color
  if (typeof ctx.roundRect === 'function') {
    ctx.beginPath()
    ctx.roundRect(x, y, w, h, rad)
    ctx.fill()
  } else ctx.fillRect(x, y, w, h)
}

function circ(ctx, x, y, r, color) {
  ctx.fillStyle = color
  ctx.beginPath()
  ctx.arc(x, y, r, 0, Math.PI * 2)
  ctx.fill()
}

export function drawFloor(ctx, cols, rows) {
  for (let y = 0; y < rows; y++) {
    for (let x = 0; x < cols; x++) {
      const even = (x + y) % 2 === 0
      rr(ctx, x * TILE, y * TILE, TILE, TILE, 0, even ? '#e9f1ff' : '#dce7fb')
    }
  }
}

export function drawTile(ctx, kind, tx, ty, time) {
  const x = tx * TILE
  const y = ty * TILE
  if (kind === T.SOLID) {
    rr(ctx, x + 2, y + 3, TILE - 4, TILE - 5, 6, '#8aa0c8')
    rr(ctx, x + 2, y + 2, TILE - 4, TILE - 7, 6, '#b8c6e6')
    rr(ctx, x + 6, y + 6, TILE - 12, 8, 3, '#2B5CE6')
    rr(ctx, x + 8, y + 16, TILE - 16, 6, 2, '#f0c43a')
  } else if (kind === T.CRATE) {
    rr(ctx, x + 3, y + 5, TILE - 6, TILE - 8, 6, '#c48a3a')
    rr(ctx, x + 3, y + 3, TILE - 6, TILE - 9, 6, '#e8b86a')
    rr(ctx, x + 6, y + 7, TILE - 12, 6, 3, '#f4e0b8')
    ctx.strokeStyle = '#8a5a28'
    ctx.lineWidth = 1.4
    ctx.strokeRect(x + 8, y + 14, TILE - 16, 8)
  } else if (kind === T.EXIT) {
    const glow = 0.5 + Math.sin(time * 5) * 0.5
    rr(ctx, x + 4, y + 4, TILE - 8, TILE - 6, 8, '#2B5CE6')
    rr(ctx, x + 8, y + 10, TILE - 16, TILE - 14, 6, `rgba(20,28,60,${0.55 + glow * 0.25})`)
    rr(ctx, x + 7, y + 4, TILE - 14, 8, 4, '#f0c43a')
    ctx.fillStyle = '#1a274a'
    ctx.font = 'bold 8px system-ui, sans-serif'
    ctx.fillText('ПВЗ', x + 9, y + 11)
  }
}

export function drawFluff(ctx, ent, time, kind) {
  const x = ent.x
  const y = ent.y
  const bob = Math.sin(time * 8 + x * 0.05) * (ent.moving ? 1.8 : 0.6)
  const r = TILE * 0.34
  circ(ctx, x, y + r * 0.55 + 3, r * 0.7, 'rgba(40,50,80,0.16)')
  if (kind === 'enemy') {
    circ(ctx, x, y + bob, r + 1, '#d9a04a')
    circ(ctx, x, y - 2 + bob, r, '#f0c07a')
    circ(ctx, x - 5, y - 3 + bob, 3.2, '#fff')
    circ(ctx, x + 5, y - 3 + bob, 3.2, '#fff')
    circ(ctx, x - 4.4, y - 2.6 + bob, 1.6, '#2a2a32')
    circ(ctx, x + 5.6, y - 2.6 + bob, 1.6, '#2a2a32')
    ctx.strokeStyle = '#8a3a1e'
    ctx.lineWidth = 1.6
    ctx.beginPath()
    ctx.moveTo(x - 6, y - 8 + bob)
    ctx.lineTo(x - 2, y - 6 + bob)
    ctx.moveTo(x + 6, y - 8 + bob)
    ctx.lineTo(x + 2, y - 6 + bob)
    ctx.stroke()
    ctx.beginPath()
    ctx.arc(x, y + 3 + bob, 3, 0.2, Math.PI - 0.2, true)
    ctx.stroke()
    return
  }
  circ(ctx, x, y + bob, r + 1.5, '#f4d2a8')
  circ(ctx, x, y - 1 + bob, r, '#ffe7c4')
  circ(ctx, x - 3, y + 2 + bob, 3.2, '#ffb8b0')
  circ(ctx, x + 6, y + 2 + bob, 3.2, '#ffb8b0')
  circ(ctx, x - 4.5, y - 2 + bob, 3.6, '#fff')
  circ(ctx, x + 5, y - 2 + bob, 3.6, '#fff')
  circ(ctx, x - 3.8, y - 1.6 + bob, 1.7, '#2a2a32')
  circ(ctx, x + 5.7, y - 1.6 + bob, 1.7, '#2a2a32')
  ctx.strokeStyle = '#c47a68'
  ctx.lineWidth = 1.5
  ctx.beginPath()
  ctx.arc(x + 0.5, y + 3.5 + bob, 3.2, 0.15, Math.PI - 0.15)
  ctx.stroke()
  rr(ctx, x - 9, y - r - 2 + bob, 18, 7, 4, '#2B5CE6')
  rr(ctx, x + 2, y - r + 2 + bob, 10, 4, 2, '#1e44b0')
  circ(ctx, x, y - r + 1 + bob, 2, '#f0c43a')
  rr(ctx, x - 7, y + 6 + bob, 14, 6, 3, '#ffe14a')
}

export function drawBomb(ctx, b, time) {
  const pulse = 1 + Math.sin(time * 12) * 0.08
  const x = b.x
  const y = b.y
  circ(ctx, x, y + 6, 8, 'rgba(40,50,80,0.14)')
  rr(ctx, x - 9 * pulse, y - 8 * pulse, 18 * pulse, 16 * pulse, 5, '#d4a05a')
  rr(ctx, x - 8 * pulse, y - 10 * pulse, 16 * pulse, 8, 4, '#f0d7a8')
  rr(ctx, x - 6, y - 2, 12, 3, 1, '#2B5CE6')
  const fuse = Math.max(0.15, b.t / 2.2)
  circ(ctx, x, y - 12, 2.4, fuse > 0.35 ? '#ffd24a' : '#ff6b4a')
}

export function drawBlast(ctx, cell, time) {
  const x = cell.x * TILE + TILE / 2
  const y = cell.y * TILE + TILE / 2
  const s = 0.7 + Math.sin(time * 20) * 0.15
  circ(ctx, x, y, 12 * s, 'rgba(255, 210, 74, 0.85)')
  circ(ctx, x, y, 7 * s, 'rgba(43, 92, 230, 0.7)')
  circ(ctx, x - 2, y - 2, 3, '#fff6c8')
}

export function drawItem(ctx, it, time) {
  const bob = Math.sin(time * 6 + it.x) * 2
  const x = it.x
  const y = it.y + bob
  if (it.kind === 'pkg') {
    rr(ctx, x - 8, y - 7, 16, 14, 4, '#e8b86a')
    rr(ctx, x - 6, y - 4, 12, 4, 2, '#2B5CE6')
  } else if (it.kind === 'bomb') {
    circ(ctx, x, y, 7, '#f0c43a')
    ctx.fillStyle = '#3a2a10'
    ctx.font = 'bold 9px system-ui'
    ctx.fillText('+', x - 3, y + 3)
  } else if (it.kind === 'range') {
    circ(ctx, x, y, 7, '#7b5cff')
    ctx.fillStyle = '#fff'
    ctx.font = 'bold 9px system-ui'
    ctx.fillText('→', x - 5, y + 3)
  } else {
    circ(ctx, x, y, 7, '#5ed66a')
    ctx.fillStyle = '#fff'
    ctx.font = 'bold 9px system-ui'
    ctx.fillText('»', x - 5, y + 3)
  }
}
