import { useMemo, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { Copy, Users, Sparkles, Link2, PackageCheck, Percent, ChevronLeft, ChevronRight, Send } from 'lucide-react'
import useApi from '../hooks/useApi'
import Loader from '../components/Loader'
import PageHeader from '../components/PageHeader'
import { useToast } from '../components/ToastProvider'
import { useT } from '../i18n/LanguageContext'
import { shareReferralLink } from '../lib/shareReferral'
import { kgToSomoni } from '../lib/bonusKg'
import { useTheme } from '../components/ThemeProvider'
import { AIR_BEADS } from '../lib/airTones'
import { isAirTheme } from '../lib/theme'
import FaceMark from '../components/FaceMark'
import LabStagger from '../motion/LabStagger'

const PAGE_SIZE = 10
const RANK_COLOR = { 1: '#f59e0b', 2: '#94a3b8', 3: '#d97706' }

function fmtKg(n, locale) {
  const x = Number(n) || 0
  return x.toLocaleString(locale, { maximumFractionDigits: 2, minimumFractionDigits: 0 })
}

function issuedLabel(n, t) {
  const abs = Math.abs(n)
  const mod10 = abs % 10
  const mod100 = abs % 100
  if (mod100 >= 11 && mod100 <= 14) return t('bonuses_ord5', { n })
  if (mod10 === 1) return t('bonuses_ord1', { n })
  if (mod10 >= 2 && mod10 <= 4) return t('bonuses_ord24', { n })
  return t('bonuses_ord5', { n })
}

export default function Bonuses() {
  const { t, dateLocale } = useT()
  const { toast } = useToast()
  const { theme } = useTheme()
  const location = useLocation()
  const { data, loading } = useApi('referrals/info')
  const [tab, setTab] = useState(() => location.state?.tab || null)
  const [page, setPage] = useState(1)

  const invited = data?.referral_count ?? data?.referrals?.length ?? 0
  const activeTab = tab ?? (invited > 0 ? 'people' : 'link')
  const referrals = useMemo(() => {
    const list = [...(data?.referrals || [])]
    list.sort((a, b) => {
      const kg = (Number(b.bonus_given) || 0) - (Number(a.bonus_given) || 0)
      if (kg !== 0) return kg
      return (Number(b.count_orders) || 0) - (Number(a.count_orders) || 0)
    })
    return list
  }, [data?.referrals])
  const pageCount = Math.max(1, Math.ceil(referrals.length / PAGE_SIZE))
  const safePage = Math.min(page, pageCount)

  const pageItems = useMemo(() => {
    const start = (safePage - 1) * PAGE_SIZE
    return referrals.slice(start, start + PAGE_SIZE)
  }, [referrals, safePage])

  if (loading) return <Loader full />
  if (!data) return (
    <div className="min-h-screen" style={{ background: 'var(--tg-bg)' }}>
      <PageHeader title={t('bonuses_title')} />
      <div className="text-center py-20" style={{ color: 'var(--tg-hint)' }}>{t('bonuses_no_data')}</div>
    </div>
  )

  const copyLink = () => {
    navigator.clipboard?.writeText(data.referral_link || '')
    toast(t('bonuses_copied'))
  }

  const shareLink = () => {
    const link = data.referral_link
    if (!link) return
    shareReferralLink(link, t('bonuses_share_text', { link }))
  }

  const openPeople = () => {
    setTab('people')
    setPage(1)
  }

  return (
    <div className="min-h-screen pb-24 animate-fade-in" style={{ background: 'var(--tg-bg)' }}>
      <PageHeader
        title={t('bonuses_title')}
        subtitle={t('bonuses_sub')}
      />

      <div className="px-4 flex flex-col gap-3">

        <div
          className="framed rounded-2xl grid grid-cols-2 overflow-hidden"
          style={{ background: 'linear-gradient(135deg, var(--brand-blue), var(--brand-purple))' }}
        >
          <div className="p-4 sm:p-5 flex flex-col justify-center min-h-[7.5rem]">
            <p className="text-white/70 text-xs sm:text-sm">{t('bonuses_kg')}</p>
            <p className="text-white text-4xl sm:text-5xl font-black mt-0.5 leading-tight tabular-nums">
              {fmtKg(data.bonus_balance ?? 0, dateLocale)}
            </p>
            <p className="text-white/80 text-xs sm:text-sm mt-1 font-medium">
              {t('bonuses_somoni', { n: kgToSomoni(data.bonus_balance) })}
            </p>
            <p className="text-white/55 text-[10px] sm:text-xs mt-1">{t('bonuses_on_balance')}</p>
          </div>
          <button
            type="button"
            onClick={openPeople}
            className="p-4 sm:p-5 flex flex-col items-center justify-center text-center min-h-[7.5rem] border-l border-white/20 active:opacity-80"
          >
            <Users size={20} color="rgba(255,255,255,0.75)" className="mb-1" />
            <p className="text-white text-4xl sm:text-5xl font-black leading-tight tabular-nums air-stat-invited">{invited}</p>
            <p className="text-white/60 text-[10px] sm:text-xs mt-1">{t('bonuses_invited')}</p>
          </button>
        </div>

        <div className="flex gap-2">
          {[
            { id: 'link', label: t('bonuses_tab_link') },
            { id: 'people', label: t('bonuses_tab_people'), count: invited },
          ].map((tb) => (
            <button
              key={tb.id}
              type="button"
              onClick={() => { setTab(tb.id); if (tb.id === 'people') setPage(1) }}
              className="flex-1 flex items-center justify-center gap-1.5 px-4 py-2 rounded-full text-sm font-medium transition-all"
              style={activeTab === tb.id
                ? { background: 'var(--brand-blue)', color: '#fff' }
                : { background: 'var(--tg-secondary-bg)', color: 'var(--tg-hint)' }}
            >
              {tb.label}
              {tb.count > 0 && (
                <span
                  className="text-[10px] font-bold rounded-full min-w-[1.1rem] h-4 px-1 flex items-center justify-center"
                  style={activeTab === tb.id
                    ? { background: 'rgba(255,255,255,0.25)', color: '#fff' }
                    : { background: 'var(--brand-blue)', color: '#fff' }}
                >
                  {tb.count}
                </span>
              )}
            </button>
          ))}
        </div>

        {activeTab === 'link' && (
          <>
            {data.referral_link && (
              <div className="card p-4">
                <p className="section-title mb-3">{t('bonuses_link')}</p>
                <button
                  type="button"
                  onClick={shareLink}
                  className="w-full py-3.5 rounded-xl text-sm font-semibold text-white flex items-center justify-center gap-2 mb-3"
                  style={{ background: 'var(--brand-blue)' }}
                >
                  <Send size={16} />
                  {t('bonuses_share')}
                </button>
                <div className="flex items-center gap-2 rounded-xl px-3 py-2.5"
                     style={{ background: 'var(--tg-secondary-bg)', border: '1px solid var(--border)' }}>
                  <p className="flex-1 text-sm break-all leading-snug" style={{ color: 'var(--tg-text)' }}>
                    {data.referral_link}
                  </p>
                  <button onClick={copyLink}
                    className="w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0"
                    style={{ background: 'var(--tg-secondary-bg)', border: '1px solid var(--border)' }}>
                    <Copy size={14} style={{ color: 'var(--tg-text)' }} />
                  </button>
                </div>
                <p className="text-sm mt-2 leading-relaxed" style={{ color: 'var(--tg-text)' }}>
                  {t('bonuses_link_hint')}
                </p>
              </div>
            )}

            <div className="card p-4">
              <div>
                <p className="section-title mb-3 flex items-center gap-2">
                  <Sparkles size={18} style={{ color: 'var(--brand-blue)' }} />
                  {t('bonuses_how')}
                </p>
                <div className="bonus-steps flex flex-col gap-3 text-sm leading-relaxed" style={{ color: 'var(--tg-text)' }}>
                  <div className="flex gap-3">
                    <div className="bonus-step-ico w-9 h-9 rounded-xl flex items-center justify-center flex-shrink-0"
                         style={{ background: 'var(--brand-blue)18' }}>
                      <Link2 size={18} style={{ color: 'var(--brand-blue)' }} />
                    </div>
                    <p>
                      <span className="font-semibold">{t('bonuses_step1_t')}</span>{' '}
                      {t('bonuses_step1')}
                    </p>
                  </div>
                  <div className="flex gap-3">
                    <div className="bonus-step-ico w-9 h-9 rounded-xl flex items-center justify-center flex-shrink-0"
                         style={{ background: '#10b98118' }}>
                      <PackageCheck size={18} style={{ color: '#10b981' }} />
                    </div>
                    <p>
                      <span className="font-semibold">{t('bonuses_step2_t')}</span>{' '}
                      {t('bonuses_step2')}
                    </p>
                  </div>
                  <div className="flex gap-3">
                    <div className="bonus-step-ico w-9 h-9 rounded-xl flex items-center justify-center flex-shrink-0"
                         style={{ background: '#f59e0b18' }}>
                      <Percent size={18} style={{ color: '#f59e0b' }} />
                    </div>
                    <p>
                      <span className="font-semibold">{t('bonuses_step3_t')}</span>
                      {t('bonuses_step3')}
                    </p>
                  </div>
                  <p className="text-sm rounded-2xl px-3 py-3 leading-relaxed"
                     style={{ background: 'var(--tg-secondary-bg)', color: 'var(--tg-text)' }}>
                    {t('bonuses_auto')}
                  </p>
                </div>
              </div>
            </div>
          </>
        )}

        {activeTab === 'people' && (
          <div className={`card overflow-hidden ${referrals.length > 0 ? 'air-split' : ''}`}>
            {referrals.length === 0 ? (
              <p className="px-4 py-8 text-sm text-center" style={{ color: 'var(--tg-hint)' }}>
                {t('bonuses_empty_invite')}
              </p>
            ) : (
              <LabStagger replay={safePage} step={40}>
                {pageItems.map((r, i) => {
                  const rank = (safePage - 1) * PAGE_SIZE + i + 1
                  const kg = Number(r.bonus_given) || 0
                  const medal = RANK_COLOR[rank]
                  const color = medal || (isAirTheme(theme) ? AIR_BEADS[(rank - 1) % AIR_BEADS.length] : 'var(--brand-blue)')
                  return (
                    <div
                      key={r.user_id ?? `${r.full_name}-${rank}`}
                      data-lab=""
                      className={`air-row flex items-center gap-3 px-4 py-3 ${i < pageItems.length - 1 ? 'border-b' : ''}`}
                      style={{ borderColor: 'var(--border)' }}
                    >
                      <span className="relative flex-shrink-0">
                        <FaceMark faceId={r.face_id} photo={r.avatar} size={36} />
                        {medal && (
                          <span
                            className="absolute -bottom-1 -right-1 w-4 h-4 rounded-full text-[9px] font-bold flex items-center justify-center tabular-nums"
                            style={{ background: color, color: '#fff' }}
                          >
                            {rank}
                          </span>
                        )}
                      </span>
                      <div className="flex-1 min-w-0">
                        <p className="text-sm font-medium truncate" style={{ color: 'var(--tg-text)' }}>
                          {r.full_name || t('bonuses_user')}
                        </p>
                        <p className="text-xs mt-0.5" style={{ color: 'var(--tg-hint)' }}>
                          {issuedLabel(r.count_orders || 0, t)}
                          {r.joined_at ? ` · ${new Date(r.joined_at).toLocaleDateString(dateLocale)}` : ''}
                        </p>
                      </div>
                      <span
                        className={'bonus-kg text-xs font-bold px-2 py-0.5 rounded-full flex-shrink-0 tabular-nums' + (kg > 0 ? ' is-on' : '')}
                        data-tone={i % 5}
                      >
                        {kg > 0 ? t('bonuses_plus', { n: fmtKg(kg, dateLocale) }) : t('bonuses_kg_zero')}
                        {kg > 0 ? ` · ${t('bonuses_somoni', { n: kgToSomoni(kg) })}` : ''}
                      </span>
                    </div>
                  )
                })}

                {pageCount > 1 && (
                  <div
                    className="flex items-center gap-2 px-3 py-3 border-t"
                    style={{ borderColor: 'var(--border)' }}
                  >
                    <button
                      type="button"
                      disabled={safePage <= 1}
                      onClick={() => setPage((p) => Math.max(1, p - 1))}
                      className="flex-1 flex items-center justify-center gap-1 py-2.5 rounded-xl text-sm font-semibold disabled:opacity-35"
                      style={{ background: 'var(--tg-secondary-bg)', color: 'var(--tg-text)' }}
                    >
                      <ChevronLeft size={16} />
                      {t('bonuses_prev')}
                    </button>
                    <span className="text-xs font-medium tabular-nums px-1 whitespace-nowrap" style={{ color: 'var(--tg-hint)' }}>
                      {t('bonuses_page', { cur: safePage, total: pageCount })}
                    </span>
                    <button
                      type="button"
                      disabled={safePage >= pageCount}
                      onClick={() => setPage((p) => Math.min(pageCount, p + 1))}
                      className="flex-1 flex items-center justify-center gap-1 py-2.5 rounded-xl text-sm font-semibold disabled:opacity-35"
                      style={{ background: 'var(--tg-secondary-bg)', color: 'var(--tg-text)' }}
                    >
                      {t('bonuses_next')}
                      <ChevronRight size={16} />
                    </button>
                  </div>
                )}
              </LabStagger>            )}
          </div>
        )}

      </div>
    </div>
  )
}
