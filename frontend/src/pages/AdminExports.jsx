import { useState } from 'react'
import { Send } from 'lucide-react'
import AdminGate from '../components/AdminGate'
import AdminHeader from '../components/AdminHeader'
import api from '../lib/api'
import { useT } from '../i18n/LanguageContext'

const KINDS = [
  { kind: 'users', key: 'adm_exp_users' },
  { kind: 'packages', key: 'adm_exp_packages' },
  { kind: 'referrals', key: 'adm_exp_refs' },
]

function openExportFile(url, filename) {
  const tg = window.Telegram?.WebApp
  if (typeof tg?.downloadFile === 'function') {
    return new Promise((resolve, reject) => {
      try {
        tg.downloadFile({ url, file_name: filename }, (accepted) => {
          if (accepted === false) reject(new Error('download_cancelled'))
          else resolve('downloadFile')
        })
      } catch (err) {
        reject(err)
      }
    })
  }
  if (typeof tg?.openLink === 'function') {
    tg.openLink(url)
    return Promise.resolve('openLink')
  }
  window.open(url, '_blank', 'noopener,noreferrer')
  return Promise.resolve('window.open')
}

export default function AdminExports() {
  const { t } = useT()
  const [busy, setBusy] = useState('')
  const [flash, setFlash] = useState('')
  const [error, setError] = useState('')

  const run = async (kind) => {
    setBusy(kind)
    setError('')
    setFlash('')
    try {
      const res = await api.post(`admin/exports/${kind}/send`, {}, { timeout: 120000 })
      if (res?.sent) {
        setFlash(t('adm_exp_done'))
        return
      }
      if (!res?.download_url || !res?.filename) {
        throw new Error(res?.message || t('adm_exp_fail'))
      }
      await openExportFile(res.download_url, res.filename)
      setFlash(t('adm_exp_downloaded'))
    } catch (e) {
      if (e.message === 'download_cancelled') {
        setError(t('adm_exp_download_cancel'))
      } else {
        setError(e.message || t('adm_exp_fail'))
      }
    } finally {
      setBusy('')
    }
  }

  return (
    <AdminGate>
      <div className="min-h-screen pb-10 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
        <AdminHeader title={t('adm_hub_exports')} subtitle={t('adm_exp_sub')} />
        <div className="px-4 flex flex-col gap-3">
          <p className="text-xs leading-relaxed" style={{ color: 'var(--tg-hint)' }}>{t('adm_exp_hint')}</p>
          {flash && (
            <div className="rounded-xl p-3 text-sm" style={{ background: '#10b9811a', color: '#059669' }}>{flash}</div>
          )}
          {error && (
            <div className="rounded-xl px-4 py-3 text-sm" style={{ background: '#ef44441a', color: '#ef4444' }}>{error}</div>
          )}
          {KINDS.map(({ kind, key }) => (
            <button
              key={kind}
              type="button"
              disabled={!!busy}
              onClick={() => run(kind)}
              className="rounded-xl px-4 py-3.5 flex items-center gap-3 disabled:opacity-50"
              style={{ background: 'var(--tg-secondary-bg)', color: 'var(--tg-text)' }}
            >
              <Send size={18} style={{ color: 'var(--brand-blue)' }} />
              <span className="flex-1 text-left text-sm font-semibold">{t(key)}</span>
              {busy === kind && (
                <span className="w-4 h-4 rounded-full border-2 border-t-transparent animate-spin"
                  style={{ borderColor: 'var(--brand-blue)', borderTopColor: 'transparent' }} />
              )}
            </button>
          ))}
        </div>
      </div>
    </AdminGate>
  )
}
