const KEY = 'drop_boom_stats'

export const ACHIEVEMENTS = [
  { id: 'first', icon: '🏁' },
  { id: 'full', icon: '📦' },
  { id: 'clean', icon: '✨' },
  { id: 'boom', icon: '💥' },
  { id: 'fast', icon: '⚡' },
  { id: 'runs5', icon: '5️⃣' },
  { id: 'runs15', icon: '🏆' },
]

function empty() {
  return { bestScore: 0, bestTime: null, unlocked: [], plays: 0, wins: 0 }
}

export function loadStats() {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) || 'null')
    return s ? { ...empty(), ...s, unlocked: s.unlocked || [] } : empty()
  } catch {
    return empty()
  }
}

export function saveStats(stats) {
  try { localStorage.setItem(KEY, JSON.stringify(stats)) } catch { /* ignore */ }
}

export function applyRun(run) {
  const stats = loadStats()
  stats.plays += 1
  if (run.won) stats.wins += 1
  const score = run.packages * 200 + run.kills * 80 + (run.won ? Math.max(0, 90 - run.time) * 12 : 0)
  if (score > stats.bestScore) stats.bestScore = score
  if (run.won && (stats.bestTime == null || run.time < stats.bestTime)) stats.bestTime = run.time
  const fresh = []
  const unlock = (id) => {
    if (!stats.unlocked.includes(id)) {
      stats.unlocked.push(id)
      fresh.push(id)
    }
  }
  if (run.won) unlock('first')
  if (run.won && run.packages >= run.pkgTotal) unlock('full')
  if (run.won && run.hurt === 0) unlock('clean')
  if (run.kills >= 3) unlock('boom')
  if (run.won && run.time <= 70) unlock('fast')
  if (stats.plays >= 5) unlock('runs5')
  if (stats.plays >= 15) unlock('runs15')
  saveStats(stats)
  const stars = run.won ? (run.packages >= run.pkgTotal && run.kills >= 3 ? 3 : run.packages >= run.pkgTotal ? 2 : 1) : 0
  return { stats, fresh, score, stars }
}
