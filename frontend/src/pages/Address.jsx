import { useState } from 'react'
import { Copy, MapPin, Tag, AlertCircle } from 'lucide-react'
import PageHeader from '../components/PageHeader'
import useApi from '../hooks/useApi'
import { useToast } from '../components/ToastProvider'
import { useT } from '../i18n/LanguageContext'
import LabStagger from '../motion/LabStagger'

const WAREHOUSE_NAME = '阿吉买买提·买买提'
const WAREHOUSE_PHONE = '15268669189'
const WAREHOUSE_PROVINCE = '浙江省'
const WAREHOUSE_CITY = '金华市'
const WAREHOUSE_DISTRICT = '义乌市'
const WAREHOUSE_STREET = '福田街道长春七街52号1楼'
const WAREHOUSE_REGION_STREET = `${WAREHOUSE_PROVINCE}${WAREHOUSE_CITY}${WAREHOUSE_DISTRICT}${WAREHOUSE_STREET}`
const WAREHOUSE_COMBINED = `${WAREHOUSE_NAME} ${WAREHOUSE_PHONE} ${WAREHOUSE_REGION_STREET}`
const REGION_PICKS = [WAREHOUSE_PROVINCE, WAREHOUSE_CITY, WAREHOUSE_DISTRICT]
const MODE_KEY = 'drop-addr-copy-mode'

async function copyText(value) {
  const text = String(value ?? '')
  if (!text) return false
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text)
      return true
    }
  } catch {
    /* Telegram WebView */
  }
  try {
    const el = document.createElement('textarea')
    el.value = text
    el.setAttribute('readonly', '')
    el.style.cssText = 'position:fixed;left:0;top:0;opacity:0'
    document.body.appendChild(el)
    el.focus()
    el.select()
    el.setSelectionRange(0, text.length)
    const ok = document.execCommand('copy')
    document.body.removeChild(el)
    return ok
  } catch {
    return false
  }
}

function readMode() {
  try {
    return localStorage.getItem(MODE_KEY) === 'parts' ? 'parts' : 'whole'
  } catch {
    return 'whole'
  }
}

