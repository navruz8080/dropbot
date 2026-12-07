import { useEffect, useRef, useState } from 'react'
import { useLocation } from 'react-router-dom'
import useApi from '../hooks/useApi'
import Loader from '../components/Loader'
import PageHeader from '../components/PageHeader'
import ReviewSheet from '../components/ReviewSheet'
import ReviewSummary from '../components/reviews/ReviewSummary'
import ReviewCard from '../components/reviews/ReviewCard'
import { StarPicker } from '../components/reviews/Stars'
import api from '../lib/api'
import { FEED_PAGE } from '../lib/reviews'
import { hapticSelect } from '../lib/haptics'
import { useToast } from '../components/ToastProvider'
import { useT } from '../i18n/LanguageContext'
import LabStagger from '../motion/LabStagger'

export default function Reviews() {
  const { t } = useT()
  const { toast } = useToast()
  const location = useLocation()
  const { data: feed, loading, error, reload, retry } = useApi('reviews/feed', { offset: 0, limit: FEED_PAGE })
  const { data: reviewable, reload: reloadReviewable } = useApi('reviews/reviewable')
  /* Страницы после первой: первую держит useApi и обновляет её сам. */
  const [extra, setExtra] = useState([])
  const [extraMore, setExtraMore] = useState(null)
  const [loadingMore, setLoadingMore] = useState(false)
  const [sheet, setSheet] = useState({ open: false, rating: 0 })
  const asked = useRef(false)

  const canRate = (reviewable?.length || 0) > 0

  /* Пришли из карточки в чате: сразу открываем форму с оценкой, которую там выбрали. */
  useEffect(() => {
    const stars = location.state?.review
    if (stars === undefined || asked.current || !reviewable) return
    asked.current = true
    if (!reviewable.length) return
    setSheet({ open: true, rating: Number(stars) || 0 })
  }, [location.state, reviewable])

  if (loading && !feed) return <Loader full />

  const first = feed?.items || []
  const seen = new Set(first.map((item) => item.id))
  const mine = feed?.mine || null
  /* Свой отзыв уже показан отдельным блоком — в ленте его не повторяем. */
  const items = [...first, ...extra.filter((item) => !seen.has(item.id))]
    .filter((item) => item.id !== mine?.id)
  const hasMore = extraMore ?? !!feed?.has_more
  const rated = Number(feed?.summary?.count || 0)

  const pick = (rating) => {
    hapticSelect()
    setSheet({ open: true, rating })
  }

  const afterSent = () => {
    setExtra([])
    setExtraMore(null)
    reload()
    reloadReviewable()
  }

  const loadMore = async () => {
    if (loadingMore) return
    setLoadingMore(true)
    try {
      const page = await api.get('reviews/feed', {
        params: { offset: first.length + extra.length, limit: FEED_PAGE },
      })
      setExtra((prev) => [...prev, ...(page?.items || [])])
      setExtraMore(!!page?.has_more)
    } catch (e) {
      toast(e.message || t('rev_err'), { type: 'error' })
    } finally {
      setLoadingMore(false)
    }
  }

  return (
    <div className="min-h-screen pb-24 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
      <PageHeader title={t('rev_title')} />

      <LabStagger className="px-4 flex flex-col gap-3" step={42}>
        {error && !feed ? (
          <div data-lab="" className="card rv-empty">
            <p>{error}</p>
            <button type="button" className="rv-more mt-4" onClick={retry}>{t('rev_retry')}</button>
          </div>
        ) : (
          <>
            <div data-lab=""><ReviewSummary summary={feed?.summary} /></div>

            {canRate && (
              <section data-lab="" className="card rv-ask">
                <p className="rv-ask-title">{t('home_review_title')}</p>
                <p className="rv-ask-sub">{t('home_review_sub')}</p>
                <StarPicker value={0} onChange={pick} size={34} />
              </section>
            )}

            {mine && <ReviewCard item={mine} own />}

            {items.length > 0 && (
              <h2 className="rv-section">{t('rev_feed_title')}</h2>
            )}
            {items.map((item) => <ReviewCard key={item.id} item={item} />)}

            {!items.length && !mine && (
              <div data-lab="" className="card rv-empty">
                {rated > 0 ? t('rev_feed_empty') : t('rev_empty')}
              </div>
            )}

            {hasMore && (
              <button type="button" className="rv-more" onClick={loadMore} disabled={loadingMore}>
                {loadingMore ? '...' : t('rev_more')}
              </button>
            )}
          </>
        )}
      </LabStagger>

      <ReviewSheet
        open={sheet.open}
        initialRating={sheet.rating}
        onClose={() => setSheet((prev) => ({ ...prev, open: false }))}
        onSent={afterSent}
      />
    </div>
  )
}
