import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import useApi from '../hooks/useApi'
import Loader from '../components/Loader'
import PageHeader from '../components/PageHeader'
import { StarPicker } from '../components/reviews/Stars'
import api from '../lib/api'
import { COMMENT_LIMIT, reviewError } from '../lib/reviews'
import { hapticError, hapticSelect, hapticSuccess } from '../lib/haptics'
import { useToast } from '../components/ToastProvider'
import { useT } from '../i18n/LanguageContext'

/** Форма из карточки в чате: сразу звёзды и текст, без ленты отзывов. */
export default function WriteReview() {
  const { t } = useT()
  const { toast } = useToast()
  const navigate = useNavigate()
  const location = useLocation()
  const { data: reviewable, loading, reload } = useApi('reviews/reviewable')
  const [rating, setRating] = useState(Number(location.state?.review) || 0)
  const [comment, setComment] = useState('')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    const stars = Number(location.state?.review) || 0
    if (stars) setRating(stars)
  }, [location.state])

  if (loading && !reviewable) return <Loader full />

  const canRate = (reviewable?.length || 0) > 0

  const pick = (value) => {
    hapticSelect()
    setRating(value)
  }

  const send = async () => {
    if (!rating || saving) return
    setSaving(true)
    try {
      const result = await api.post('reviews/submit', {
        rating,
        comment: comment.trim() || null,
      })
      hapticSuccess()
      toast(result?.published === false ? t('rev_sent_check') : t('rev_thanks'))
      reload()
      navigate('/reviews', { replace: true })
    } catch (error) {
      hapticError()
      toast(reviewError(t, error), { type: 'error' })
      if (error?.status === 409 || error?.status === 404) {
        reload()
        navigate('/reviews', { replace: true })
      }
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="min-h-screen pb-24 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
      <PageHeader title={t('home_review_btn')} back="/reviews" />

      <div className="px-4">
        {!canRate ? (
          <div className="card rv-empty">
            <p>{t('rev_empty')}</p>
          </div>
        ) : (
          <section className="card p-4 flex flex-col gap-4">
            <div>
              <p className="rv-ask-title">{t('home_review_title')}</p>
              <p className="rv-ask-sub mt-1">{t('home_review_sub')}</p>
            </div>
            <StarPicker value={rating} onChange={pick} size={40} disabled={saving} />
            <div>
              <textarea
                rows={5}
                maxLength={COMMENT_LIMIT}
                placeholder={t('rev_text_optional')}
                aria-label={t('rev_text_optional')}
                value={comment}
                onChange={(event) => setComment(event.target.value)}
                disabled={saving}
                className="w-full rounded-xl px-4 py-3 text-sm outline-none resize-none"
                style={{
                  background: 'var(--tg-secondary-bg)',
                  border: '1px solid var(--border)',
                  color: 'var(--tg-text)',
                }}
              />
              <p className="rv-counter" aria-hidden="true">{comment.length} / {COMMENT_LIMIT}</p>
            </div>
            <button
              type="button"
              className="w-full py-3.5 rounded-xl text-sm font-semibold text-white active:opacity-85 disabled:opacity-40"
              style={{ background: 'var(--brand-blue)' }}
              disabled={!rating || saving}
              onClick={send}
            >
              {saving ? '...' : t('send')}
            </button>
          </section>
        )}
      </div>
    </div>
  )
}
