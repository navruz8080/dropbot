export function SkeletonBox({ className = '', style }) {
  return <div className={`skeleton ${className}`} style={style} />
}

/** Заглушка списка посылок: та же геометрия, что у реальных карточек. */
export function SkeletonList({ rows = 4 }) {
  return (
    <div className="px-4 flex flex-col gap-2">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="card p-4 flex items-center gap-3">
          <SkeletonBox className="w-10 h-10 rounded-xl flex-shrink-0" />
          <div className="flex-1 min-w-0 flex flex-col gap-2">
            <SkeletonBox className="h-3.5 rounded-full" style={{ width: '65%' }} />
            <SkeletonBox className="h-3 rounded-full" style={{ width: '40%' }} />
          </div>
          <SkeletonBox className="w-16 h-5 rounded-full flex-shrink-0" />
        </div>
      ))}
    </div>
  )
}

/** Заглушка главной: шапка + строки меню. */
export function SkeletonHome() {
  return (
    <div className="min-h-screen pb-24" style={{ background: 'var(--tg-bg)' }}>
      <div className="px-4 pt-4 pb-3">
        <SkeletonBox className="rounded-2xl" style={{ height: 116 }} />
      </div>
      <div className="px-4">
        <SkeletonBox className="h-3 rounded-full mb-3" style={{ width: 70 }} />
        <div className="card overflow-hidden">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="flex items-center gap-3 px-3.5 py-2.5">
              <SkeletonBox className="w-10 h-10 rounded-xl flex-shrink-0" />
              <SkeletonBox className="h-3.5 rounded-full" style={{ width: `${40 + (i % 3) * 12}%` }} />
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
