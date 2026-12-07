import { useMemo, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { Pencil, Copy, ChevronRight, Package } from 'lucide-react'
import api from '../lib/api'
import useApi from '../hooks/useApi'
import AdminGate from '../components/AdminGate'
import AdminHeader from '../components/AdminHeader'
import StatusBadge from '../components/StatusBadge'
import PackageStatusModal from '../components/PackageStatusModal'
import Loader from '../components/Loader'
import Modal, { ModalActions } from '../components/Modal'
import { useT } from '../i18n/LanguageContext'
import { hasCyrillic, normalizeTrack, suggestLatinTrack } from '../lib/trackFormat'
import { groupPackagesByBox } from '../lib/groupPackagesByBox'
import { formatPkgListRange } from '../lib/boxPkgRange'

export default function AdminUser() {
  const { userId } = useParams()
  const navigate = useNavigate()
  const { t, dateLocale } = useT()
  const { data, loading, error, reload } = useApi(userId ? `admin/users/${userId}` : null)

  const [editPkg, setEditPkg] = useState(null)
  const [statusPkg, setStatusPkg] = useState(null)
  const [editVal, setEditVal] = useState('')
  const [saving, setSaving] = useState(false)
  const [editErr, setEditErr] = useState('')
  const [flash, setFlash] = useState('')

  const suggestion = useMemo(() => suggestLatinTrack(editVal), [editVal])

  const openEdit = (pkg) => {
    setEditPkg(pkg)
    setEditVal(pkg.track_number || '')
    setEditErr('')
  }

  const saveTrack = async () => {
    if (!editPkg) return
    const next = normalizeTrack(editVal)
    if (next.length < 3) {
      setEditErr(t('adm_err_track'))
      return
    }
    setSaving(true)
    setEditErr('')
    try {
      const res = await api.patch(`admin/packages/${editPkg.id}/track`, { track_number: next })
      setFlash(res.unchanged ? t('adm_track_same') : t('adm_track_saved'))
      setEditPkg(null)
      await reload()
    } catch (e) {
      setEditErr(e.message || t('adm_err_save'))
    } finally {
      setSaving(false)
    }
  }

  const copy = (text) => {
    if (!text) return
    try {
      navigator.clipboard?.writeText(String(text))
      setFlash(t('copied'))
    } catch (_) {}
  }

  const boxGroups = useMemo(() => groupPackagesByBox(data?.packages), [data?.packages])

  if (loading) return <Loader full />

  const u = data
  const title = u ? (u.user_code ? `${u.user_code}` : t('adm_hub_clients')) : t('adm_hub_clients')
  const registered = u?.created_at
    ? new Date(u.created_at).toLocaleDateString(dateLocale, { day: 'numeric', month: 'short', year: 'numeric' })
    : '—'
  const readyCount = (u?.packages || []).filter((p) => (p.status || '').toUpperCase() === 'READY_FOR_PICKUP').length

  return (
    <AdminGate>
      <div className="min-h-screen pb-10 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
        <AdminHeader title={title} subtitle={u?.full_name || ''} back="/admin/users" />

        <div className="px-4 flex flex-col gap-3">
          {error && (
            <div className="rounded-xl px-4 py-3 text-sm" style={{ background: '#ef44441a', color: '#ef4444' }}>
              {error}
            </div>
          )}
          {flash && (
            <div className="rounded-xl p-3 text-sm" style={{ background: '#10b9811a', color: '#059669' }}>
              {flash}
            </div>
          )}

          {u && (
            <>
              <div className="card p-4">
                <p className="text-base font-bold" style={{ color: 'var(--tg-text)' }}>
                  {u.full_name || '—'}
                </p>
                <p className="text-sm mt-1" style={{ color: 'var(--tg-hint)' }}>{u.phone || '—'}</p>
                <div className="mt-3 grid grid-cols-2 gap-2 text-xs" style={{ color: 'var(--tg-hint)' }}>
                  <button type="button" className="text-left" onClick={() => copy(u.user_id)}>
                    ID <span className="font-mono" style={{ color: 'var(--tg-text)' }}>{u.user_id}</span>
                  </button>
                  <p>@{u.username || '—'}</p>
                  <p>{t('adm_user_pvz')}: {u.pvz_name || u.pvz_prefix || '—'}</p>
                  <p>{t('adm_user_bonus')}: {Number(u.bonus_balance || 0).toFixed(2)} кг</p>
                  <p>{t('adm_user_since')}: {registered}</p>
                </div>
              </div>

              <div className="flex gap-2">
                <StatChip label={t('adm_user_pkgs')} value={u.packages_count} />
                <StatChip label={t('adm_user_refs')} value={u.referrals_count} />
              </div>

              {readyCount > 0 && (
                <button
                  type="button"
                  onClick={() => navigate(`/admin/pvz/issue?user=${u.user_id}`)}
                  className="w-full py-3 rounded-xl text-sm font-semibold text-white"
                  style={{ background: 'var(--brand-blue)' }}
                >
                  {t('adm_pvz_issue_all', { n: readyCount })}
                </button>
              )}

              <p className="section-title mt-1">{t('adm_user_tracks')}</p>
              <p className="text-[11px] -mt-1" style={{ color: 'var(--tg-hint)' }}>{t('adm_status_tap')}</p>
              {!u.packages?.length && (
                <p className="text-sm" style={{ color: 'var(--tg-hint)' }}>{t('adm_user_no_tracks')}</p>
              )}
              <div className="flex flex-col gap-3">
                {boxGroups.map((g) => (
                  <div key={g.key} className="card overflow-hidden">
                    {g.boxId ? (
                      <button
                        type="button"
                        onClick={() => navigate(`/admin/boxes/${g.boxId}`)}
                        className="w-full px-3 py-2.5 flex items-center gap-2 text-left"
                        style={{ background: 'var(--tg-secondary-bg)' }}
                      >
                        <Package size={15} style={{ color: 'var(--brand-blue)' }} className="flex-shrink-0" />
                        <div className="flex-1 min-w-0">
                          <p className="font-mono text-sm font-bold truncate" style={{ color: 'var(--tg-text)' }}>
                            {g.boxCode}
                          </p>
                          <p className="text-[11px]" style={{ color: 'var(--tg-hint)' }}>
                            {t('adm_box_cnt', { n: g.packages.length })}
                            {formatPkgListRange(g.packages, dateLocale)
                              ? ` · ${formatPkgListRange(g.packages, dateLocale)}`
                              : ''}
                          </p>
                        </div>
                        {g.boxStatus && <StatusBadge status={g.boxStatus} />}
                        <ChevronRight size={16} style={{ color: 'var(--tg-hint)' }} />
                      </button>
                    ) : (
                      <div className="px-3 py-2.5 flex items-center gap-2" style={{ background: 'var(--tg-secondary-bg)' }}>
                        <Package size={15} style={{ color: 'var(--tg-hint)' }} className="flex-shrink-0" />
                        <div className="flex-1 min-w-0">
                          <p className="text-sm font-semibold" style={{ color: 'var(--tg-text)' }}>
                            {t('adm_user_no_box')}
                          </p>
                          <p className="text-[11px]" style={{ color: 'var(--tg-hint)' }}>
                            {t('adm_box_cnt', { n: g.packages.length })}
                          </p>
                        </div>
                      </div>
                    )}
                    <div className="flex flex-col gap-1 p-1.5">
                      {g.packages.map((p) => (
                        <PackageRow
                          key={p.id}
                          p={p}
                          t={t}
                          dateLocale={dateLocale}
                          onStatus={() => setStatusPkg(p)}
                          onCopy={() => copy(p.track_number)}
                          onEdit={() => openEdit(p)}
                        />
                      ))}
                    </div>
                  </div>
                ))}
              </div>

              {!!u.referrals?.length && (
                <>
                  <p className="section-title mt-2">{t('adm_user_ref_list')}</p>
                  <div className="flex flex-col gap-1.5">
                    {u.referrals.map((r) => (
                      <button
                        key={r.user_id}
                        type="button"
                        onClick={() => navigate(`/admin/users/${r.user_id}`)}
                        className="text-left rounded-xl px-3 py-2.5"
                        style={{ background: 'var(--tg-secondary-bg)', color: 'var(--tg-text)' }}
                      >
                        <p className="text-sm font-semibold truncate">
                          {r.user_code ? `${r.user_code} · ` : ''}{r.full_name || r.user_id}
                        </p>
                        <p className="text-[11px] opacity-70">
                          {t('adm_user_bonus')}: {Number(r.bonus_kg || 0).toFixed(2)} кг
                        </p>
                      </button>
                    ))}
                  </div>
                </>
              )}
            </>
          )}
        </div>

        <PackageStatusModal
          pkg={statusPkg}
          onClose={() => setStatusPkg(null)}
          onSaved={(res) => {
            setFlash(res?.unchanged ? t('adm_status_same') : t('adm_status_saved'))
            reload()
          }}
        />

        <Modal
          open={!!editPkg}
          onClose={() => !saving && setEditPkg(null)}
          title={t('adm_track_edit')}
          noTabBar
          footer={
            <ModalActions
              onCancel={() => setEditPkg(null)}
              onConfirm={saveTrack}
              confirmLabel={saving ? t('adm_saving') : t('save')}
              loading={saving}
              disabled={saving || normalizeTrack(editVal).length < 3}
            />
          }
        >
          <p className="text-xs mb-1" style={{ color: 'var(--tg-hint)' }}>{t('adm_track')}</p>
          <input
            type="text"
            value={editVal}
            autoCapitalize="characters"
            autoComplete="off"
            onChange={(e) => setEditVal(e.target.value)}
            className="w-full rounded-xl px-3 py-3 text-sm font-mono outline-none mb-2"
            style={{ background: 'var(--tg-secondary-bg)', border: '1px solid var(--border)' }}
          />
          {suggestion.fixed && suggestion.track !== normalizeTrack(editVal) && (
            <button
              type="button"
              onClick={() => setEditVal(suggestion.track)}
              className="w-full text-left rounded-xl px-3 py-2 mb-2 text-xs"
              style={{ background: '#f59e0b18', color: '#d97706' }}
            >
              {t('adm_track_fix')}: {suggestion.from} → {suggestion.track}
            </button>
          )}
          {editErr && <p className="text-xs mb-2" style={{ color: '#ef4444' }}>{editErr}</p>}
        </Modal>
      </div>
    </AdminGate>
  )
}

function PackageRow({ p, t, dateLocale, onStatus, onCopy, onEdit }) {
  return (
    <div className="rounded-xl px-3 py-2.5" style={{ background: 'var(--tg-bg)' }}>
      <div className="flex items-start gap-2">
        <div className="flex-1 min-w-0">
          <p className="font-mono text-sm font-semibold truncate" style={{ color: 'var(--tg-text)' }}>
            {p.track_number}
          </p>
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1 mt-1">
            <StatusBadge status={p.status} onClick={onStatus} />
            {p.weight ? (
              <span className="text-[11px]" style={{ color: 'var(--tg-hint)' }}>{p.weight} кг</span>
            ) : null}
          </div>
          {p.created_at && (
            <p className="text-[11px] mt-1" style={{ color: 'var(--tg-hint)' }}>
              {t('pkg_added')}: {formatPkgAdded(p.created_at, dateLocale)}
            </p>
          )}
          {p.description && (
            <p className="text-[11px] mt-1 truncate" style={{ color: 'var(--tg-hint)' }}>{p.description}</p>
          )}
        </div>
        <div className="flex gap-1 flex-shrink-0">
          <IconBtn onClick={onCopy}><Copy size={14} /></IconBtn>
          <IconBtn onClick={onEdit}><Pencil size={14} /></IconBtn>
        </div>
      </div>
      {hasCyrillic(p.track_number) && (
        <p className="text-[11px] mt-1.5" style={{ color: '#d97706' }}>{t('adm_track_cyr')}</p>
      )}
    </div>
  )
}

function StatChip({ label, value }) {
  return (
    <div className="flex-1 rounded-xl px-3 py-2" style={{ background: 'var(--tg-secondary-bg)' }}>
      <p className="text-[11px]" style={{ color: 'var(--tg-hint)' }}>{label}</p>
      <p className="text-lg font-bold" style={{ color: 'var(--tg-text)' }}>{value ?? 0}</p>
    </div>
  )
}

function formatPkgAdded(iso, dateLocale) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return '—'
  return d.toLocaleString(dateLocale, {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function IconBtn({ onClick, children }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="w-8 h-8 rounded-lg flex items-center justify-center"
      style={{ background: 'var(--tg-bg)', color: 'var(--tg-hint)' }}
    >
      {children}
    </button>
  )
}
