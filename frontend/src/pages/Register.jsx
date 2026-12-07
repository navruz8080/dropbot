import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ChevronLeft, Phone } from 'lucide-react'
import useApi from '../hooks/useApi'
import Loader from '../components/Loader'
import { useToast } from '../components/ToastProvider'
import api from '../lib/api'
import { hapticSelect } from '../lib/haptics'
import { canRequestPhone, requestPhoneFromTelegram } from '../lib/telegramContact'
import { useT } from '../i18n/LanguageContext'
import { LANGS } from '../i18n/translations'
import { SAFE_BOTTOM } from '../lib/telegramSafeArea'
import { REG_DONE_KEY } from '../lib/regDone'

const STEPS = 5

function validPhone(phone) {
  const compact = String(phone || '').replace(/\D/g, '')
  return compact.length >= 7 && compact.length <= 15
}

export default function Register() {
  const navigate = useNavigate()
  const { t, lang, setLang } = useT()
  const { toast } = useToast()
  const { data: user, loading: userLoading } = useApi('user/profile')
  const { data: pvzList, loading: pvzLoading } = useApi('user/pvz')

  const [step, setStep] = useState(0)
  const [fullName, setFullName] = useState('')
  const [phone, setPhone] = useState('')
  const [pvzId, setPvzId] = useState(null)
  const [askingPhone, setAskingPhone] = useState(false)
  const [saving, setSaving] = useState(false)
  const [agreed, setAgreed] = useState(false)
  const [nameErr, setNameErr] = useState(false)
  const [phoneErr, setPhoneErr] = useState(false)

  useEffect(() => {
    if (!user) return
    if (user.full_name) setFullName(user.full_name)
    if (user.phone_number) setPhone(user.phone_number)
    if (user.pvz_id) setPvzId(user.pvz_id)
  }, [user])

  if (userLoading || pvzLoading) return <Loader full />

  const pvz = (pvzList || []).find((p) => p.id === pvzId)
  const langLabel = LANGS.find((l) => l.code === lang)?.label || lang

  const go = (next) => {
    hapticSelect()
    setStep(next)
  }

  const nextFromLang = () => go(1)

  const nextFromName = () => {
    if (fullName.trim().length < 3) { setNameErr(true); return }
    setNameErr(false)
    go(2)
  }

  const nextFromPhone = () => {
    if (!validPhone(phone)) { setPhoneErr(true); return }
    setPhoneErr(false)
    go(3)
  }

  const nextFromPvz = () => {
    if (!pvzId) return
    go(4)
  }

  const usePhoneFromTelegram = async () => {
    setAskingPhone(true)
    try {
      const value = await requestPhoneFromTelegram()
      if (!value) { toast(t('profile_phone_tg_fail'), { type: 'error' }); return }
      setPhone(value)
      setPhoneErr(false)
    } finally {
      setAskingPhone(false)
    }
  }

  const submit = async () => {
    if (saving) return
    setSaving(true)
    try {
      await api.post('user/register', {
        full_name: fullName.trim(),
        phone_number: phone.trim(),
        pvz_id: pvzId,
        language: lang,
      })
      try { sessionStorage.setItem(REG_DONE_KEY, '1') } catch { /* ignore */ }
      await setLang(lang)
      navigate('/', { replace: true })
    } catch (e) {
      toast(e.message || t('reg_fail'), { type: 'error' })
    } finally {
      setSaving(false)
    }
  }

  const stepCopy = [
    [t('reg_lang_title'), t('reg_lang_sub')],
    [t('reg_name_title'), t('reg_name_sub')],
    [t('reg_phone_title'), t('reg_phone_sub')],
    [t('reg_pvz_title'), t('reg_pvz_sub')],
    [t('reg_confirm_title'), t('reg_confirm_sub')],
  ][step]

  const footer = (label, onClick, disabled) => (
    <div className="reg-dock" style={{ paddingBottom: `calc(12px + ${SAFE_BOTTOM})` }}>
      <button
        type="button"
        disabled={disabled || saving}
        onClick={onClick}
        className="reg-go"
      >
        {saving ? t('reg_saving') : label}
      </button>
    </div>
  )

  return (
    <div className="reg-screen animate-fade-in" style={{ paddingBottom: `calc(108px + ${SAFE_BOTTOM})` }}>
      <div className="reg-head">
        {step > 0 && (
          <button type="button" onClick={() => go(step - 1)} className="reg-back icon-btn rounded-full" aria-label={t('back')}>
            <ChevronLeft size={20} />
          </button>
        )}
        <div className="reg-head-copy">
          <p className="reg-kicker">{t('reg_title')} · {t('reg_step', { n: step + 1, total: STEPS })}</p>
          <h1 className="reg-title">{stepCopy[0]}</h1>
          <p className="reg-lead">{stepCopy[1]}</p>
        </div>
      </div>

      <div className="reg-progress" aria-hidden="true">
        {Array.from({ length: STEPS }).map((_, i) => (
          <i key={i} className={i <= step ? 'on' : ''} />
        ))}
      </div>

      {step === 0 && (
        <>
          <div className="reg-list">
            {LANGS.map((l) => (
              <button
                key={l.code}
                type="button"
                onClick={() => setLang(l.code)}
                className="reg-option"
              >
                <span>{l.label}</span>
                {lang === l.code && <i className="reg-mark" />}
              </button>
            ))}
          </div>
          {footer(t('reg_next'), nextFromLang, false)}
        </>
      )}

      {step === 1 && (
        <>
          <input
            type="text"
            value={fullName}
            onChange={(e) => { setFullName(e.target.value); setNameErr(false) }}
            placeholder={t('reg_name_ph')}
            autoFocus
            className="reg-field"
            style={{ boxShadow: nameErr ? '0 0 0 1.5px #ef4444' : undefined }}
          />
          {nameErr && <p className="reg-err">{t('reg_name_err')}</p>}
          {footer(t('reg_next'), nextFromName, false)}
        </>
      )}

      {step === 2 && (
        <>
          {canRequestPhone() && (
            <>
              <button
                type="button"
                onClick={usePhoneFromTelegram}
                disabled={askingPhone}
                className="reg-go reg-go-inline"
              >
                <Phone size={15} />
                <span>{askingPhone ? t('profile_phone_tg_wait') : t('profile_phone_tg')}</span>
              </button>
              <p className="reg-or">{t('profile_phone_or')}</p>
            </>
          )}
          <input
            type="tel"
            value={phone}
            onChange={(e) => { setPhone(e.target.value); setPhoneErr(false) }}
            placeholder={t('reg_phone_ph')}
            className="reg-field"
            style={{ boxShadow: phoneErr ? '0 0 0 1.5px #ef4444' : undefined }}
          />
          {phoneErr && <p className="reg-err">{t('reg_phone_err')}</p>}
          {footer(t('reg_next'), nextFromPhone, false)}
        </>
      )}

      {step === 3 && (
        <>
          <div className="reg-list">
            {(pvzList || []).map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => { hapticSelect(); setPvzId(item.id) }}
                className="reg-option"
              >
                <span>
                  <b>{item.name}</b>
                  {item.address ? <small>{item.address}</small> : null}
                </span>
                {pvzId === item.id && <i className="reg-mark" />}
              </button>
            ))}
          </div>
          {footer(t('reg_next'), nextFromPvz, !pvzId)}
        </>
      )}

      {step === 4 && (
        <>
          <div className="reg-list">
            {[
              [t('reg_confirm_lang'), langLabel],
              [t('reg_confirm_name'), fullName.trim()],
              [t('reg_confirm_phone'), phone.trim()],
              [t('reg_confirm_pvz'), pvz?.name || '—'],
            ].map(([label, value]) => (
              <div key={label} className="reg-fact">
                <p>{label}</p>
                <b>{value}</b>
              </div>
            ))}
          </div>
          <div className="reg-agree">
            <button
              type="button"
              role="checkbox"
              aria-checked={agreed}
              className={`reg-check ${agreed ? 'on' : ''}`}
              onClick={() => setAgreed((v) => !v)}
            />
            <p>
              {t('reg_privacy_agree')}{' '}
              <button type="button" className="reg-link" onClick={() => navigate('/privacy')}>
                {t('privacy_title')}
              </button>
            </p>
          </div>
          {footer(t('reg_submit'), submit, !agreed)}
        </>
      )}
    </div>
  )
}
