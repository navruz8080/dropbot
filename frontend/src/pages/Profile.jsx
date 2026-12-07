import { useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Building2, Camera, Clapperboard, Copy, MapPin, Store, UserPlus } from 'lucide-react'
import useApi from '../hooks/useApi'
import Modal, { ModalActions } from '../components/Modal'
import Loader from '../components/Loader'
import { useToast } from '../components/ToastProvider'
import { useT } from '../i18n/LanguageContext'
import api from '../lib/api'
import FaceMark from '../components/FaceMark'
import { copyText } from '../lib/copyText'
import LabStagger from '../motion/LabStagger'

const LOYALTY_TIERS = [
  { min: 20, key: 'tier_vip' },
  { min: 10, key: 'tier_gold' },
  { min: 3, key: 'tier_silver' },
  { min: 0, key: 'tier_bronze' },
]

const MAX_PHOTO = 2 * 1024 * 1024

function getTier(count) {
  return LOYALTY_TIERS.find((tier) => (count || 0) >= tier.min) || LOYALTY_TIERS[3]
}

const PARTNERS = [
  { id: 'shop', icon: Store, color: '#FFB020', title: 'profile_part_shop_t', text: 'profile_part_shop' },
  { id: 'blog', icon: Clapperboard, color: '#FF4F8B', title: 'profile_part_blog_t', text: 'profile_part_blog' },
  { id: 'pvz', icon: Building2, color: '#8B7CFF', title: 'profile_part_pvz_t', text: 'profile_part_pvz' },
]


