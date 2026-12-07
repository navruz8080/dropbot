import { useEffect, useState } from 'react'
import Modal, { ModalActions } from './Modal'
import { StarPicker } from './reviews/Stars'
import api from '../lib/api'
import { COMMENT_LIMIT, reviewError } from '../lib/reviews'
import { useToast } from './ToastProvider'
import { useT } from '../i18n/LanguageContext'

/** Одна форма оценки выдачи на всё приложение: главная, раздел отзывов, карточка из чата. */
export default function ReviewSheet({ open, onClose, initialRating = 0, onSent }) {
  const { t } = useT()
  const { toast } = useToast()
  const [rating, setRating] = useState(0)
  const [comment, setComment] = useState('')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (!open) return
    setRating(Number(initialRating) || 0)
    setComment('')
  }, [open, initialRating])

  const close = () => {
    if (!saving) onClose?.()
  }

  const send = async () => {
    if (!rating || saving) return
    setSaving(true)
    try {
      const result = await api.post('reviews/submit', {
        rating,
        comment: comment.trim() || null,
      })
      toast(result?.published === false ? t('rev_sent_check') : t('rev_thanks'))
      onClose?.()
      onSent?.()
    } catch (error) {
      toast(reviewError(t, error), { type: 'error' })
      /* Уже оценили или нечего оценивать: форму держать открытой незачем. */
      if (error?.status === 409 || error?.status === 404) {
        onClose?.()
        onSent?.()
      }
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      open={open}
      onClose={close}
      title={t('home_review_title')}
      footer={
        <ModalActions
          onCancel={close}
          onConfirm={send}
          confirmLabel={t('send')}
          loading={saving}
          disabled={!rating}
        />
      }
    >
      <p className="text-sm mb-3" style={{ color: 'var(--tg-hint)' }}>{t('home_review_sub')}</p>
      <div className="mb-4">
        <StarPicker value={rating} onChange={setRating} size={38} disabled={saving} />
      </div>
      <textarea
        rows={4}
        maxLength={COMMENT_LIMIT}
        placeholder={t('rev_text_optional')}
        aria-label={t('rev_text_optional')}
        value={comment}
        onChange={(event) => setComment(event.target.value)}
        className="w-full rounded-xl px-4 py-3 text-sm outline-none resize-none"
        style={{ background: 'var(--tg-secondary-bg)', border: '1px solid var(--border)', color: 'var(--tg-text)' }}
      />
      <p className="rv-counter" aria-hidden="true">{comment.length} / {COMMENT_LIMIT}</p>
    </Modal>
  )
}