export default function Address() {
  const { t } = useT()
  const { toast } = useToast()
  const { data: profile } = useApi('user/profile')
  const [mode, setMode] = useState(readMode)

  const userCode = profile?.user_code ?? null
  const fullName = profile?.full_name ?? ''
  const phone = profile?.phone_number ?? ''
  const pvzName = profile?.pvz_name ?? ''

  const legacyId = pvzName
    ? `C-87 /${pvzName}/${fullName}/${phone}`
    : `C-87 /${fullName}/${phone}`

  const recipientBlock = userCode ?? legacyId
  const streetWithCode = userCode ? `${WAREHOUSE_STREET} ${userCode}` : WAREHOUSE_STREET
  const fullAddress = `${WAREHOUSE_COMBINED} ${recipientBlock}`

  const copy = async (text) => {
    await copyText(text)
    toast(t('copied'))
  }

  const chooseMode = (next) => {
    setMode(next)
    try { localStorage.setItem(MODE_KEY, next) } catch { /* private mode */ }
  }

  return (
    <div className="min-h-screen pb-24 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
      <PageHeader title={t('addr_title')} subtitle={t('addr_sub')} />

      <LabStagger className="px-4 flex flex-col gap-3">
        <div data-lab="" className="flex gap-1.5">
          {[
            ['whole', 'addr_mode_whole'],
            ['parts', 'addr_mode_parts'],
          ].map(([id, key]) => (
            <button
              key={id}
              type="button"
              onClick={() => chooseMode(id)}
              className="flex-1 px-3 py-2 rounded-xl text-xs font-semibold"
              style={mode === id
                ? { background: 'var(--brand-blue)', color: '#fff' }
                : { background: 'var(--tg-secondary-bg)', color: 'var(--tg-hint)' }}
            >
              {t(key)}
            </button>
          ))}
        </div>

        {mode === 'parts' ? (
          <div data-lab="" className="card p-4 flex flex-col gap-3">
            <div className="flex items-center gap-2">
              <MapPin size={15} style={{ color: 'var(--brand-blue)' }} />
              <p className="font-semibold text-sm" style={{ color: 'var(--tg-text)' }}>
                {t('addr_warehouse')}
              </p>
            </div>

            <CopyRow label={t('addr_name')} value={WAREHOUSE_NAME} action={t('addr_copy_name')} onCopy={() => copy(WAREHOUSE_NAME)} />
            <CopyRow label={t('addr_phone')} value={WAREHOUSE_PHONE} action={t('addr_copy_phone')} onCopy={() => copy(WAREHOUSE_PHONE)} />

            <div>
              <p className="text-[11px] font-semibold mb-1" style={{ color: 'var(--tg-hint)' }}>{t('addr_region')}</p>
              <p className="text-xs leading-relaxed mb-2" style={{ color: 'var(--tg-hint)' }}>{t('addr_region_hint')}</p>
              <div className="flex flex-col gap-1.5">
                {REGION_PICKS.map((item) => (
                  <div
                    key={item}
                    className="rounded-xl px-3 py-2.5 flex items-center justify-between gap-2"
                    style={{ background: 'var(--tg-secondary-bg)' }}
                  >
                    <span className="font-mono text-sm" style={{ color: 'var(--tg-text)' }}>{item}</span>
                    <span className="text-[10px] font-semibold flex-shrink-0" style={{ color: 'var(--tg-hint)' }}>{t('addr_pick')}</span>
                  </div>
                ))}
              </div>
            </div>

            <CopyRow label={t('addr_street')} value={streetWithCode} action={t('addr_copy_street')} onCopy={() => copy(streetWithCode)} />
          </div>
        ) : (
          <div data-lab="" className="card p-4">
            <div className="flex items-center gap-2 mb-3">
              <MapPin size={15} style={{ color: 'var(--brand-blue)' }} />
              <p className="font-semibold text-sm" style={{ color: 'var(--tg-text)' }}>
                {t('addr_warehouse')}
              </p>
            </div>
            <p className="text-sm py-0.5 font-mono break-all leading-relaxed" style={{ color: 'var(--tg-text)' }}>
              {WAREHOUSE_COMBINED}
            </p>
            <button onClick={() => copy(WAREHOUSE_COMBINED)}
              className="addr-copy mt-3 w-full flex items-center justify-center gap-2 px-3 py-2.5 rounded-xl text-sm font-medium"
              style={{ background: 'var(--tg-secondary-bg)', color: 'var(--tg-hint)', border: '1px solid var(--border)' }}>
              <Copy size={13} /> {t('addr_copy_wh')}
            </button>
          </div>
        )}

        {profile && (
          <div data-lab="" className="card p-4" style={{ border: '1.5px solid var(--brand-blue)40' }}>
            <div className="flex items-center gap-2 mb-2">
              <Tag size={15} style={{ color: 'var(--brand-blue)' }} />
              <p className="font-semibold text-sm" style={{ color: 'var(--tg-text)' }}>
                {t('addr_your_code')}
              </p>
            </div>

            {userCode ? (
              <>
                <div className="addr-code-plate flex items-center justify-between rounded-xl px-4 py-3 mb-3"
                     style={{ background: 'var(--tg-secondary-bg)' }}>
                  <span className="addr-code-num font-mono text-2xl font-black tracking-[0.25em]">
                    {userCode}
                  </span>
                  <button onClick={() => copy(userCode)}
                    className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold text-white flex-shrink-0"
                    style={{ background: 'var(--brand-blue)' }}>
                    <Copy size={12} /> {t('addr_copy')}
                  </button>
                </div>
                <div className="flex items-start gap-2 rounded-xl p-3" style={{ background: '#2B5CE610' }}>
                  <AlertCircle size={14} style={{ color: 'var(--brand-blue)', flexShrink: 0, marginTop: 1 }} />
                  <p className="text-xs leading-relaxed" style={{ color: 'var(--tg-hint)' }}>
                    {mode === 'parts' ? t('addr_code_hint_parts') : t('addr_code_hint')}
                  </p>
                </div>
              </>
            ) : (
              <div className="flex items-start gap-2 rounded-xl p-3" style={{ background: 'var(--tg-secondary-bg)' }}>
                <AlertCircle size={14} style={{ color: 'var(--tg-hint)', flexShrink: 0, marginTop: 1 }} />
                <div>
                  <p className="text-xs mb-1" style={{ color: 'var(--tg-hint)' }}>{t('addr_use_id')}</p>
                  <p className="font-mono text-xs font-medium" style={{ color: 'var(--tg-text)' }}>{legacyId}</p>
                  <button onClick={() => copy(legacyId)}
                    className="mt-2 flex items-center gap-1 text-xs font-medium"
                    style={{ color: 'var(--brand-blue)' }}>
                    <Copy size={11} /> {t('addr_copy')}
                  </button>
                </div>
              </div>
            )}
          </div>
        )}

        {profile && mode === 'whole' && (
          <div data-lab="" className="card p-4">
            <p className="font-semibold text-sm mb-1" style={{ color: 'var(--tg-text)' }}>{t('addr_example_t')}</p>
            <p className="text-xs mb-3" style={{ color: 'var(--tg-hint)' }}>{t('addr_example_s')}</p>
            <div className="rounded-xl p-3" style={{ background: 'var(--tg-secondary-bg)' }}>
              <p className="text-xs break-all leading-relaxed font-mono" style={{ color: 'var(--tg-text)' }}>{fullAddress}</p>
            </div>
          </div>
        )}
      </LabStagger>
    </div>
  )
}

function CopyRow({ label, value, action, onCopy }) {
  return (
    <div>
      <p className="text-[11px] font-semibold mb-1" style={{ color: 'var(--tg-hint)' }}>{label}</p>
      <p className="text-sm font-mono break-all leading-relaxed" style={{ color: 'var(--tg-text)' }}>{value}</p>
      <button
        type="button"
        onClick={onCopy}
        className="addr-copy mt-2 w-full flex items-center justify-center gap-2 px-3 py-2.5 rounded-xl text-sm font-medium"
        style={{ background: 'var(--tg-secondary-bg)', color: 'var(--tg-hint)', border: '1px solid var(--border)' }}
      >
        <Copy size={13} /> {action}
      </button>
    </div>
  )
}
