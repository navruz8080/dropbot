import { StarRow } from './Stars'
import { averageText, ratingCount } from '../../lib/reviews'
import { useT } from '../../i18n/LanguageContext'

/** Средняя оценка и сколько каких звёзд. */
export default function ReviewSummary({ summary }) {
  const { t } = useT()
  const count = Number(summary?.count || 0)
  const bars = summary?.bars || []

  return (
    <section className="card rv-summary" aria-label={t('rev_title')}>
      <div className="rv-score">
        <span className="rv-score-num">{averageText(summary?.average)}</span>
        <StarRow value={summary?.average || 0} size={15} />
        <span className="rv-score-count">
          {count > 0 ? ratingCount(t, count) : t('rev_sum_none')}
        </span>
      </div>
      <div className="rv-bars" aria-hidden="true">
        {bars.map((bar) => (
          <div key={bar.stars} className="rv-bar">
            <span>{bar.stars}</span>
            <span className="rv-bar-track">
              {bar.count > 0 && (
                <span
                  className="rv-bar-fill"
                  style={{ width: `${Math.max(4, Math.round(Number(bar.share || 0) * 100))}%` }}
                />
              )}
            </span>
            <span className="rv-bar-n">{bar.count}</span>
          </div>
        ))}
      </div>
    </section>
  )
}
