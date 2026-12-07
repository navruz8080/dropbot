import { useState } from 'react'
import { ShieldCheck } from 'lucide-react'
import AdminGate from '../components/AdminGate'
import AdminHeader from '../components/AdminHeader'
import Loader from '../components/Loader'
import Modal, { ModalActions } from '../components/Modal'
import { StarRow } from '../components/reviews/Stars'
import { ReviewReply } from '../components/reviews/ReviewCard'
import useApi from '../hooks/useApi'
import api from '../lib/api'
import FaceMark from '../components/FaceMark'
import { COMMENT_LIMIT, reviewWhen } from '../lib/reviews'
import { useToast } from '../components/ToastProvider'
import { useT } from '../i18n/LanguageContext'

const TABS = ['wait', 'low', 'all']
const PAGE = 30
const PAGE_MAX = 100

function AdminReviewCard({ item, busy, onPublish, onReply }) {
  const { t, dateLocale } = useT()
  const who = [item.user_code, item.pvz, reviewWhen(t, dateLocale, item)].filter(Boolean).join(' · ')
  return (
    <article className="card rv-item">
      <div className="rv-head">
        <FaceMark faceId={item.face_id} photo={item.avatar} size={36} className="rv-avatar" />
        <div className="rv-who">
          <p className="rv-name">{item.full_name || t('rev_client')}</p>
          {who && <p className="rv-meta" style={{ whiteSpace: 'normal' }}>{who}</p>}
        </div>
        <StarRow value={item.rating} />
      </div>
      <p className={`rv-text${item.comment ? '' : ' is-empty'}`}>{item.comment || t('rev_no_text')}</p>
      <span className="rv-chip">{t(`adm_rev_state_${item.state}`)}</span>
      <ReviewReply reply={item.reply} />
      <div className="rv-acts">
        {item.state !== 'published' && (
          <button type="button" className="rv-act is-main" disabled={busy} onClick={() => onPublish(item, true)}>
            {t('adm_rev_publish')}
          </button>
        )}
        {item.state !== 'hidden' && (
          <button type="button" className="rv-act" disabled={busy} onClick={() => onPublish(item, false)}>
            {t('adm_rev_hide')}
          </button>
        )}
        <button type="button" className="rv-act" disabled={busy} onClick={() => onReply(item)}>
          {item.reply ? t('adm_rev_reply_edit') : t('adm_rev_reply')}
        </button>
      </div>
    </article>
  )
}

export default function AdminReviews() {
  const { t } = useT()
  const { toast } = useToast()
  const [kind, setKind] = useState('wait')
  const [limit, setLimit] = useState(PAGE)
  const { data, loading, error, reload } = useApi('admin/reviews', { kind, offset: 0, limit })
  const [busyId, setBusyId] = useState(0)
  const [replyTo, setReplyTo] = useState(null)
  const [replyText, setReplyText] = useState('')
  const [saving, setSaving] = useState(false)

  const rows = data?.items || []
  const canMore = !!data?.has_more && limit < PAGE_MAX

  const switchTab = (next) => {
    setKind(next)
    setLimit(PAGE)
  }

  const publish = async (item, published) => {
    setBusyId(item.id)
    try {
      await api.post(`admin/reviews/${item.id}/publish`, { published })
      reload()
    } catch (e) {
      toast(e.message || t('rev_err'), { type: 'error' })
    } finally {
      setBusyId(0)
    }
  }

  const openReply = (item) => {
    setReplyText(item.reply?.text || '')
    setReplyTo(item)
  }

  const closeReply = () => {
    if (!saving) setReplyTo(null)
  }

  const saveReply = async (body) => {
    if (!replyTo || saving) return
    setSaving(true)
    try {
      await api.post(`admin/reviews/${replyTo.id}/reply`, { text: body })
      setReplyTo(null)
      reload()
    } catch (e) {
      toast(e.message || t('rev_err'), { type: 'error' })
    } finally {
      setSaving(false)
    }
  }

  return (
    <AdminGate>
      <div className="min-h-screen pb-10 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
        <AdminHeader title={t('adm_hub_reviews')} subtitle={t('adm_rev_sub')} />
        <div className="px-4 flex flex-col gap-3">
          <div className="rv-tabs" role="tablist">
            {TABS.map((tab) => (
              <button
                key={tab}
                type="button"
                role="tab"
                aria-selected={tab === kind}
                className={`rv-tab${tab === kind ? ' is-on' : ''}`}
                onClick={() => switchTab(tab)}
              >
                {t(`adm_rev_${tab}`)}
              </button>
            ))}
          </div>

          {loading && <Loader />}
          {error && (
            <div className="rounded-xl px-4 py-3 text-sm" style={{ background: '#ef44441a', color: '#ef4444' }}>{error}</div>
          )}
          {!loading && !error && !rows.length && (
            <div className="text-center py-16">
              <ShieldCheck size={40} className="mx-auto mb-3" style={{ color: 'var(--tg-hint)' }} />
              <p style={{ color: 'var(--tg-hint)' }}>{t(kind === 'wait' ? 'adm_rev_wait_empty' : 'adm_rev_empty')}</p>
            </div>
          )}
          {rows.map((item) => (
            <AdminReviewCard
              key={item.id}
              item={item}
              busy={busyId === item.id}
              onPublish={publish}
              onReply={openReply}
            />
          ))}
          {canMore && (
            <button type="button" className="rv-more" onClick={() => setLimit((n) => Math.min(PAGE_MAX, n + PAGE))}>
              {t('rev_more')}
            </button>
          )}
        </div>

        <Modal
          open={!!replyTo}
          onClose={closeReply}
          title={t('rev_reply')}
          noTabBar
          footer={
            <ModalActions
              onCancel={closeReply}
              onConfirm={() => saveReply(replyText.trim())}
              confirmLabel={t('save')}
              loading={saving}
              disabled={!replyText.trim()}
            />
          }
        >
          {replyTo?.comment && (
            <p className="text-sm mb-3" style={{ color: 'var(--tg-hint)' }}>«{replyTo.comment}»</p>
          )}
          <textarea
            rows={4}
            maxLength={COMMENT_LIMIT}
            placeholder={t('adm_rev_reply_ph')}
            aria-label={t('adm_rev_reply_ph')}
            value={replyText}
            onChange={(event) => setReplyText(event.target.value)}
            className="w-full rounded-xl px-4 py-3 text-sm outline-none resize-none"
            style={{ background: 'var(--tg-secondary-bg)', border: '1px solid var(--border)', color: 'var(--tg-text)' }}
          />
          <p className="rv-counter" aria-hidden="true">{replyText.length} / {COMMENT_LIMIT}</p>
          {replyTo?.reply && (
            <button type="button" className="rv-act mt-2" disabled={saving} onClick={() => saveReply('')}>
              {t('adm_rev_reply_del')}
            </button>
          )}
        </Modal>
      </div>
    </AdminGate>
  )
}
