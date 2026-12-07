import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowLeft, Phone, Shield } from 'lucide-react'
import { useTheme } from '../components/ThemeProvider'
import { THEMES } from '../lib/theme'
import { hapticSelect } from '../lib/haptics'
import { useT } from '../i18n/LanguageContext'
import { LANGS } from '../i18n/translations'
import useApi from '../hooks/useApi'
import Loader from '../components/Loader'
import Modal, { ModalActions } from '../components/Modal'
import { useToast } from '../components/ToastProvider'
import api from '../lib/api'
import { canRequestPhone, requestPhoneFromTelegram } from '../lib/telegramContact'
import LabStagger from '../motion/LabStagger'

const THEME_PREVIEW = {
  classic: {
    outer: { borderRadius: 9, border: '1px solid var(--border)', background: 'var(--tg-bg)' },
    inner: { borderRadius: 4, background: '#2B5CE6' },
  },
  clay: {
    outer: { borderRadius: 13, background: '#ECEAFB', boxShadow: '0 3px 7px rgba(43,92,230,0.3)' },
    inner: { borderRadius: 7, background: '#ffffff' },
  },
  brutal: {
    outer: { borderRadius: 0, border: '2px solid #14120F', background: '#FFF8E5', boxShadow: '2px 2px 0 #14120F' },
    inner: { borderRadius: 0, background: '#FFE1EC', border: '1.5px solid #14120F' },
  },
  air: {
    outer: { borderRadius: 14, border: '1px solid rgba(255,255,255,0.14)', background: '#16131C' },
    inner: { borderRadius: 99, background: '#D6FF4A' },
  },
  'air-light': {
    outer: { borderRadius: 14, border: '1px solid rgba(22,19,28,0.1)', background: '#F4F1FB' },
    inner: { borderRadius: 99, background: '#D6FF4A' },
  },
  atelier: {
    outer: { borderRadius: 4, border: '1px solid #1C1915', background: '#F3EEE4' },
    inner: { borderRadius: 1, background: '#1C1915' },
  },
  night: {
    outer: { borderRadius: 16, border: '1px solid rgba(255,255,255,0.14)', background: '#0e0e10' },
    inner: { borderRadius: 8, background: '#f5f5f7' },
  },
}

function Mark() {
  return (
    <div className="w-5 h-5 rounded-full flex items-center justify-center flex-shrink-0" style={{ background: 'var(--brand-blue)' }}>
      <div className="w-2 h-2 rounded-full bg-white" />
    </div>
  )
}

