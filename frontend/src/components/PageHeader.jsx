export default function PageHeader({ title, subtitle, action }) {
  return (
    <div className="flex items-center justify-between px-4 pt-4 pb-3">
      <div>
        <h1 className="page-title text-xl font-bold" style={{ color: 'var(--tg-text)' }}>{title}</h1>
        {subtitle && (
          <p className="text-sm mt-0.5" style={{ color: 'var(--tg-hint)' }}>{subtitle}</p>
        )}
      </div>
      {action && <div>{action}</div>}
    </div>
  )
}
