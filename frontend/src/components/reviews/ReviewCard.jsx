import { Clock, EyeOff } from 'lucide-react'
import { StarRow } from './Stars'
import FaceMark from '../FaceMark'
import { reviewWhen } from '../../lib/reviews'
import { useT } from '../../i18n/LanguageContext'

const STATE_CHIPS = {
  pending: { icon: Clock, key: 'rev_pending' },
  hidden: { icon: EyeOff, key: 'rev_hidden' },
}

export function ReviewReply({ reply }) {
  const { t } = useT()
  if (!reply?.text) return null
  return (
    <div className="rv-reply">
      <p className="rv-reply-who">{t('rev_reply')}</p>
      <p className="rv-reply-text">{reply.text}</p>
    </div>
  )
}

/** Отзыв в ленте. own — блок «Ваш отзыв»: показываем и состояние проверки. */
export default function ReviewCard({ item, own = false }) {
  const { t, dateLocale } = useT()
  const name = own ? t('rev_mine') : (item.name || t('rev_client'))
  const meta = [own ? '' : item.pvz, reviewWhen(t, dateLocale, item)].filter(Boolean).join(' · ')
  const chip = own ? STATE_CHIPS[item.state] : null
  const ChipIcon = chip?.icon

  return (
    <article data-lab="" className="card rv-item">
      <div className="rv-head">
        <FaceMark faceId={item.face_id} photo={item.avatar} size={36} className="rv-avatar" />
        <div className="rv-who">
          <p className="rv-name">{name}</p>
          {meta && <p className="rv-meta">{meta}</p>}
        </div>
        <StarRow value={item.rating} />
      </div>
      {item.comment
        ? <p className="rv-text">{item.comment}</p>
        : own && <p className="rv-text is-empty">{t('rev_no_text')}</p>}
      {chip && (
        <span className="rv-chip">
          <ChipIcon size={12} strokeWidth={2.2} aria-hidden="true" />
          {t(chip.key)}
        </span>
      )}
      <ReviewReply reply={item.reply} />
    </article>
  )
}