export default function Settings() {
  const navigate = useNavigate()
  const { t, lang, setLang } = useT()
  const { theme, setTheme } = useTheme()
  const { toast } = useToast()
  const { data: user, loading, reload } = useApi('user/profile')
  const { data: pvzList } = useApi('user/pvz')
  const [editing, setEditing] = useState(null)
  const [val, setVal] = useState('')
  const [saving, setSaving] = useState(false)
  const [askingPhone, setAskingPhone] = useState(false)
  const [pvzPick, setPvzPick] = useState(null)
  const [pvzSaving, setPvzSaving] = useState(false)

  if (loading) return <Loader full />
  if (!user) return null

  const startEdit = (field) => {
    setEditing(field)
    setVal(user[field] || '')
  }

  const saveEdit = async () => {
    if (!val.trim()) return
    setSaving(true)
    try {
      await api.patch('user/profile', { [editing]: val.trim() })
      setEditing(null)
      await reload()
      toast(t('profile_saved'))
    } catch (e) {
      toast(e.message || t('profile_save_fail'), { type: 'error' })
    } finally {
      setSaving(false)
    }
  }

  const usePhoneFromTelegram = async () => {
    setAskingPhone(true)
    try {
      const phone = await requestPhoneFromTelegram()
      if (!phone) {
        toast(t('profile_phone_tg_fail'), { type: 'error' })
        return
      }
      await api.patch('user/profile', { phone_number: phone })
      setEditing(null)
      await reload()
      toast(t('profile_saved'))
    } catch (e) {
      toast(e.message || t('profile_save_fail'), { type: 'error' })
    } finally {
      setAskingPhone(false)
    }
  }

  const askPvz = (pvz) => {
    if (pvz.id === user.pvz_id) return
    hapticSelect()
    setPvzPick(pvz)
  }

  const confirmPvz = async () => {
    if (!pvzPick) return
    setPvzSaving(true)
    try {
      await api.patch('user/profile', { pvz_id: pvzPick.id })
      setPvzPick(null)
      await reload()
      toast(t('profile_saved'))
    } catch (e) {
      toast(e.message || t('profile_save_fail'), { type: 'error' })
    } finally {
      setPvzSaving(false)
    }
  }

  return (
    <div className="min-h-screen pb-24 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
      <div className="flex items-center gap-3 px-4 pt-4 pb-3">
        <button
          type="button"
          onClick={() => navigate(-1)}
          className="icon-btn rounded-xl flex items-center justify-center flex-shrink-0"
          aria-label={t('back')}
        >
          <ArrowLeft size={18} style={{ color: 'var(--tg-text)' }} />
        </button>
        <h1 className="text-lg font-bold" style={{ color: 'var(--tg-text)' }}>{t('settings_title')}</h1>
      </div>

      <LabStagger className="px-4 flex flex-col gap-3" step={36}>
        <div className="card overflow-hidden">
          <p className="px-4 pt-3 pb-2 section-title">{t('profile_title')}</p>
          <button type="button" onClick={() => startEdit('full_name')} data-lab="" className="air-row w-full flex items-center gap-3 px-4 py-3.5 border-b text-left" style={{ borderColor: 'var(--border)' }}>
            <span className="flex-1 min-w-0">
              <p className="text-[11px]" style={{ color: 'var(--tg-hint)' }}>{t('profile_name')}</p>
              <p className="text-sm font-medium truncate" style={{ color: 'var(--tg-text)' }}>{user.full_name || '—'}</p>
            </span>
          </button>
          <button type="button" onClick={() => startEdit('phone_number')} data-lab="" className="air-row w-full flex items-center gap-3 px-4 py-3.5 text-left" style={{ borderColor: 'var(--border)' }}>
            <span className="flex-1 min-w-0">
              <p className="text-[11px]" style={{ color: 'var(--tg-hint)' }}>{t('profile_phone')}</p>
              <p className="text-sm font-medium truncate" style={{ color: 'var(--tg-text)' }}>{user.phone_number || '—'}</p>
            </span>
          </button>
        </div>

        {pvzList?.length > 0 && (
          <div className="card overflow-hidden air-split">
            <p className="px-4 pt-3 pb-2 section-title">{t('profile_change_pvz')}</p>
            {pvzList.map((pvz, i) => (
              <button
                key={pvz.id}
                type="button"
                onClick={() => askPvz(pvz)}
                data-lab="" className={`air-row w-full flex items-center justify-between gap-3 px-4 py-3.5 text-left ${i < pvzList.length - 1 ? 'border-b' : ''}`}
                style={{ borderColor: 'var(--border)' }}
              >
                <span className="text-sm min-w-0" style={{ color: 'var(--tg-text)' }}>{pvz.name}</span>
                {user.pvz_id === pvz.id && <Mark />}
              </button>
            ))}
          </div>
        )}

        <div className="card overflow-hidden air-split">
          <p className="px-4 pt-3 pb-2 section-title">{t('profile_theme')}</p>
          {THEMES.map((th, i, list) => (
            <button
              key={th.id}
              type="button"
              onClick={() => { hapticSelect(); setTheme(th.id) }}
              data-lab="" className={`air-row w-full flex items-center gap-3 px-4 py-3.5 ${i < list.length - 1 ? 'border-b' : ''}`}
              style={{ borderColor: 'var(--border)' }}
            >
              <span className="w-7 h-7 flex-shrink-0 flex items-center justify-center" style={THEME_PREVIEW[th.id].outer}>
                <span className="w-3 h-3" style={THEME_PREVIEW[th.id].inner} />
              </span>
              <span className="flex-1 text-left text-sm" style={{ color: 'var(--tg-text)' }}>{t(th.key)}</span>
              {theme === th.id && <Mark />}
            </button>
          ))}
        </div>

        <div className="card overflow-hidden air-split">
          <p className="px-4 pt-3 pb-2 section-title">{t('profile_lang')}</p>
          {LANGS.map((l, i) => (
            <button
              key={l.code}
              type="button"
              onClick={() => setLang(l.code)}
              data-lab="" className={`air-row w-full flex items-center justify-between px-4 py-3.5 ${i < LANGS.length - 1 ? 'border-b' : ''}`}
              style={{ borderColor: 'var(--border)' }}
            >
              <span className="text-sm" style={{ color: 'var(--tg-text)' }}>{l.label}</span>
              {lang === l.code && <Mark />}
            </button>
          ))}
        </div>

        <button
          type="button"
          onClick={() => navigate('/privacy')}
          data-lab="" className="air-row card w-full flex items-center gap-3 px-4 py-3.5 text-left"
        >
          <Shield size={16} style={{ color: 'var(--tg-text)' }} />
          <span className="text-sm font-medium" style={{ color: 'var(--tg-text)' }}>{t('privacy_title')}</span>
        </button>
      </LabStagger>

      <Modal
        open={!!editing}
        onClose={() => setEditing(null)}
        title={editing === 'full_name' ? t('profile_edit_name') : t('profile_edit_phone')}
        footer={(
          <ModalActions
            onCancel={() => setEditing(null)}
            onConfirm={saveEdit}
            loading={saving}
          />
        )}
      >
        {editing === 'phone_number' && canRequestPhone() && (
          <>
            <button type="button" onClick={usePhoneFromTelegram} disabled={askingPhone} className="reg-go mb-3">
              <Phone size={15} />
              <span>{askingPhone ? t('profile_phone_tg_wait') : t('profile_phone_tg')}</span>
            </button>
            <p className="text-xs text-center mb-3" style={{ color: 'var(--tg-hint)' }}>{t('profile_phone_or')}</p>
          </>
        )}
        <label className="set-label" htmlFor="profile-edit">
          {editing === 'full_name' ? t('profile_name') : t('profile_phone')}
        </label>
        <input
          id="profile-edit"
          type={editing === 'phone_number' ? 'tel' : 'text'}
          value={val}
          onChange={(e) => setVal(e.target.value)}
          autoFocus={editing !== 'phone_number'}
          placeholder={editing === 'full_name' ? t('profile_ph_name') : '+992 xxx xx xx'}
          className="set-field"
        />
      </Modal>

      <Modal
        open={!!pvzPick}
        onClose={() => { if (!pvzSaving) setPvzPick(null) }}
        title={t('profile_pvz_confirm_title')}
        footer={(
          <ModalActions
            onCancel={() => setPvzPick(null)}
            onConfirm={confirmPvz}
            loading={pvzSaving}
          />
        )}
      >
        <p className="text-sm leading-relaxed" style={{ color: 'var(--tg-text)' }}>
          {t('profile_pvz_confirm', { name: pvzPick?.name || '' })}
        </p>
      </Modal>
    </div>
  )
}