export default function Profile() {
  const { t, dateLocale } = useT()
  const navigate = useNavigate()
  const { toast } = useToast()
  const { data: user, loading } = useApi('user/profile')
  const { data: shop } = useApi(user?.user_id ? `market/seller/${user.user_id}` : null)
  const fileRef = useRef(null)
  const [photo, setPhoto] = useState(null)
  const [uploading, setUploading] = useState(false)
  const [part, setPart] = useState(null)
  const [partMsg, setPartMsg] = useState('')
  const [partSending, setPartSending] = useState(false)

  if (loading) return <Loader full />
  if (!user) return null

  const avatar = photo || user.avatar
  const faceId = user.face_id ?? 0
  const tier = getTier(user.packages_count || 0)
  const kg = Number(user.bonus_balance || 0).toLocaleString(dateLocale, { maximumFractionDigits: 2 })
  const stats = [
    { n: user.packages_count || 0, label: t('profile_stat_pkg'), to: '/packages' },
    { n: kg, label: t('profile_stat_kg'), to: '/bonuses', state: { tab: 'link' } },
    { n: user.referral_count || 0, label: t('profile_stat_refs'), to: '/bonuses', state: { tab: 'people' } },
  ]
  const copyCode = async () => {
    if (!user.user_code) return
    await copyText(user.user_code)
    toast(t('copied'))
  }

  const sendPart = async () => {
    const message = partMsg.trim()
    if (!part || message.length < 10) {
      toast(t('profile_part_short'), { type: 'error' })
      return
    }
    setPartSending(true)
    try {
      await api.post('partners', { kind: part.id, message })
      setPart(null)
      setPartMsg('')
      toast(t('profile_part_sent'))
    } catch (error) {
      const key = error.code === 'partner_open' ? 'profile_part_dup' : 'profile_part_fail'
      toast(t(key), { type: 'error' })
    } finally {
      setPartSending(false)
    }
  }

  const onPhoto = async (event) => {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) return
    if (file.size > MAX_PHOTO) {
      toast(t('profile_photo_fail'), { type: 'error' })
      return
    }
    const body = new FormData()
    body.append('file', file)
    setUploading(true)
    try {
      const saved = await api.post('user/avatar', body)
      setPhoto(saved?.avatar || null)
      toast(t('profile_saved'))
    } catch (error) {
      toast(error.message || t('profile_photo_fail'), { type: 'error' })
    } finally {
      setUploading(false)
    }
  }

  return (
    <div className="min-h-screen pb-24 animate-fade-in ig-page" style={{ background: 'var(--tg-bg)' }}>
      <div className="ig-top">
        <button
          type="button"
          className="ig-avatar"
          aria-label={t('profile_photo')}
          disabled={uploading}
          onClick={() => fileRef.current?.click()}
        >
          <span className="ig-face">
            <FaceMark photo={avatar} faceId={faceId} size={86} />
          </span>
          <span className="ig-cam" aria-hidden="true"><Camera size={14} strokeWidth={2.25} /></span>
        </button>
        <input
          ref={fileRef}
          type="file"
          accept="image/jpeg,image/png,image/webp"
          className="ig-file"
          onChange={onPhoto}
        />
        <LabStagger className="ig-stats">
          {stats.map((item) => (
            <button
              key={item.label}
              type="button"
              data-lab=""
              className="ig-stat"
              onClick={() => navigate(item.to, item.state ? { state: item.state } : undefined)}
            >
              <b>{item.n}</b>
              <span>{item.label}</span>
            </button>
          ))}
        </LabStagger>
      </div>

      <p className="ig-name">{user.full_name || t('profile_name')}</p>
      <p className="ig-tier">{t(tier.key)}</p>
      {user.phone_number ? <p className="ig-line">{user.phone_number}</p> : null}
      {user.pvz_name ? <p className="ig-line">{user.pvz_name}</p> : null}

      <button type="button" className="ig-code" onClick={copyCode} disabled={!user.user_code}>
        <span>{user.user_code || t('profile_code_empty')}</span>
        {user.user_code ? <Copy size={14} /> : null}
      </button>

      <LabStagger replay="shop">
      <button
        type="button"
        data-lab=""
        className="ig-part-row"
        style={{ marginTop: 16 }}
        onClick={() => navigate('/market', { state: { view: 'mine' } })}
      >
        <i style={{ background: '#D6FF4A' }}><Store size={20} /></i>
        <span>
          <b>{t('mkt_mine')}</b>
          <small>
            {shop?.rating_count
              ? `${Number(shop.rating_avg).toFixed(1)} · ${shop.rating_count} · ${t('mkt_on_sale')} ${shop.listings_count}`
              : t('mkt_no_rating')}
          </small>
        </span>
      </button>
      </LabStagger>

      <LabStagger className="ig-hi">
        <button type="button" data-lab="" onClick={copyCode}>
          <i><Copy size={18} /></i>
          {t('profile_hi_code')}
        </button>
        <button type="button" data-lab="" onClick={() => navigate('/address')}>
          <i><MapPin size={18} /></i>
          {t('profile_hi_addr')}
        </button>
        <button type="button" data-lab="" onClick={() => navigate('/bonuses', { state: { tab: 'link' } })}>
          <i><UserPlus size={18} /></i>
          {t('profile_hi_invite')}
        </button>
      </LabStagger>

      <p className="ig-grid-title">{t('profile_grid')}</p>
      <p className="ig-part-lead">{t('profile_part_lead')}</p>
      <LabStagger className="ig-part" step={42}>
        {PARTNERS.map((item) => {
          const Icon = item.icon
          return (
            <button
              key={item.id}
              type="button"
              data-lab=""
              className="ig-part-row"
              onClick={() => { setPart(item); setPartMsg('') }}
            >
              <i style={{ background: item.color }}><Icon size={20} /></i>
              <span>
                <b>{t(item.title)}</b>
                <small>{t(item.text)}</small>
              </span>
            </button>
          )
        })}
      </LabStagger>

      <Modal
        open={!!part}
        onClose={() => { if (!partSending) setPart(null) }}
        title={part ? t(part.title) : ''}
        footer={(
          <ModalActions
            onCancel={() => setPart(null)}
            onConfirm={sendPart}
            confirmLabel={t('profile_part_send')}
            loading={partSending}
            disabled={partMsg.trim().length < 10}
          />
        )}
      >
        <p className="text-sm leading-relaxed mb-3" style={{ color: 'var(--tg-hint)' }}>
          {part ? t(part.text) : ''}
        </p>
        <label className="set-label" htmlFor="part-msg">{t('profile_part_msg')}</label>
        <textarea
          id="part-msg"
          className="set-area"
          value={partMsg}
          maxLength={800}
          placeholder={t('profile_part_ph')}
          onChange={(event) => setPartMsg(event.target.value)}
        />
        <p className="text-xs" style={{ color: 'var(--tg-hint)' }}>{t('profile_part_hint')}</p>
      </Modal>
    </div>
  )
}
